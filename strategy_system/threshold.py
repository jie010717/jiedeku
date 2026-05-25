import numpy as np
import pandas as pd


def dynamic_threshold(series: pd.Series, lookback: int, q: float) -> pd.Series:
    # 对“每日横截面均值分数”做滚动分位阈值
    return series.rolling(lookback, min_periods=max(10, lookback // 3)).quantile(q)


def build_daily_threshold(score_df: pd.DataFrame, lookback: int, q: float) -> pd.DataFrame:
    daily = score_df.groupby("date")["score"].mean().sort_index().to_frame("market_score")
    daily["threshold"] = dynamic_threshold(daily["market_score"], lookback, q)
    daily["threshold"] = daily["threshold"].bfill()
    return daily.reset_index()


def pick_by_threshold(day_df: pd.DataFrame, threshold_value: float, min_n: int, max_n: int) -> pd.DataFrame:
    chosen = day_df[day_df["score"] >= threshold_value].copy()
    if len(chosen) < min_n:
        chosen = day_df.nlargest(min_n, "score").copy()
    if len(chosen) > max_n:
        chosen = chosen.nlargest(max_n, "score").copy()
    return chosen


def equal_weight(n: int, cap: float, gross: float) -> np.ndarray:
    if n <= 0:
        return np.array([])
    w = np.repeat(gross / n, n)
    w = np.minimum(w, cap)
    s = w.sum()
    if s > 0:
        w = w / s * gross
    return w
