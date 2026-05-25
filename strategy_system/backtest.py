"""Rewrite backtest engine with daily entry:
- Monday rebalance (full turnover)
- Non-rebalance days: allow adding NEW positions if top-scored coins show strong signals
- Daily stop-loss: 5% day = clear
- Drawdown halve: 8% peak drop = half positions
- Drawdown hard stop: 15% = abort
"""
import numpy as np
import pandas as pd

from .data_loader import load_data
from .factors import build_factors
from .scoring import apply_weighted_score
from .threshold import build_daily_threshold, pick_by_threshold, equal_weight
from .portfolio import enforce_correlation_limit, compute_turnover
from .fib import fibonacci_drawdown_levels


def _is_rebalance_date(date: pd.Timestamp, freq: str) -> bool:
    if freq == "D":
        return True
    if freq == "W":
        return date.weekday() == 0
    if freq == "M":
        return (date + pd.offsets.BDay(1)).month != date.month
    raise ValueError("rebalance_freq 只支持 D/W/M")


def run_backtest(cfg, factor_weights=None, corr_limit=0.8, position_cap=None):
    weights = factor_weights or cfg.factor_weights
    cap = position_cap if position_cap is not None else cfg.max_position_per_asset

    bars, universe = load_data(cfg.bars_path, cfg.universe_path)

    # Full data for factors (need lookback), backtest on specified range
    factors_full = build_factors(bars, cfg)
    scored_full = apply_weighted_score(factors_full, weights)

    scored_full = scored_full.merge(universe, on=["date", "symbol"], how="left")
    scored_full["is_tradable"] = scored_full["is_tradable"].fillna(0)
    scored_full = scored_full[scored_full["is_tradable"] == 1].copy()

    threshold_df = build_daily_threshold(scored_full, cfg.lookback_threshold, cfg.threshold_quantile)
    scored_full = scored_full.merge(threshold_df[["date", "threshold"]], on="date", how="left")

    # Filter to backtest range
    scored = scored_full[(scored_full["date"] >= cfg.start_date) & (scored_full["date"] <= cfg.end_date)].copy()

    ret_wide = factors_full.pivot(index="date", columns="symbol", values="ret_1d").sort_index()
    ret_full = factors_full.set_index(["date", "symbol"])["ret_1d"].unstack().sort_index()

    dates = sorted(scored["date"].unique())
    prev_weights = {}
    daily_records = []
    peak_equity = 1.0
    max_positions = cfg.max_selected  # 最大持仓数

    for dt in dates:
        day = scored[scored["date"] == dt].dropna(subset=["score"]).copy()
        if day.empty:
            continue

        is_rebalance = _is_rebalance_date(pd.Timestamp(dt), cfg.rebalance_freq)
        threshold_val = float(day["threshold"].iloc[0])
        cost = 0.0

        if is_rebalance:
            # ===== 调仓日：完全重建 =====
            chosen = pick_by_threshold(day, threshold_val, cfg.min_selected, cfg.max_selected)
            chosen = enforce_correlation_limit(chosen, ret_wide, pd.Timestamp(dt), cfg.lookback_correlation, corr_limit)
            n = len(chosen)
            ws = equal_weight(n, cap, cfg.gross_exposure)
            now_weights = dict(zip(chosen["symbol"].tolist(), ws.tolist()))
            turnover = compute_turnover(prev_weights, now_weights)
            cost += turnover * (cfg.transaction_cost_bps / 10000)
            prev_weights = now_weights
        else:
            # ===== 非调仓日：允许追入高分新币 =====
            # 1. 按当日打分选 top N
            top_day = day.nlargest(max_positions, "score")
            chosen = enforce_correlation_limit(top_day, ret_wide, pd.Timestamp(dt), cfg.lookback_correlation, corr_limit)
            chosen_ids = set(chosen["symbol"].tolist())

            # 2. 已有持仓中，不再符合条件的就剔除
            current_ids = set(prev_weights.keys())
            to_remove = current_ids - chosen_ids
            to_add = chosen_ids - current_ids

            if to_remove:
                turnover = sum(prev_weights[sym] for sym in to_remove)
                cost += turnover * (cfg.transaction_cost_bps / 10000)
                for sym in to_remove:
                    del prev_weights[sym]

            if to_add:
                new_syms = list(to_add)
                n_new = len(new_syms)
                # 新仓位从剩余权重中分配
                total_w = sum(prev_weights.values()) if prev_weights else 0.0
                remaining_w = cfg.gross_exposure - total_w
                if remaining_w > 0 and n_new > 0:
                    add_w = min(remaining_w, cap * n_new)
                    each_w = add_w / n_new
                    for sym in new_syms:
                        prev_weights[sym] = each_w
                    cost += add_w * (cfg.transaction_cost_bps / 10000)

            # 重新等比归一
            if prev_weights:
                total = sum(prev_weights.values())
                if total > 0:
                    for sym in prev_weights:
                        prev_weights[sym] /= total
                    # cap限制
                    for sym in prev_weights:
                        prev_weights[sym] = min(prev_weights[sym], cap)
                    # 重新归一
                    total2 = sum(prev_weights.values())
                    if total2 > 0:
                        for sym in prev_weights:
                            prev_weights[sym] /= total2
                        # gross exposure
                        for sym in prev_weights:
                            prev_weights[sym] *= cfg.gross_exposure

        # ===== 计算当日收益 =====
        next_ret = 0.0
        for sym, w in prev_weights.items():
            if dt in ret_full.index and sym in ret_full.columns:
                r = ret_full.loc[dt, sym]
                if pd.notna(r):
                    next_ret += w * r

        net_ret = next_ret - cost

        # ===== 风控2: 日线止损5%清仓 =====
        if net_ret < -cfg.daily_stop_loss_pct:
            prev_weights = {}
            cost += cfg.transaction_cost_bps / 10000

        # ===== 计算模拟净值用于回撤检测 =====
        simulated_equity = 1.0
        if daily_records:
            simulated_equity = (1 + pd.Series([r["ret"] for r in daily_records])).cumprod().iloc[-1]
        simulated_equity *= (1 + net_ret)
        peak_equity = max(peak_equity, simulated_equity)
        dd_from_peak = simulated_equity / peak_equity - 1

        # ===== 风控3: 回撤减仓8% =====
        if dd_from_peak < -cfg.drawdown_halve_pct:
            if len(prev_weights) > 1:
                sorted_syms = sorted(prev_weights.items(), key=lambda x: x[1], reverse=True)
                keep = sorted_syms[:max(1, len(sorted_syms) // 2)]
                total_w = sum(w for _, w in keep)
                prev_weights = {sym: w / total_w for sym, w in keep}
                cost += cfg.transaction_cost_bps / 10000

        # ===== 风控4: 总回撤15%硬止损终止 =====
        if dd_from_peak < -cfg.drawdown_hard_stop_pct:
            prev_weights = {}
            cost += cfg.transaction_cost_bps / 10000
            daily_records.append({"date": dt, "ret": net_ret, "cost": cost, "n_pos": 0})
            break

        daily_records.append({"date": dt, "ret": net_ret, "cost": cost, "n_pos": len(prev_weights)})

    perf = pd.DataFrame(daily_records).sort_values("date").reset_index(drop=True)
    if perf.empty:
        raise ValueError("回测结果为空，请检查数据与日期区间")

    perf["equity"] = (1 + perf["ret"]).cumprod()

    ann_ret = (perf["equity"].iloc[-1] ** (365 / max(len(perf), 1))) - 1
    ann_vol = perf["ret"].std() * np.sqrt(365)
    sharpe = ann_ret / ann_vol if ann_vol > 0 else np.nan
    max_dd = (perf["equity"] / perf["equity"].cummax() - 1).min()

    fib_info = fibonacci_drawdown_levels(perf["equity"])

    summary = {
        "annual_return": float(ann_ret),
        "annual_vol": float(ann_vol),
        "sharpe": float(sharpe) if pd.notna(sharpe) else None,
        "max_drawdown": float(max_dd),
        "avg_positions": float(perf["n_pos"].mean()),
        "fib_drawdown": fib_info,
    }

    return perf, summary
