from pathlib import Path

import pandas as pd


def _read_table(path: str) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"找不到数据文件: {path}")

    if p.suffix.lower() == ".parquet":
        return pd.read_parquet(p)
    if p.suffix.lower() == ".csv":
        return pd.read_csv(p)
    raise ValueError(f"不支持的文件格式: {p.suffix}")


def load_data(bars_path: str, universe_path: str):
    bars = _read_table(bars_path)
    universe = _read_table(universe_path)

    bars["date"] = pd.to_datetime(bars["date"])
    universe["date"] = pd.to_datetime(universe["date"])

    required_cols = {"date", "symbol", "close", "high", "low", "volume", "quote_volume"}
    missing = required_cols - set(bars.columns)
    if missing:
        raise ValueError(f"bars 数据缺少字段: {missing}")

    u_required = {"date", "symbol", "is_tradable"}
    u_missing = u_required - set(universe.columns)
    if u_missing:
        raise ValueError(f"universe 数据缺少字段: {u_missing}")

    if "market_cap" not in bars.columns:
        bars["market_cap"] = pd.NA

    bars = bars.sort_values(["symbol", "date"]).reset_index(drop=True)
    universe = universe.sort_values(["date", "symbol"]).reset_index(drop=True)

    return bars, universe
