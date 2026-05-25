import time
from pathlib import Path

import pandas as pd

from .data_loader import load_data
from .factors import build_factors
from .scoring import apply_weighted_score


def generate_realtime_signal_snapshot(cfg) -> pd.DataFrame:
    bars, universe = load_data(cfg.bars_path, cfg.universe_path)
    bars = bars[(bars["date"] >= cfg.start_date) & (bars["date"] <= cfg.end_date)].copy()

    factors = build_factors(bars, cfg)
    scored = apply_weighted_score(factors, cfg.factor_weights)
    scored = scored.merge(universe, on=["date", "symbol"], how="left")
    scored["is_tradable"] = scored["is_tradable"].fillna(0)

    latest_date = scored["date"].max()
    snap = scored[(scored["date"] == latest_date) & (scored["is_tradable"] == 1)].copy()

    # 精测入场信号（示例）
    snap["entry_signal"] = (
        (snap["score"] >= cfg.realtime_signal_score_threshold)
        & (snap["mom"] >= cfg.realtime_signal_mom_threshold)
        & (snap["vol"] <= cfg.realtime_signal_volatility_cap)
    )

    cols = ["date", "symbol", "score", "mom", "vol", "liq", "mdd", "entry_signal"]
    snap = snap[cols].sort_values("score", ascending=False).reset_index(drop=True)
    return snap


def run_realtime_scanner(cfg, max_loops: int = 1):
    out_path = Path(cfg.realtime_output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    for i in range(max_loops):
        snap = generate_realtime_signal_snapshot(cfg)
        snap.to_csv(out_path, index=False)
        print(f"[scan={i+1}] saved signals: {out_path}")

        if i + 1 < max_loops:
            time.sleep(cfg.realtime_scan_interval_sec)
