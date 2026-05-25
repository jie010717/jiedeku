import numpy as np
import pandas as pd


def _rolling_drawdown(close: pd.Series, window: int) -> pd.Series:
    roll_max = close.rolling(window).max()
    dd = close / roll_max - 1.0
    return dd.rolling(window).min()


def _cross_section_score(series: pd.Series, higher_better: bool = True) -> pd.Series:
    rank = series.rank(method="average", pct=True)
    if not higher_better:
        rank = 1.0 - rank
    # 映射到 0~10
    return (rank * 10).clip(0, 10)


def build_factors(bars: pd.DataFrame, cfg) -> pd.DataFrame:
    df = bars.copy()
    df["ret_1d"] = df.groupby("symbol")["close"].pct_change()
    df["mom"] = df.groupby("symbol")["close"].pct_change(cfg.lookback_momentum)
    df["vol"] = df.groupby("symbol")["ret_1d"].rolling(cfg.lookback_volatility).std().reset_index(level=0, drop=True)
    df["liq"] = df.groupby("symbol")["quote_volume"].rolling(cfg.lookback_liquidity).mean().reset_index(level=0, drop=True)
    df["mdd"] = df.groupby("symbol")["close"].apply(lambda s: _rolling_drawdown(s, cfg.lookback_volatility)).reset_index(level=0, drop=True)

    if df["market_cap"].notna().any():
        df["size_raw"] = np.log(df["market_cap"].astype(float).replace(0, np.nan))
    else:
        df["size_raw"] = np.log(df["quote_volume"].replace(0, np.nan))

    scores = []
    for dt, g in df.groupby("date"):
        out = g[["date", "symbol", "ret_1d", "mom", "vol", "liq", "mdd", "size_raw"]].copy()
        out["momentum"] = _cross_section_score(out["mom"], higher_better=True)
        out["volatility"] = _cross_section_score(out["vol"], higher_better=False)
        out["liquidity"] = _cross_section_score(out["liq"], higher_better=True)
        out["drawdown"] = _cross_section_score(out["mdd"], higher_better=True)
        out["size"] = _cross_section_score(out["size_raw"], higher_better=True)
        scores.append(out)

    factors = pd.concat(scores, ignore_index=True)
    return factors
