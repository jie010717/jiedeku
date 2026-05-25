from dataclasses import dataclass
from typing import List, Optional


@dataclass
class RiskDecision:
    approved: bool
    reason: str = ""
    adjusted_size: Optional[float] = None


class PositionLimitsChecker:
    def __init__(self, cfg):
        self.max_per_asset = cfg.max_position_per_asset
        self.max_open_orders = cfg.live_max_open_orders
        self.max_leverage = cfg.risk_max_leverage

    def check(self, symbol: str, amount: float, price: float,
              current_positions: List, account_equity: float) -> RiskDecision:
        if account_equity <= 0:
            return RiskDecision(False, "账户权益为零")

        order_value = amount * price
        position_ratio = order_value / account_equity

        if position_ratio > self.max_per_asset:
            adjusted = (self.max_per_asset * account_equity) / price
            return RiskDecision(
                False,
                f"{symbol} 仓位占比 {position_ratio:.1%} 超限 {self.max_per_asset:.1%}",
                adjusted,
            )

        existing_value = 0.0
        for pos in current_positions:
            if pos.symbol == symbol:
                existing_value += pos.amount * pos.entry_price

        total_ratio = (existing_value + order_value) / account_equity
        if total_ratio > self.max_per_asset:
            remaining = (self.max_per_asset * account_equity - existing_value)
            adjusted = max(0, remaining / price)
            return RiskDecision(
                False,
                f"{symbol} 累计仓位 {total_ratio:.1%} 超限",
                adjusted,
            )

        if len(current_positions) >= self.max_open_orders:
            return RiskDecision(False, f"持仓数量已达上限 {self.max_open_orders}")

        return RiskDecision(True)
