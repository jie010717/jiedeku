import numpy as np
import pandas as pd

from .data_loader import load_data


def _hit_exit_rules(side, pnl_now, peak_pnl, cfg):
    # 固定止盈/止损
    if pnl_now >= cfg.hourly_take_profit:
        return True, "tp"
    if pnl_now <= -cfg.hourly_stop_loss:
        return True, "sl"
    # 追踪止损
    if cfg.hourly_enable_trailing_stop and (peak_pnl - pnl_now) >= cfg.hourly_trailing_stop:
        return True, "ts"
    return False, ""


def _find_swing_points(h: pd.DataFrame, w: int):
    highs = h["high"].to_numpy()
    lows = h["low"].to_numpy()
    idx = h.index.to_list()
    swing_high_idx = []
    swing_low_idx = []
    n = len(h)
    for i in range(w, n - w):
        if highs[i] >= highs[i - w : i + w + 1].max():
            swing_high_idx.append(idx[i])
        if lows[i] <= lows[i - w : i + w + 1].min():
            swing_low_idx.append(idx[i])
    return swing_low_idx, swing_high_idx


def _zigzag_pivots(close: pd.Series, pct: float):
    """
    简化 ZigZag：
    - 当价格相对最近极值反向超过 pct 时确认一个 pivot。
    - 返回 [(idx, 'low'/'high', price), ...]
    """
    s = close.dropna()
    if len(s) < 3:
        return []

    idxs = list(s.index)
    vals = s.to_numpy(dtype=float)
    pivots = []

    direction = 0  # 1 up, -1 down, 0 unknown
    extreme_idx = idxs[0]
    extreme_price = vals[0]

    for i in range(1, len(vals)):
        idx = idxs[i]
        px = vals[i]
        move_from_extreme = (px - extreme_price) / extreme_price if extreme_price != 0 else 0.0

        if direction == 0:
            if abs(move_from_extreme) >= pct:
                direction = 1 if move_from_extreme > 0 else -1
                pivot_type = "low" if direction == 1 else "high"
                pivots.append((extreme_idx, pivot_type, extreme_price))
                extreme_idx, extreme_price = idx, px
            else:
                if px > extreme_price:
                    extreme_idx, extreme_price = idx, px
                elif px < extreme_price:
                    extreme_idx, extreme_price = idx, px
            continue

        if direction == 1:
            if px >= extreme_price:
                extreme_idx, extreme_price = idx, px
            else:
                drawdown = (extreme_price - px) / extreme_price if extreme_price != 0 else 0.0
                if drawdown >= pct:
                    pivots.append((extreme_idx, "high", extreme_price))
                    direction = -1
                    extreme_idx, extreme_price = idx, px
        else:
            if px <= extreme_price:
                extreme_idx, extreme_price = idx, px
            else:
                rebound = (px - extreme_price) / extreme_price if extreme_price != 0 else 0.0
                if rebound >= pct:
                    pivots.append((extreme_idx, "low", extreme_price))
                    direction = 1
                    extreme_idx, extreme_price = idx, px

    # 收尾补一个末端 pivot，便于拿最近波段
    if direction == 1:
        pivots.append((extreme_idx, "high", extreme_price))
    elif direction == -1:
        pivots.append((extreme_idx, "low", extreme_price))

    return pivots


def _latest_bullish_leg_zigzag(h: pd.DataFrame, zigzag_pct: float):
    pivots = _zigzag_pivots(h["close"], zigzag_pct)
    if len(pivots) < 2:
        return None
    # 从后往前找最近 low -> high
    for j in range(len(pivots) - 1, 0, -1):
        i = j - 1
        p0 = pivots[i]
        p1 = pivots[j]
        if p0[1] == "low" and p1[1] == "high" and p1[2] > p0[2]:
            return float(p0[2]), float(p1[2])
    return None


def _latest_bullish_leg(h: pd.DataFrame, swing_window: int):
    """
    寻找最近一个“低点 -> 高点”的上行波段，返回 (low, high)。
    """
    if len(h) < swing_window * 4 + 5:
        return None
    lows_idx, highs_idx = _find_swing_points(h, swing_window)
    if not lows_idx or not highs_idx:
        return None

    # 从最近高点向前找最近低点，构造 low->high 波段
    for hi in reversed(highs_idx):
        lows_before = [li for li in lows_idx if li < hi]
        if not lows_before:
            continue
        li = lows_before[-1]
        low = float(h.loc[li, "low"])
        high = float(h.loc[hi, "high"])
        if high > low:
            return low, high
    return None


