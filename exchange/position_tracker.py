import threading
from typing import Dict, List
from exchange.base import Position


class PositionTracker:
    def __init__(self, client):
        self.client = client
        self._positions: Dict[str, Position] = {}
        self._lock = threading.Lock()

    def sync(self):
        positions = self.client.get_positions()
        with self._lock:
            self._positions = {p.symbol: p for p in positions}

    def get_all(self) -> List[Position]:
        with self._lock:
            return list(self._positions.values())

    def get(self, symbol: str) -> Position | None:
        with self._lock:
            return self._positions.get(symbol)

    def has_position(self, symbol: str) -> bool:
        with self._lock:
            return symbol in self._positions

    def total_exposure(self) -> float:
        with self._lock:
            return sum(p.amount * p.entry_price for p in self._positions.values())

    def position_count(self) -> int:
        with self._lock:
            return len(self._positions)
