import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class FibLevel:
    ratio: float
    price: float
    label: str
    strength: float = 1.0


class AiFibSystem:
    FIB_RATIOS = [0.236, 0.382, 0.5, 0.618, 0.786]

    def __init__(self, cfg):
        self.zigzag_pct = cfg.hourly_zigzag_pct
        self.lookback = cfg.hourly_fib_lookback
        self.vol_lookback = 20

    def compute_levels(self, df: pd.DataFrame) -> List[FibLevel]:
        if len(df) < self.lookback:
            return []

        recent = df.tail(self.lookback).copy()
        pivots = self._zigzag_pivots(recent)
        if len(pivots) < 2:
            return self._static_fib(recent)

        swing_high = max(p[1] for p in pivots)
        swing_low = min(p[1] for p in pivots)

        vol = recent["close"].pct_change().std()
        vol_factor = 1.0 + np.clip(vol - 0.02, -0.01, 0.03) * 10

        levels = []
        diff = swing_high - swing_low
        for ratio in self.FIB_RATIOS:
            adjusted_ratio = ratio * vol_factor
            price = swing_high - diff * adjusted_ratio
            strength = self._calc_strength(recent, price)
            levels.append(FibLevel(
                ratio=adjusted_ratio,
                price=price,
                label=f"Fib {ratio:.1%}",
                strength=strength,
            ))

        return sorted(levels, key=lambda x: x.price, reverse=True)

    def _zigzag_pivots(self, df: pd.DataFrame) -> List[Tuple[int, float]]:
        closes = df["close"].values
        pivots = []
        last_pivot = closes[0]
        last_dir = 0
        last_idx = 0

        for i in range(1, len(closes)):
            change = (closes[i] - last_pivot) / last_pivot
            if change >= self.zigzag_pct and last_dir <= 0:
                pivots.append((last_idx, last_pivot))
                last_pivot = closes[i]
                last_dir = 1
                last_idx = i
            elif change <= -self.zigzag_pct and last_dir >= 0:
                pivots.append((last_idx, last_pivot))
                last_pivot = closes[i]
                last_dir = -1
                last_idx = i
            elif (last_dir == 1 and closes[i] > last_pivot):
                last_pivot = closes[i]
                last_idx = i
            elif (last_dir == -1 and closes[i] < last_pivot):
                last_pivot = closes[i]
                last_idx = i

        pivots.append((last_idx, last_pivot))
        return pivots

    def _static_fib(self, df: pd.DataFrame) -> List[FibLevel]:
        high = df["high"].max()
        low = df["low"].min()
        diff = high - low
        levels = []
        for ratio in self.FIB_RATIOS:
            price = high - diff * ratio
            levels.append(FibLevel(ratio=ratio, price=price,
                                   label=f"Fib {ratio:.1%}", strength=0.5))
        return levels

    def _calc_strength(self, df: pd.DataFrame, price: float) -> float:
        closes = df["close"].values
        volumes = df["volume"].values if "volume" in df.columns else np.ones(len(closes))
        tolerance = price * 0.005
        near_mask = np.abs(closes - price) <= tolerance
        if not np.any(near_mask):
            return 0.3
        vol_at_level = volumes[near_mask].sum()
        avg_vol = volumes.mean() * near_mask.sum()
        if avg_vol == 0:
            return 0.5
        return min(1.0, 0.3 + 0.7 * (vol_at_level / avg_vol))
