import numpy as np
import pandas as pd

from .data_loader import load_data


def _find_range_zone(hist: pd.DataFrame, min_touches: int):
    high = float(hist["high"].max())
    low = float(hist["low"].min())
    if high <= low:
        return None

    band = (high - low) * 0.01
    touch_high = int((hist["high"] >= high - band).sum())
    touch_low = int((hist["low"] <= low + band).sum())
    if touch_high >= min_touches and touch_low >= min_touches:
        return low, high
    return None


def _fib_price(low: float, high: float, lvl: float):
    return high - (high - low) * lvl


def _calc_rsi(close: pd.Series, period: int) -> pd.Series:
    delta = close.diff()
    up = delta.clip(lower=0)
    down = (-delta).clip(lower=0)
    avg_up = up.rolling(period).mean()
    avg_down = down.rolling(period).mean()
    rs = avg_up / avg_down.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(50.0)


def run_range_fib_grid_backtest(cfg):
    bars, _ = load_data(cfg.hourly_bars_path, cfg.hourly_universe_path)
    bars = bars[(bars["date"] >= cfg.start_date) & (bars["date"] <= cfg.end_date)].copy()
    bars = bars[bars["symbol"] == cfg.range_symbol].sort_values("date").reset_index(drop=True)
    if bars.empty:
        raise ValueError(f"找不到 symbol 数据: {cfg.range_symbol}")

    bars["ret_1h"] = bars["close"].pct_change().fillna(0.0)
    bars["ema"] = bars["close"].ewm(span=cfg.range_ema_period, adjust=False).mean()
    bars["rsi"] = _calc_rsi(bars["close"], cfg.range_rsi_period)

    levels = cfg.range_grid_levels
    weights = cfg.range_grid_weights
    if len(levels) != len(weights):
        raise ValueError("range_grid_levels 与 range_grid_weights 长度必须一致")

    open_lots = []
    # lot: {entry, size, level, active}
    zone = None
    rows = []
    breakout_count = 0
    hard_stop_count = 0
    buy_count = 0
    sell_count = 0

    for i in range(len(bars)):
        row = bars.iloc[i]
        dt = row["date"]
        px = float(row["close"])
        ema = float(row["ema"])
        rsi = float(row["rsi"])

        if i < cfg.range_lookback:
            rows.append({"date": dt, "ret": 0.0, "equity": np.nan, "pos": 0.0})
            continue

        hist = bars.iloc[i - cfg.range_lookback : i]

        # 识别震荡区间
        cand = _find_range_zone(hist, cfg.range_min_touches)
        if cand is not None:
            low, high = cand
            width_pct = (high - low) / low if low > 0 else 999
            if width_pct <= cfg.range_max_width_pct:
                zone = (low, high)

        # 无区间则空仓等待
        if zone is None:
            open_lots = []
            rows.append({"date": dt, "ret": 0.0, "equity": np.nan, "pos": 0.0})
            continue

        low, high = zone
        resistance = high
        up_break = px > high * (1 + cfg.range_breakout_buffer)
        dn_break = px < low * (1 - cfg.range_breakout_buffer)

        # 突破则止损并清仓，重新找区间
        if up_break or dn_break:
            open_lots = []
            zone = None
            breakout_count += 1
            rows.append({"date": dt, "ret": 0.0, "equity": np.nan, "pos": 0.0})
            continue

        # 入场条件：if price <= fib_618: buy()
        fib_618 = _fib_price(low, high, 0.618)
        fib_786 = _fib_price(low, high, 0.786)
        # EMA过滤趋势 + RSI过滤极端（低位买）
        buy_filter = (px >= ema) and (rsi <= cfg.range_rsi_buy_max)
        if px <= fib_618 and buy_filter:
            # 保留斐波那契分层仓位分配，但触发条件统一为 fib_618
            for lvl, w in zip(levels, weights):
                exists = any(abs(l["level"] - lvl) < 1e-9 and l["active"] for l in open_lots)
                if not exists:
                    open_lots.append({"entry": px, "size": float(w), "level": float(lvl), "active": True})
                    buy_count += 1

        # 加仓条件：if price <= fib_786: buy_more()
        if px <= fib_786 and open_lots and buy_filter:
            exists_add = any(abs(l["level"] - 0.786) < 1e-9 and l["active"] for l in open_lots)
            if not exists_add:
                add_size = float(weights[-1]) if weights else 0.0
                if add_size > 0:
                    open_lots.append({"entry": px, "size": add_size, "level": 0.786, "active": True})
                    buy_count += 1

        # 持仓硬止损（必须）：跌破持仓均价阈值强平
        active_lots = [l for l in open_lots if l["active"]]
        if active_lots:
            total_size = sum(l["size"] for l in active_lots)
            if total_size > 0:
                avg_entry = sum(l["entry"] * l["size"] for l in active_lots) / total_size
                hard_stop_px = avg_entry * (1 - cfg.range_hard_stop_loss_pct)
                if px <= hard_stop_px:
                    for l in open_lots:
                        if l["active"]:
                            l["active"] = False
                            sell_count += 1
                    hard_stop_count += 1
                    rows.append({"date": dt, "ret": 0.0, "equity": np.nan, "pos": 0.0})
                    continue

        # 清仓：if price >= resistance: close_all()
        if px >= resistance and open_lots:
            for l in open_lots:
                if l["active"]:
                    l["active"] = False
                    sell_count += 1

        # 高位卖出：if price >= fib_382: sell_partial()
        fib_382 = _fib_price(low, high, 0.382)
        sell_filter = (px <= ema) or (rsi >= cfg.range_rsi_sell_min)
        if px < resistance and px >= fib_382 and open_lots and sell_filter:
            active_lots = [l for l in open_lots if l["active"] and l["entry"] < px]
            if active_lots:
                # partial: 每次只卖出一层（先卖最近买入的一层）
                lot = active_lots[-1]
                lot["active"] = False
                sell_count += 1

        pos = sum(l["size"] for l in open_lots if l["active"])
        ret = pos * float(row["ret_1h"])
        rows.append({"date": dt, "ret": ret, "equity": np.nan, "pos": pos})

    perf = pd.DataFrame(rows).dropna(subset=["date"]).copy()
    perf["equity"] = (1 + perf["ret"]).cumprod()

    ann_factor = 24 * 365
    ann_ret = perf["equity"].iloc[-1] ** (ann_factor / max(len(perf), 1)) - 1
    ann_vol = perf["ret"].std() * np.sqrt(ann_factor)
    sharpe = ann_ret / ann_vol if ann_vol > 0 else np.nan
    max_dd = (perf["equity"] / perf["equity"].cummax() - 1).min()

    summary = {
        "symbol": cfg.range_symbol,
        "annual_return": float(ann_ret),
        "annual_vol": float(ann_vol),
        "sharpe": float(sharpe) if pd.notna(sharpe) else None,
        "max_drawdown": float(max_dd),
        "breakout_stop_count": int(breakout_count),
        "hard_stop_count": int(hard_stop_count),
        "buy_count": int(buy_count),
        "sell_count": int(sell_count),
        "avg_position": float(perf["pos"].mean()),
    }
    return perf, summary
