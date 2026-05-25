from dataclasses import dataclass
from typing import Optional, List
from abc import ABC, abstractmethod
from enum import Enum


class OrderSide(Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP_LIMIT = "stop_limit"


class PositionSide(Enum):
    LONG = "long"
    SHORT = "short"


@dataclass
class Order:
    id: str
    symbol: str
    side: OrderSide
    order_type: OrderType
    amount: float
    price: Optional[float] = None
    stop_price: Optional[float] = None
    status: str = "pending"
    filled: float = 0.0
    avg_price: float = 0.0
    timestamp: str = ""


@dataclass
class Position:
    symbol: str
    side: PositionSide
    amount: float
    entry_price: float
    unrealized_pnl: float = 0.0
    leverage: int = 1
    margin_mode: str = "cross"


@dataclass
class Balance:
    total: float
    free: float
    used: float
    currency: str = "USDT"


class ExchangeClient(ABC):
    @abstractmethod
    def get_balance(self) -> Balance: ...
    @abstractmethod
    def get_positions(self) -> List[Position]: ...
    @abstractmethod
    def get_ticker(self, symbol: str) -> dict: ...
    @abstractmethod
    def get_klines(self, symbol: str, timeframe: str, limit: int) -> list: ...
    @abstractmethod
    def place_order(self, symbol, side, order_type, amount, price=None, stop_price=None) -> Order: ...
    @abstractmethod
    def cancel_order(self, order_id: str, symbol: str) -> bool: ...
    @abstractmethod
    def get_open_orders(self, symbol=None) -> List[Order]: ...
