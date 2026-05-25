from typing import Optional
import pandas as pd

from strategy_system.config import GlobalConfig
from exchange.ccxt_client import CcxtClient
from exchange.base import OrderSide, OrderType
from exchange.order_manager import OrderManager
from exchange.position_tracker import PositionTracker
from risk.risk_engine import RiskEngine
from detection.range_detector import RangeZone
from detection.ai_fib import AiFibSystem


class SignalRouter:
    def __init__(self, cfg: GlobalConfig, client: CcxtClient,
                 order_mgr: OrderManager, risk_engine: RiskEngine,
                 pos_tracker: PositionTracker):
        self.cfg = cfg
        self.client = client
        self.order_mgr = order_mgr
        self.risk_engine = risk_engine
        self.pos_tracker = pos_tracker
        self.ai_fib = AiFibSystem(cfg)

    def process_range_signal(self, symbol: str, zone: RangeZone,
                             df: pd.DataFrame, equity: float):
        if self.pos_tracker.has_position(symbol):
            self._manage_exit(symbol, zone, df)
            return

        fib_levels = self.ai_fib.compute_levels(df)
        if not fib_levels:
            return

        last_close = df["close"].iloc[-1]
        buy_levels = [fl for fl in fib_levels
                      if fl.price < last_close and fl.price >= zone.low]

        for fl in buy_levels[:3]:
            size = self._calc_size(fl.price, equity, fl.strength)
            if size <= 0:
                continue

            decision = self.risk_engine.pre_trade_check(
                symbol, "buy", size, fl.price,
                self.pos_tracker.get_all(), equity
            )
            if not decision.approved:
                print(f"[SignalRouter] 风控拒绝: {decision.reason}")
                continue

            actual_size = decision.adjusted_size or size
            self.order_mgr.submit_order(
                symbol, OrderSide.BUY, OrderType.LIMIT,
                actual_size, fl.price
            )
            print(f"[SignalRouter] 挂单买入 {symbol} @ {fl.price:.2f} x {actual_size:.4f}")

    def _manage_exit(self, symbol: str, zone: RangeZone, df: pd.DataFrame):
        pos = self.pos_tracker.get(symbol)
        if not pos:
            return

        last_close = df["close"].iloc[-1]
        tp_price = zone.high - (zone.high - zone.low) * self.cfg.range_take_profit_level

        if last_close >= tp_price:
            self.order_mgr.submit_order(
                symbol, OrderSide.SELL, OrderType.MARKET, pos.amount
            )
            print(f"[SignalRouter] 止盈平仓 {symbol} @ {last_close:.2f}")
            return

        stop_price = pos.entry_price * (1 - self.cfg.range_hard_stop_loss_pct)
        if last_close <= stop_price:
            self.order_mgr.submit_order(
                symbol, OrderSide.SELL, OrderType.MARKET, pos.amount
            )
            print(f"[SignalRouter] 止损平仓 {symbol} @ {last_close:.2f}")

    def _calc_size(self, price: float, equity: float, strength: float) -> float:
        base_pct = self.cfg.scalp_position_pct
        adjusted_pct = base_pct * strength
        size = (equity * adjusted_pct) / price
        return round(size, 6)
