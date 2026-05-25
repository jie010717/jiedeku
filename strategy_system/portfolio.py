import numpy as np
import pandas as pd


def enforce_correlation_limit(chosen: pd.DataFrame, returns_wide: pd.DataFrame, asof_date: pd.Timestamp, lookback: int, corr_limit: float):
    syms = chosen["symbol"].tolist()
    hist = returns_wide.loc[:asof_date].tail(lookback)
    hist = hist[syms].dropna(axis=1, how="all")
    if hist.shape[1] <= 1:
        return chosen

    corr = hist.corr().fillna(0)
    kept = []
    for sym in chosen.sort_values("score", ascending=False)["symbol"]:
        if not kept:
            kept.append(sym)
            continue
        max_corr = corr.loc[sym, kept].abs().max() if sym in corr.index else 0
        if max_corr <= corr_limit:
            kept.append(sym)
    return chosen[chosen["symbol"].isin(kept)].copy()


def compute_turnover(prev_w: dict, now_w: dict) -> float:
    keys = set(prev_w) | set(now_w)
    return sum(abs(now_w.get(k, 0.0) - prev_w.get(k, 0.0)) for k in keys)
