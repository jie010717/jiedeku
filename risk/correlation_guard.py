from dataclasses import dataclass
from typing import List, Optional
import numpy as np


@dataclass
class RiskDecision:
    approved: bool
    reason: str = ""
    adjusted_size: Optional[float] = None


class CorrelationGuard:
    def __init__(self, cfg):
        self.max_correlation = cfg.risk_max_correlation
        self._price_history: dict = {}

    def update_prices(self, symbol: str, price: float):
        if symbol not in self._price_history:
            self._price_history[symbol] = []
        self._price_history[symbol].append(price)
        if len(self._price_history[symbol]) > 100:
            self._price_history[symbol] = self._price_history[symbol][-100:]

    def check_correlation(self, symbol: str, current_symbols: List[str]) -> RiskDecision:
        if symbol not in self._price_history:
            return RiskDecision(True)
        if len(self._price_history[symbol]) < 20:
            return RiskDecision(True)

        target_returns = np.diff(np.log(self._price_history[symbol][-30:]))

        for existing in current_symbols:
            if existing == symbol:
                continue
            if existing not in self._price_history:
                continue
            if len(self._price_history[existing]) < 20:
                continue

            existing_returns = np.diff(np.log(self._price_history[existing][-30:]))
            min_len = min(len(target_returns), len(existing_returns))
            if min_len < 10:
                continue

            corr = np.corrcoef(
                target_returns[-min_len:],
                existing_returns[-min_len:]
            )[0, 1]

            if abs(corr) > self.max_correlation:
                return RiskDecision(
                    False,
                    f"{symbol} 与 {existing} 相关性 {corr:.2f} 超限 {self.max_correlation}"
                )

        return RiskDecision(True)