def _bullish_fib_boost(day_df: pd.DataFrame, bars_hist: pd.DataFrame, cfg) -> dict:
    """
    仅在 bullish 趋势（price > EMA200）下：
    (可选) price <= fib_382 -> buy_small
    price <= fib_618 且放量 且 RSI<30 -> buy_big
    返回 symbol -> boost_multiplier
    """
    boosts = {}
    date_now = pd.Timestamp(day_df["date"].iloc[0])
    lookback_start = date_now - pd.Timedelta(hours=cfg.hourly_fib_lookback)

    for sym in day_df["symbol"].tolist():
        h = bars_hist[(bars_hist["symbol"] == sym) & (bars_hist["date"] <= date_now) & (bars_hist["date"] >= lookback_start)]
        if len(h) < max(10, cfg.hourly_fib_lookback // 3):
            boosts[sym] = 1.0
            continue

        price = float(h["close"].iloc[-1])
        h_local = h.reset_index(drop=True)
        if cfg.hourly_leg_method == "zigzag":
            leg = _latest_bullish_leg_zigzag(h_local, cfg.hourly_zigzag_pct)
            if leg is None:
                leg = _latest_bullish_leg(h_local, cfg.hourly_swing_window)
        else:
            leg = _latest_bullish_leg(h_local, cfg.hourly_swing_window)
        if leg is None:
            boosts[sym] = 1.0
            continue
        low, high = leg

        ema200 = h["close"].ewm(span=cfg.hourly_ema_period, adjust=False).mean().iloc[-1]
        trend = "bullish" if price > float(ema200) else "non_bullish"

        boost = 1.0
        if trend == "bullish":
            fib_382 = high - (high - low) * 0.382
            fib_618 = high - (high - low) * 0.618
            vol_now = float(h["volume"].iloc[-1]) if pd.notna(h["volume"].iloc[-1]) else np.nan
            vol_base = h["volume"].tail(cfg.hourly_volume_lookback).mean()
            vol_surge = (
                pd.notna(vol_now)
                and pd.notna(vol_base)
                and vol_base > 0
                and vol_now >= float(vol_base) * cfg.hourly_volume_surge_multiplier
            )
            # RSI
            delta = h["close"].diff()
            up = delta.clip(lower=0)
            down = (-delta).clip(lower=0)
            avg_up = up.rolling(cfg.hourly_rsi_period).mean().iloc[-1]
            avg_down = down.rolling(cfg.hourly_rsi_period).mean().iloc[-1]
            if pd.notna(avg_down) and avg_down > 0:
                rs = float(avg_up) / float(avg_down)
                rsi = 100.0 - (100.0 / (1.0 + rs))
            elif pd.notna(avg_up) and avg_up > 0:
                rsi = 100.0
            else:
                rsi = 50.0
            rsi_oversold = rsi < cfg.hourly_rsi_oversold

            if cfg.hourly_enable_fib_382_small_buy and price <= fib_382:
                boost = max(boost, cfg.hourly_small_buy_boost)
            if price <= fib_618 and vol_surge and rsi_oversold:
                boost = max(boost, cfg.hourly_big_buy_boost)
        boosts[sym] = boost

    return boosts


def run_hourly_longshort_backtest(cfg):
    bars, universe = load_data(cfg.hourly_bars_path, cfg.hourly_universe_path)
    bars = bars[(bars["date"] >= cfg.start_date) & (bars["date"] <= cfg.end_date)].copy()
    bars = bars.sort_values(["symbol", "date"]).reset_index(drop=True)

    bars["ret_1h"] = bars.groupby("symbol")["close"].pct_change()
    bars["mom_h"] = bars.groupby("symbol")["close"].pct_change(cfg.hourly_lookback_momentum)
    bars["vol_h"] = bars.groupby("symbol")["ret_1h"].rolling(cfg.hourly_lookback_volatility).std().reset_index(level=0, drop=True)

    snap = bars.merge(universe, on=["date", "symbol"], how="left")
    snap["is_tradable"] = snap["is_tradable"].fillna(0)
    snap = snap[snap["is_tradable"] == 1].copy()

    snap["mom_score"] = snap.groupby("date")["mom_h"].rank(pct=True)
    snap["vol_score"] = 1.0 - snap.groupby("date")["vol_h"].rank(pct=True)
    snap["score"] = 0.7 * snap["mom_score"] + 0.3 * snap["vol_score"]

    ret_wide = bars.pivot(index="date", columns="symbol", values="ret_1h").sort_index()

    close_wide = bars.pivot(index="date", columns="symbol", values="close").sort_index()
    prev_w = {}
    pos_state = {}  # sym -> {entry_px, side, peak_pnl}
    rows = []
    dates = sorted(snap["date"].unique())
    stop_tp_count = {"tp": 0, "sl": 0, "ts": 0}

    for i, dt in enumerate(dates):
        day = snap[snap["date"] == dt].dropna(subset=["score"]).copy()
        if day.empty:
            continue

        ts = pd.Timestamp(dt)
        rebalance = (i % max(cfg.hourly_rebalance_n_hours, 1) == 0)
        cost = 0.0

        if rebalance:
            longs = day.nlargest(cfg.hourly_long_count, "score")["symbol"].tolist()
            shorts = day.nsmallest(cfg.hourly_short_count, "score")["symbol"].tolist()
            shorts = [s for s in shorts if s not in longs]

            now_w = {}
            if longs:
                wl = cfg.hourly_leg_gross / len(longs)
                now_w.update({s: wl for s in longs})
            if shorts:
                ws = -cfg.hourly_leg_gross / len(shorts)
                now_w.update({s: ws for s in shorts})

            # bullish + fib 回撤加仓逻辑（仅作用于多头）
            long_day = day[day["symbol"].isin(longs)][["date", "symbol"]].copy()
            boosts = _bullish_fib_boost(long_day, bars, cfg) if not long_day.empty else {}
            for sym in longs:
                now_w[sym] = now_w.get(sym, 0.0) * boosts.get(sym, 1.0)

            # 归一化：维持多空腿总敞口不变
            long_gross = sum(v for v in now_w.values() if v > 0)
            short_gross = -sum(v for v in now_w.values() if v < 0)
            if long_gross > 0:
                long_scale = cfg.hourly_leg_gross / long_gross
                for k, v in list(now_w.items()):
                    if v > 0:
                        now_w[k] = v * long_scale
            if short_gross > 0:
                short_scale = cfg.hourly_leg_gross / short_gross
                for k, v in list(now_w.items()):
                    if v < 0:
                        now_w[k] = v * short_scale

            # 同步持仓状态：新开仓重置 entry/peak
            for sym, w in now_w.items():
                if sym not in pos_state or np.sign(w) != np.sign(prev_w.get(sym, 0.0)):
                    px = close_wide.loc[dt, sym] if (dt in close_wide.index and sym in close_wide.columns) else np.nan
                    if pd.notna(px):
                        pos_state[sym] = {"entry_px": float(px), "side": 1 if w > 0 else -1, "peak_pnl": 0.0}
            # 已离场删除状态
            for sym in list(pos_state.keys()):
                if sym not in now_w:
                    del pos_state[sym]

            turnover = sum(abs(now_w.get(k, 0.0) - prev_w.get(k, 0.0)) for k in (set(now_w) | set(prev_w)))
            cost = turnover * (cfg.transaction_cost_bps / 10000)
            prev_w = now_w

        # 先检查止盈止损，触发则当小时前移出仓位
        liquidated = []
        for sym, w in list(prev_w.items()):
            if sym not in pos_state:
                continue
            px = close_wide.loc[dt, sym] if (dt in close_wide.index and sym in close_wide.columns) else np.nan
            if pd.isna(px) or pos_state[sym]["entry_px"] <= 0:
                continue
            side = pos_state[sym]["side"]
            pnl_now = (float(px) / pos_state[sym]["entry_px"] - 1.0) * side
            pos_state[sym]["peak_pnl"] = max(pos_state[sym]["peak_pnl"], pnl_now)
            hit, reason = _hit_exit_rules(side, pnl_now, pos_state[sym]["peak_pnl"], cfg)
            if hit:
                liquidated.append(sym)
                stop_tp_count[reason] += 1

        if liquidated:
            for sym in liquidated:
                prev_w.pop(sym, None)
                pos_state.pop(sym, None)
            gross_after = sum(abs(w) for w in prev_w.values())
            if gross_after > 0:
                scale = (cfg.hourly_leg_gross * 2) / gross_after
                prev_w = {k: v * scale for k, v in prev_w.items()}

        pnl = 0.0
        for sym, w in prev_w.items():
            r = ret_wide.loc[dt, sym] if (dt in ret_wide.index and sym in ret_wide.columns) else np.nan
            if pd.notna(r):
                pnl += w * r

        # 资金费率近似扣减：每8小时一次，按绝对仓位计费
        funding = (sum(abs(w) for w in prev_w.values()) * (cfg.hourly_funding_rate_bps_per_8h / 10000) / 8.0)
        net = pnl - cost - funding

        rows.append({
            "date": ts,
            "ret": net,
            "gross": sum(abs(w) for w in prev_w.values()),
            "net": sum(prev_w.values()),
            "n_long": sum(1 for w in prev_w.values() if w > 0),
            "n_short": sum(1 for w in prev_w.values() if w < 0),
        })

    perf = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    if perf.empty:
        raise ValueError("小时级回测结果为空，请检查hourly数据")

    perf["equity"] = (1 + perf["ret"]).cumprod()
    ann_factor = 24 * 365
    ann_ret = perf["equity"].iloc[-1] ** (ann_factor / len(perf)) - 1
    ann_vol = perf["ret"].std() * np.sqrt(ann_factor)
    sharpe = ann_ret / ann_vol if ann_vol > 0 else np.nan
    max_dd = (perf["equity"] / perf["equity"].cummax() - 1).min()

    summary = {
        "annual_return": float(ann_ret),
        "annual_vol": float(ann_vol),
        "sharpe": float(sharpe) if pd.notna(sharpe) else None,
        "max_drawdown": float(max_dd),
        "avg_gross": float(perf["gross"].mean()),
        "avg_net": float(perf["net"].mean()),
        "avg_n_long": float(perf["n_long"].mean()),
        "avg_n_short": float(perf["n_short"].mean()),
        "tp_count": int(stop_tp_count["tp"]),
        "sl_count": int(stop_tp_count["sl"]),
        "ts_count": int(stop_tp_count["ts"]),
    }
    return perf, summary
