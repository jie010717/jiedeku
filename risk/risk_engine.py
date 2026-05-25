from dataclasses import dataclass
from typing import Optional, List
from .position_limits import PositionLimitsChecker
from .drawdown_breaker import DrawdownBreaker
from .correlation_guard import CorrelationGuard
from .exposure_manager import ExposureManager


@dataclass
class RiskDecision:
    approved: bool
    reason: str = ""
    adjusted_size: Optional[float] = None


class RiskEngine:
    def __init__(self, cfg):
        self.cfg = cfg
        self.mode = cfg.risk_mode
        self.position_limits = PositionLimitsChecker(cfg)
        self.drawdown_breaker = DrawdownBreaker(cfg)
        self.correlation_guard = CorrelationGuard(cfg)
        self.exposure_manager = ExposureManager(cfg)
        self._halted = False
        self._halt_reason = ""

    def pre_trade_check(self, symbol: str, side: str, amount: float,
                        price: float, current_positions: List,
                        account_equity: float) -> RiskDecision:
        if self._halted:
            return RiskDecision(False, f"交易暂停: {self._halt_reason}")

        dd_check = self.drawdown_breaker.check()
        if not dd_check.approved:
            if self.mode == "enforce":
                self._halted = True
                self._halt_reason = dd_check.reason
                return dd_check
            return RiskDecision(True, f"[警告] {dd_check.reason}")

        pos_check = self.position_limits.check(
            symbol, amount, price, current_positions, account_equity
        )
        if not pos_check.approved:
            if self.mode == "enforce":
                return pos_check
            return RiskDecision(True, f"[警告] {pos_check.reason}",
                              pos_check.adjusted_size)

        exp_check = self.exposure_manager.check(
            side, amount, price, current_positions, account_equity
        )
        if not exp_check.approved:
            if self.mode == "enforce":
                return exp_check
            return RiskDecision(True, f"[警告] {exp_check.reason}")

        return RiskDecision(True)

    def update_equity(self, equity: float):
        self.drawdown_breaker.update_equity(equity)

    def reset_halt(self):
        self._halted = False
        self._halt_reason = ""
