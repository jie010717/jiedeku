import time
import ccxt
from typing import List, Optional, Dict
from .base import (
    Order, Position, Balance,
    OrderSide, OrderType, PositionSide,
)


class CcxtClient:
    def __init__(self, exchange_id: str, api_key: str, api_secret: str,
                 passphrase: str = "", use_testnet: bool = True,
                 default_leverage: int = 3, margin_mode: str = "cross",
                 proxy: str = "http://127.0.0.1:7897"):
        options = {
            "apiKey": api_key,
            "secret": api_secret,
            "enableRateLimit": True,
            "options": {"defaultType": "swap"},
        }
        if passphrase:
            options["password"] = passphrase
        # 国内网络需要代理访问OKX
        if proxy:
            options["https_proxy"] = proxy

        exchange_class = getattr(ccxt, exchange_id)
        self.exchange: ccxt.Exchange = exchange_class(options)

        if use_testnet:
            self.exchange.set_sandbox_mode(True)

        self.default_leverage = default_leverage
        self.margin_mode = margin_mode
        self._leverage_set: set = set()

    def _ensure_leverage(self, symbol: str):
        if symbol not in self._leverage_set:
            try:
                self.exchange.set_leverage(self.default_leverage, symbol)
                self._leverage_set.add(symbol)
            except Exception:
                pass

    def get_balance(self) -> Balance:
        bal = self.exchange.fetch_balance()
        usdt = bal.get("USDT", bal.get("total", {}))
        return Balance(
            total=float(usdt.get("total", 0) if isinstance(usdt, dict) else 0),
            free=float(usdt.get("free", 0) if isinstance(usdt, dict) else 0),
            used=float(usdt.get("used", 0) if isinstance(usdt, dict) else 0),
        )

    def get_ticker(self, symbol: str) -> Dict:
        return self.exchange.fetch_ticker(symbol)

    def get_klines(self, symbol: str, timeframe: str = "1h",
                   limit: int = 100) -> List[List]:
        return self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)

    def get_positions(self) -> List[Position]:
        positions = self.exchange.fetch_positions()
        result = []
        for p in positions:
            amt = float(p.get("contracts", 0) or 0)
            if amt == 0:
                continue
            side = PositionSide.LONG if p.get("side") == "long" else PositionSide.SHORT
            result.append(Position(
                symbol=p["symbol"],
                side=side,
                amount=amt,
                entry_price=float(p.get("entryPrice", 0) or 0),
                unrealized_pnl=float(p.get("unrealizedPnl", 0) or 0),
                leverage=int(p.get("leverage", 1) or 1),
                margin_mode=p.get("marginMode", "cross"),
            ))
        return result

    def place_order(self, symbol: str, side: OrderSide, order_type: OrderType,
                    amount: float, price: Optional[float] = None,
                    stop_price: Optional[float] = None) -> Order:
        self._ensure_leverage(symbol)
        params = {}
        if stop_price:
            params["stopPrice"] = stop_price

        ot = "market" if order_type == OrderType.MARKET else "limit"
        result = self.exchange.create_order(
            symbol=symbol,
            type=ot,
            side=side.value,
            amount=amount,
            price=price,
            params=params,
        )
        return Order(
            id=result["id"],
            symbol=symbol,
            side=side,
            order_type=order_type,
            amount=amount,
            price=price,
            status=result.get("status", "open"),
            filled=float(result.get("filled", 0) or 0),
            avg_price=float(result.get("average", 0) or 0),
            timestamp=result.get("datetime", ""),
        )

    def cancel_order(self, order_id: str, symbol: str) -> bool:
        try:
            self.exchange.cancel_order(order_id, symbol)
            return True
        except Exception:
            return False

    def get_open_orders(self, symbol: Optional[str] = None) -> List[Order]:
        orders = self.exchange.fetch_open_orders(symbol)
        return [
            Order(
                id=o["id"],
                symbol=o["symbol"],
                side=OrderSide(o["side"]),
                order_type=OrderType.LIMIT,
                amount=float(o.get("amount", 0)),
                price=float(o.get("price", 0) or 0),
                status=o.get("status", "open"),
                filled=float(o.get("filled", 0) or 0),
                avg_price=float(o.get("average", 0) or 0),
                timestamp=o.get("datetime", ""),
            )
            for o in orders
        ]
