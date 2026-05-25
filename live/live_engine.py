import time
import json
import threading
import pandas as pd
from typing import Optional
from pathlib import Path

from strategy_system.config import GlobalConfig
from exchange.ccxt_client import CcxtClient
from exchange.order_manager import OrderManager
from exchange.position_tracker import PositionTracker
from risk.risk_engine import RiskEngine
from detection.range_detector import RangeDetector
from detection.regime_classifier import RegimeClassifier, MarketRegime
from .signal_router import SignalRouter
from .scalper import Scalper


class LiveEngine:
    def __init__(self, cfg: GlobalConfig):
        self.cfg = cfg
        self.client = CcxtClient(
            exchange_id=cfg.exchange_id,
            api_key=cfg.api_key,
            api_secret=cfg.api_secret,
            passphrase=cfg.passphrase,
            use_testnet=cfg.use_testnet,
            default_leverage=cfg.default_leverage,
            margin_mode=cfg.margin_mode,
        )
        self.order_mgr = OrderManager(self.client)
        self.pos_tracker = PositionTracker(self.client)
        self.risk_engine = RiskEngine(cfg)
        self.signal_router = SignalRouter(cfg, self.client, self.order_mgr,
                                         self.risk_engine, self.pos_tracker)
        self.range_detector = RangeDetector(cfg)
        self.regime_classifier = RegimeClassifier(cfg)

        self.scalper: Optional[Scalper] = None
        if cfg.scalp_enabled:
            self.scalper = Scalper(cfg, self.client, self.order_mgr,
                                  self.risk_engine, self.pos_tracker)

        self._running = False
        self._state_path = Path(cfg.live_state_file)
        self._state_path.parent.mkdir(parents=True, exist_ok=True)

    def start(self):
        print("[LiveEngine] 启动实盘交易引擎...")
        self._running = True
        self._load_state()

        if self.scalper:
            scalp_thread = threading.Thread(target=self.scalper.run, daemon=True)
            scalp_thread.start()

        self._main_loop()

    def stop(self):
        print("[LiveEngine] 停止交易引擎...")
        self._running = False
        if self.scalper:
            self.scalper.stop()
        self._save_state()

    def _main_loop(self):
        while self._running:
            try:
                self._tick()
                self._save_state()
            except Exception as e:
                print(f"[LiveEngine] 主循环异常: {e}")
            time.sleep(self.cfg.live_scan_interval_sec)

    def _tick(self):
        self.pos_tracker.sync()
        balance = self.client.get_balance()
        self.risk_engine.update_equity(balance.total)
        self.order_mgr.sync_orders()

        symbols = self._get_watch_symbols()
        for symbol in symbols:
            klines = self.client.get_klines(symbol, "1h", 200)
            df = self._klines_to_df(klines)
            if df.empty:
                continue

            regime = self.regime_classifier.classify(df)
            if regime == MarketRegime.RANGING:
                zone = self.range_detector.detect(df, "1h")
                if zone and zone.status == "confirmed":
                    self.signal_router.process_range_signal(
                        symbol, zone, df, balance.total)

    def _get_watch_symbols(self):
        return [self.cfg.range_symbol.replace("-", "/")]

    def _klines_to_df(self, klines) -> pd.DataFrame:
        if not klines:
            return pd.DataFrame()
        df = pd.DataFrame(klines,
                          columns=["timestamp", "open", "high", "low", "close", "volume"])
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
        return df

    def _save_state(self):
        state = {
            "positions": [
                {"symbol": p.symbol, "side": p.side.value,
                 "amount": p.amount, "entry_price": p.entry_price}
                for p in self.pos_tracker.get_all()
            ],
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        self._state_path.write_text(json.dumps(state, indent=2))

    def _load_state(self):
        if self._state_path.exists():
            try:
                state = json.loads(self._state_path.read_text())
                print(f"[LiveEngine] 加载状态: {len(state.get('positions', []))} 持仓")
            except Exception:
                pass
