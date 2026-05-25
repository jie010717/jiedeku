import pandas as pd


def apply_weighted_score(factors: pd.DataFrame, weights: dict) -> pd.DataFrame:
    df = factors.copy()
    df["score"] = (
        df["momentum"] * weights["momentum"]
        + df["volatility"] * weights["volatility"]
        + df["liquidity"] * weights["liquidity"]
        + df["drawdown"] * weights["drawdown"]
        + df["size"] * weights["size"]
    )
    return df
