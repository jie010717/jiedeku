from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
STAGING = DATA / "staging"


def _pick_input(name: str) -> Path:
    csv = RAW / f"{name}.csv"
    pq = RAW / f"{name}.parquet"
    if pq.exists():
        return pq
    if csv.exists():
        return csv
    raise FileNotFoundError(f"缺少原始数据: {csv} 或 {pq}")


def _read_any(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path)


def prepare_bars(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["date"] = pd.to_datetime(out["date"], utc=True).dt.tz_convert(None).dt.normalize()
    out["symbol"] = out["symbol"].astype(str).str.upper().str.strip()

    num_cols = ["close", "high", "low", "volume", "quote_volume"]
    for c in num_cols:
        out[c] = pd.to_numeric(out[c], errors="coerce")

    if "market_cap" in out.columns:
        out["market_cap"] = pd.to_numeric(out["market_cap"], errors="coerce")
    else:
        out["market_cap"] = np.nan

    out = out.drop_duplicates(subset=["date", "symbol"], keep="last")
    out = out.sort_values(["symbol", "date"]).reset_index(drop=True)
    return out


def prepare_universe(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["date"] = pd.to_datetime(out["date"], utc=True).dt.tz_convert(None).dt.normalize()
    out["symbol"] = out["symbol"].astype(str).str.upper().str.strip()
    out["is_tradable"] = pd.to_numeric(out["is_tradable"], errors="coerce").fillna(0).astype(int).clip(0, 1)
    out = out.drop_duplicates(subset=["date", "symbol"], keep="last")
    out = out.sort_values(["date", "symbol"]).reset_index(drop=True)
    return out


def main():
    STAGING.mkdir(parents=True, exist_ok=True)

    bars_raw = _read_any(_pick_input("daily_bars"))
    universe_raw = _read_any(_pick_input("universe_history"))

    bars = prepare_bars(bars_raw)
    universe = prepare_universe(universe_raw)

    bars.to_parquet(STAGING / "daily_bars.parquet", index=False)
    universe.to_parquet(STAGING / "universe_history.parquet", index=False)

    print("Prepared:")
    print(STAGING / "daily_bars.parquet")
    print(STAGING / "universe_history.parquet")


if __name__ == "__main__":
    main()
