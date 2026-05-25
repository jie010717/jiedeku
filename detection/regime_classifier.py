import numpy as np
import pandas as pd
from enum import Enum


class MarketRegime(Enum):
    TRENDING_UP = "trending_up"
    TRENDING_DOWN = "trending_down"
    RANGING = "ranging"
    BREAKOUT = "breakout"


class RegimeClassifier:
    def __init__(self, cfg):
        self.ema_period = cfg.range_ema_period
        self.rsi_period = cfg.range_rsi_period
        self.adx_period = 14
        self.bb_period = 20

    def classify(self, df: pd.DataFrame) -> MarketRegime:
        if len(df) < max(self.ema_period, self.bb_period + 10):
            return MarketRegime.RANGING

        closes = df["close"].values
        highs = df["high"].values
        lows = df["low"].values

        adx = self._calc_adx(highs, lows, closes)
        bb_width = self._calc_bb_width(closes)
        ema = self._ema(closes, self.ema_period)

        last_close = closes[-1]
        last_adx = adx[-1] if len(adx) > 0 else 20
        last_bb = bb_width[-1] if len(bb_width) > 0 else 0.05
        avg_bb = np.mean(bb_width[-20:]) if len(bb_width) >= 20 else last_bb

        if last_bb > avg_bb * 1.5 and last_adx > 30:
            return MarketRegime.BREAKOUT

        if last_adx > 25:
            if last_close > ema[-1]:
                return MarketRegime.TRENDING_UP
            else:
                return MarketRegime.TRENDING_DOWN

        return MarketRegime.RANGING

    def _ema(self, data: np.ndarray, period: int) -> np.ndarray:
        alpha = 2.0 / (period + 1)
        result = np.zeros_like(data, dtype=float)
        result[0] = data[0]
        for i in range(1, len(data)):
            result[i] = alpha * data[i] + (1 - alpha) * result[i - 1]
        return result

    def _calc_adx(self, highs, lows, closes, period=14) -> np.ndarray:
        n = len(closes)
        if n < period + 1:
            return np.full(n, 20.0)
        tr = np.maximum(highs[1:] - lows[1:],
                        np.abs(highs[1:] - closes[:-1]),
                        np.abs(lows[1:] - closes[:-1]))
        dm_plus = np.where(
            (highs[1:] - highs[:-1]) > (lows[:-1] - lows[1:]),
            np.maximum(highs[1:] - highs[:-1], 0), 0)
        dm_minus = np.where(
            (lows[:-1] - lows[1:]) > (highs[1:] - highs[:-1]),
            np.maximum(lows[:-1] - lows[1:], 0), 0)

        atr = self._ema(tr, period)
        di_plus = 100 * self._ema(dm_plus, period) / np.where(atr > 0, atr, 1)
        di_minus = 100 * self._ema(dm_minus, period) / np.where(atr > 0, atr, 1)
        dx = 100 * np.abs(di_plus - di_minus) / np.where(
            (di_plus + di_minus) > 0, di_plus + di_minus, 1)
        adx = self._ema(dx, period)
        result = np.full(n, 20.0)
        result[1:] = adx
        return result

    def _calc_bb_width(self, closes: np.ndarray) -> np.ndarray:
        n = len(closes)
        width = np.zeros(n)
        for i in range(self.bb_period, n):
            window = closes[i - self.bb_period:i]
            mid = np.mean(window)
            std = np.std(window)
            if mid > 0:
                width[i] = (2 * 2 * std) / mid
        return width
