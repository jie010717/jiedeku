from dataclasses import dataclass
from typing import List, Optional


@dataclass
class RiskDecision:
    approved: bool
    reason: str = ""
    adjusted_size: Optional[float] = None


class ExposureManager:
    def __init__(self, cfg):
        self.max_net_exposure = cfg.risk_max_net_exposure
        self.max_leverage = cfg.risk_max_leverage

    def check(self, side: str, amount: float, price: float,
              current_positions: List, account_equity: float) -> RiskDecision:
        if account_equity <= 0:
            return RiskDecision(False, "账户权益为零")

        long_exposure = 0.0
        short_exposure = 0.0

        for pos in current_positions:
            value = pos.amount * pos.entry_price
            if pos.side.value == "long":
                long_exposure += value
            else:
                short_exposure += value

        order_value = amount * price
        if side == "buy":
            long_exposure += order_value
        else:
            short_exposure += order_value

        gross = (long_exposure + short_exposure) / account_equity
        if gross > self.max_leverage:
            return RiskDecision(
                False,
                f"总杠杆 {gross:.1f}x 超限 {self.max_leverage:.1f}x"
            )

        net = abs(long_exposure - short_exposure) / account_equity
        if net > self.max_net_exposure:
            return RiskDecision(
                False,
                f"净敞口 {net:.1%} 超限 {self.max_net_exposure:.1%}"
            )

        return RiskDecision(True)
