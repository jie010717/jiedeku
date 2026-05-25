from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from strategy_system.universe_rules import build_mainstream_universe_history


STAGING = ROOT / "data" / "staging"


def main(top_n: int = 20, lookback_days: int = 90):
    bars = pd.read_parquet(STAGING / "daily_bars.parquet")
    out = build_mainstream_universe_history(
        bars=bars,
        top_n=top_n,
        lookback_days=lookback_days,
        refresh_freq="MS",
    )
    out.to_parquet(STAGING / "universe_history.parquet", index=False)
    print("Updated universe_history.parquet with mainstream coin rule")


if __name__ == "__main__":
    main()
