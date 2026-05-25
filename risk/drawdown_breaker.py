import time
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RiskDecision:
    approved: bool
    reason: str = ""
    adjusted_size: Optional[float] = None


class DrawdownBreaker:
    def __init__(self, cfg):
        self.max_daily_dd = cfg.risk_max_daily_drawdown
        self.max_total_dd = cfg.risk_max_total_drawdown
        self.circuit_breaker_hours = cfg.risk_circuit_breaker_hours

        self._peak_equity = 0.0
        self._daily_start_equity = 0.0
        self._current_equity = 0.0
        self._last_reset_day = ""
        self._halted_until: Optional[float] = None

    def update_equity(self, equity: float):
        self._current_equity = equity
        if equity > self._peak_equity:
            self._peak_equity = equity

        today = time.strftime("%Y-%m-%d")
        if today != self._last_reset_day:
            self._daily_start_equity = equity
            self._last_reset_day = today

    def check(self) -> RiskDecision:
        if self._halted_until and time.time() < self._halted_until:
            remaining = (self._halted_until - time.time()) / 3600
            return RiskDecision(False, f"熔断中，剩余 {remaining:.1f}h")

        if self._halted_until and time.time() >= self._halted_until:
            self._halted_until = None
            self._peak_equity = self._current_equity

        if self._peak_equity <= 0:
            return RiskDecision(True)

        total_dd = (self._peak_equity - self._current_equity) / self._peak_equity
        if total_dd >= self.max_total_dd:
            self._halted_until = time.time() + self.circuit_breaker_hours * 3600
            return RiskDecision(
                False,
                f"总回撤 {total_dd:.2%} >= {self.max_total_dd:.2%}，触发熔断"
            )

        if self._daily_start_equity > 0:
            daily_dd = (self._daily_start_equity - self._current_equity) / self._daily_start_equity
            if daily_dd >= self.max_daily_dd:
                return RiskDecision(
                    False,
                    f"日内回撤 {daily_dd:.2%} >= {self.max_daily_dd:.2%}"
                )

        return RiskDecision(True)
