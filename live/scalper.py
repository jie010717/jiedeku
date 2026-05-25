import time
import threading
import pandas as pd
from typing import Optional, Dict

from strategy_system.config import GlobalConfig
from exchange.ccxt_client import CcxtClient
from exchange.base import OrderSide, OrderType
from exchange.order_manager import OrderManager
from exchange.position_tracker import PositionTracker
from risk.risk_engine import RiskEngine
from detection.range_detector import RangeDetector, RangeZone
from detection.ai_fib import AiFibSystem


class ScalpPosition:
    def __init__(self, symbol: str, entry_price: float, amount: float,
                 target_price: float, stop_price: float):
        self.symbol = symbol
        self.entry_price = entry_price
        self.amount = amount
        self.target_price = target_price
        self.stop_price = stop_price
        self.entry_time = time.time()


class Scalper:
    def __init__(self, cfg: GlobalConfig, client: CcxtClient,
                 order_mgr: OrderManager, risk_engine: RiskEngine,
                 pos_tracker: PositionTracker):
        self.cfg = cfg
        self.client = client
        self.order_mgr = order_mgr
        self.risk_engine = risk_engine
        self.pos_tracker = pos_tracker
        self.range_detector = RangeDetector(cfg)
        self.ai_fib = AiFibSystem(cfg)

        self._running = False
        self._positions: Dict[str, ScalpPosition] = {}
        self._lock = threading.Lock()
        self._interval = 10

    def run(self):
        self._running = True
        print("[Scalper] 做T引擎启动")
        while self._running:
            try:
                self._tick()
            except Exception as e:
                print(f"[Scalper] 异常: {e}")
            time.sleep(self._interval)

    def stop(self):
        self._running = False
        print("[Scalper] 做T引擎停止")

    def _tick(self):
        self._check_exits()

        with self._lock:
            if len(self._positions) >= self.cfg.scalp_max_concurrent:
                return

        symbol = self.cfg.range_symbol.replace("-", "/")
        klines = self.client.get_klines(symbol, "5m", 100)
        if not klines:
            return

        df = pd.DataFrame(klines,
                          columns=["timestamp", "open", "high", "low", "close", "volume"])
        zone = self.range_detector.detect(df, "5m")
        if not zone or zone.status != "confirmed":
            return

        fib_levels = self.ai_fib.compute_levels(df)
        last_close = df["close"].iloc[-1]

        buy_levels = [fl for fl in fib_levels
                      if fl.price < last_close
                      and fl.price >= zone.low
                      and fl.ratio >= 0.5]

        if not buy_levels:
            return

        best = buy_levels[0]
        balance = self.client.get_balance()
        size = (balance.total * self.cfg.scalp_position_pct) / best.price

        decision = self.risk_engine.pre_trade_check(
            symbol, "buy", size, best.price,
            self.pos_tracker.get_all(), balance.total
        )
        if not decision.approved:
            return

        actual_size = decision.adjusted_size or size
        order = self.order_mgr.submit_order(
            symbol, OrderSide.BUY, OrderType.LIMIT, actual_size, best.price
        )
        if order:
            target = best.price * (1 + self.cfg.scalp_target_profit_pct)
            stop = zone.low * (1 - self.cfg.range_breakout_buffer)
            with self._lock:
                self._positions[symbol] = ScalpPosition(
                    symbol, best.price, actual_size, target, stop
                )
            print(f"[Scalper] 做T买入 {symbol} @ {best.price:.2f}, "
                  f"目标 {target:.2f}, 止损 {stop:.2f}")

    def _check_exits(self):
        with self._lock:
            symbols = list(self._positions.keys())

        for symbol in symbols:
            with self._lock:
                sp = self._positions.get(symbol)
            if not sp:
                continue

            ticker = self.client.get_ticker(symbol)
            last = float(ticker.get("last", 0))
            if last <= 0:
                continue

            should_exit = False
            reason = ""

            if last >= sp.target_price:
                should_exit = True
                reason = "止盈"
            elif last <= sp.stop_price:
                should_exit = True
                reason = "止损"
            elif (time.time() - sp.entry_time) > self.cfg.scalp_max_hold_minutes * 60:
                should_exit = True
                reason = "超时"

            if should_exit:
                self.order_mgr.submit_order(
                    symbol, OrderSide.SELL, OrderType.MARKET, sp.amount
                )
                with self._lock:
                    del self._positions[symbol]
                pnl_pct = (last - sp.entry_price) / sp.entry_price * 100
                print(f"[Scalper] {reason}平仓 {symbol} @ {last:.2f} "
                      f"({pnl_pct:+.2f}%)")
