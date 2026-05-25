import time
import threading
from typing import Dict, List, Optional
from exchange.base import Order, OrderSide, OrderType


class OrderManager:
    def __init__(self, client):
        self.client = client
        self._orders: Dict[str, Order] = {}
        self._lock = threading.Lock()

    def submit_order(self, symbol: str, side: OrderSide, order_type: OrderType,
                     amount: float, price: Optional[float] = None) -> Optional[Order]:
        try:
            order = self.client.place_order(symbol, side, order_type, amount, price)
            with self._lock:
                self._orders[order.id] = order
            return order
        except Exception as e:
            print(f"[OrderManager] 下单失败 {symbol}: {e}")
            return None

    def cancel(self, order_id: str, symbol: str) -> bool:
        success = self.client.cancel_order(order_id, symbol)
        if success:
            with self._lock:
                if order_id in self._orders:
                    self._orders[order_id].status = "cancelled"
        return success

    def cancel_all(self, symbol: Optional[str] = None):
        with self._lock:
            targets = [
                o for o in self._orders.values()
                if o.status == "open" and (symbol is None or o.symbol == symbol)
            ]
        for order in targets:
            self.cancel(order.id, order.symbol)

    def sync_orders(self, symbol: Optional[str] = None):
        open_orders = self.client.get_open_orders(symbol)
        with self._lock:
            active_ids = {o.id for o in open_orders}
            for oid, order in list(self._orders.items()):
                if order.status == "open" and oid not in active_ids:
                    order.status = "filled"

    def get_active_orders(self) -> List[Order]:
        with self._lock:
            return [o for o in self._orders.values() if o.status == "open"]
