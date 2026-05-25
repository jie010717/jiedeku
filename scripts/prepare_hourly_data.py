from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
STAGING = ROOT / "data" / "staging"


def _read_any(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path)


def _pick(name: str) -> Path:
    pq = RAW / f"{name}.parquet"
    csv = RAW / f"{name}.csv"
    if pq.exists():
        return pq
    if csv.exists():
        return csv
    raise FileNotFoundError(f"缺少 {name}.csv/.parquet")


def main():
    STAGING.mkdir(parents=True, exist_ok=True)

    bars = _read_any(_pick("hourly_bars"))
    bars["date"] = pd.to_datetime(bars["date"], utc=True).dt.tz_convert(None)
    bars["symbol"] = bars["symbol"].astype(str).str.upper().str.strip()
    bars = bars.drop_duplicates(["date", "symbol"]).sort_values(["symbol", "date"]).reset_index(drop=True)
    bars.to_parquet(STAGING / "hourly_bars.parquet", index=False)

    if (RAW / "hourly_universe_history.parquet").exists() or (RAW / "hourly_universe_history.csv").exists():
        uni = _read_any(_pick("hourly_universe_history"))
    else:
        uni = bars[["date", "symbol"]].copy()
        uni["is_tradable"] = 1
    uni["date"] = pd.to_datetime(uni["date"], utc=True).dt.tz_convert(None)
    uni["symbol"] = uni["symbol"].astype(str).str.upper().str.strip()
    uni["is_tradable"] = pd.to_numeric(uni["is_tradable"], errors="coerce").fillna(0).astype(int).clip(0, 1)
    uni = uni.drop_duplicates(["date", "symbol"]).sort_values(["date", "symbol"]).reset_index(drop=True)
    uni.to_parquet(STAGING / "hourly_universe_history.parquet", index=False)

    print("Prepared hourly staging data")


if __name__ == "__main__":
    main()
