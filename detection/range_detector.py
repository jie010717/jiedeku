import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class RangeZone:
    low: float
    high: float
    quality_score: float
    status: str  # forming / confirmed / breaking / broken
    timeframe: str
    touches_low: int = 0
    touches_high: int = 0
    duration_bars: int = 0


class RangeDetector:
    def __init__(self, cfg):
        self.lookback = cfg.range_lookback
        self.max_width_pct = cfg.range_max_width_pct
        self.min_touches = cfg.range_min_touches
        self.breakout_buffer = cfg.range_breakout_buffer

    def detect(self, df: pd.DataFrame, timeframe: str = "1h") -> Optional[RangeZone]:
        if len(df) < self.lookback:
            return None

        recent = df.tail(self.lookback).copy()
        highs = recent["high"].values
        lows = recent["low"].values
        closes = recent["close"].values

        resistance = np.percentile(highs, 95)
        support = np.percentile(lows, 5)

        width_pct = (resistance - support) / support
        if width_pct > self.max_width_pct or width_pct <= 0:
            return None

        buffer = (resistance - support) * 0.05
        touches_high = int(np.sum(highs >= resistance - buffer))
        touches_low = int(np.sum(lows <= support + buffer))

        if touches_high < self.min_touches or touches_low < self.min_touches:
            return None

        last_close = closes[-1]
        upper_break = resistance * (1 + self.breakout_buffer)
        lower_break = support * (1 - self.breakout_buffer)

        if last_close > upper_break or last_close < lower_break:
            status = "broken"
        elif last_close > resistance or last_close < support:
            status = "breaking"
        elif touches_high >= self.min_touches and touches_low >= self.min_touches:
            status = "confirmed"
        else:
            status = "forming"

        quality = min(10.0, (touches_high + touches_low) * 1.5
                      + (self.lookback / 24) * 0.5)

        return RangeZone(
            low=support, high=resistance,
            quality_score=quality, status=status,
            timeframe=timeframe,
            touches_low=touches_low, touches_high=touches_high,
            duration_bars=self.lookback,
        )
