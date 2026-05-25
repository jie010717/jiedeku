import time
import threading
import pandas as pd
from typing import Dict, List, Optional

from strategy_system.config import GlobalConfig
from exchange.ccxt_client import CcxtClient
from exchange.base import OrderSide, OrderType, Order
from exchange.order_manager import OrderManager
from exchange.position_tracker import PositionTracker
from risk.risk_engine import RiskEngine
from detection.range_detector import RangeDetector, RangeZone


class GridOrder:
    def __init__(self, level: float, price: float, weight: float):
        self.level = level
        self.price = price
        self.weight = weight
        self.order_id: Optional[str] = None
        self.filled: bool = False


class RangeTrader:
    def __init__(self, cfg: GlobalConfig, client: CcxtClient,
                 order_mgr: OrderManager, risk_engine: RiskEngine,
                 pos_tracker: PositionTracker):
        self.cfg = cfg
        self.client = client
        self.order_mgr = order_mgr
        self.risk_engine = risk_engine
        self.pos_tracker = pos_tracker
        self.range_detector = RangeDetector(cfg)

        self._running = False
        self._current_zone: Optional[RangeZone] = None
        self._grid_orders: List[GridOrder] = []
        self._interval = 15

    def run(self):
        self._running = True
        print("[RangeTrader] 区间交易引擎启动")
        while self._running:
            try:
                self._tick()
            except Exception as e:
                print(f"[RangeTrader] 异常: {e}")
            time.sleep(self._interval)

    def stop(self):
        self._running = False
        self._cancel_grid()
        print("[RangeTrader] 区间交易引擎停止")

    def _tick(self):
        symbol = self.cfg.range_symbol.replace("-", "/")
        klines = self.client.get_klines(symbol, "1h", self.cfg.range_lookback + 10)
        if not klines:
            return

        df = pd.DataFrame(klines,
                          columns=["timestamp", "open", "high", "low", "close", "volume"])
        zone = self.range_detector.detect(df, "1h")

        if zone is None or zone.status == "broken":
            if self._current_zone:
                print("[RangeTrader] 区间突破，撤销网格")
                self._cancel_grid()
                self._current_zone = None
            return

        if self._zone_changed(zone):
            self._cancel_grid()
            self._current_zone = zone
            self._place_grid(symbol, zone)

    def _zone_changed(self, new_zone: RangeZone) -> bool:
        if not self._current_zone:
            return True
        tolerance = (self._current_zone.high - self._current_zone.low) * 0.02
        return (abs(new_zone.low - self._current_zone.low) > tolerance or
                abs(new_zone.high - self._current_zone.high) > tolerance)

    def _place_grid(self, symbol: str, zone: RangeZone):
        balance = self.client.get_balance()
        equity = balance.total
        diff = zone.high - zone.low

        for level, weight in zip(self.cfg.range_grid_levels, self.cfg.range_grid_weights):
            price = zone.high - diff * level
            size = (equity * weight * self.cfg.scalp_position_pct) / price

            decision = self.risk_engine.pre_trade_check(
                symbol, "buy", size, price,
                self.pos_tracker.get_all(), equity
            )
            if not decision.approved:
                continue

            actual_size = decision.adjusted_size or size
            order = self.order_mgr.submit_order(
                symbol, OrderSide.BUY, OrderType.LIMIT, actual_size, price
            )
            if order:
                go = GridOrder(level, price, weight)
                go.order_id = order.id
                self._grid_orders.append(go)

        print(f"[RangeTrader] 网格挂单 {len(self._grid_orders)} 层 "
              f"[{zone.low:.2f} - {zone.high:.2f}]")

    def _cancel_grid(self):
        symbol = self.cfg.range_symbol.replace("-", "/")
        for go in self._grid_orders:
            if go.order_id and not go.filled:
                self.order_mgr.cancel(go.order_id, symbol)
        self._grid_orders.clear()
