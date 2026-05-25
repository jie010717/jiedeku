from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
STAGING = DATA / "staging"
BACKTEST = DATA / "backtest"


def _calc_ohlc_error(df: pd.DataFrame) -> pd.Series:
    if "open" not in df.columns:
        return pd.Series(False, index=df.index)
    bad1 = df["high"] < df[["open", "close"]].max(axis=1)
    bad2 = df["low"] > df[["open", "close"]].min(axis=1)
    return bad1 | bad2


def main():
    bars = pd.read_parquet(STAGING / "daily_bars.parquet")
    universe = pd.read_parquet(STAGING / "universe_history.parquet")

    bars["date"] = pd.to_datetime(bars["date"])
    universe["date"] = pd.to_datetime(universe["date"])

    bars = bars.sort_values(["symbol", "date"])

    bars["ret"] = bars.groupby("symbol")["close"].pct_change()
    bars["jump_flag"] = bars["ret"].abs() > 0.5
    bars["zero_vol_flag"] = bars["volume"].fillna(0) <= 0
    bars["null_core_flag"] = bars[["close", "high", "low", "volume", "quote_volume"]].isna().any(axis=1)
    bars["ohlc_logic_flag"] = _calc_ohlc_error(bars)

    daily_tradable = (
        universe.groupby("date")["is_tradable"].sum().rename("tradable_count").reset_index()
    )

    daily_quality = (
        bars.groupby("date").agg(
            total_rows=("symbol", "count"),
            missing_rows=("null_core_flag", "sum"),
            jump_rows=("jump_flag", "sum"),
            zero_vol_rows=("zero_vol_flag", "sum"),
            ohlc_logic_rows=("ohlc_logic_flag", "sum"),
        )
        .reset_index()
        .merge(daily_tradable, on="date", how="left")
    )

    daily_quality["missing_ratio"] = daily_quality["missing_rows"] / daily_quality["total_rows"]
    daily_quality["jump_ratio"] = daily_quality["jump_rows"] / daily_quality["total_rows"]

    BACKTEST.mkdir(parents=True, exist_ok=True)
    out = BACKTEST / "data_quality_report.csv"
    daily_quality.to_csv(out, index=False)

    print("Quality report:")
    print(out)


if __name__ == "__main__":
    main()
