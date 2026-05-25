"""Simulated broker with realistic A-share and CB transaction costs."""

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from uuid import uuid4


class OrderSide(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


@dataclass
class Order:
    code: str
    side: OrderSide
    quantity: int
    price: float
    reason: str = ""
    id: str = field(default_factory=lambda: uuid4().hex[:8])


@dataclass
class Fill:
    order_id: str
    code: str
    side: OrderSide
    quantity: int
    price: float
    commission: float
    stamp_tax: float
    trade_date: date
    amount: float = 0.0

    def __post_init__(self):
        self.amount = self.price * self.quantity


class SimulatedBroker:
    """Simulates order execution with A-share / CB transaction costs.

    A-share costs:
      - Commission: 0.025% (万2.5), min 5 yuan
      - Stamp tax: 0.1% (千1), SELL only
      - Slippage: ~1 bps per side

    Convertible bond costs:
      - Commission: ~0.002% (万0.2), no minimum
      - No stamp tax
    """

    # A-share
    COMMISSION_RATE = 0.00025
    STAMP_TAX_RATE = 0.001
    MIN_COMMISSION = 5.0
    SLIPPAGE = 0.0001  # 1 bp

    # CB
    CB_COMMISSION_RATE = 0.00002

    def __init__(self, asset_type: str = "STOCK"):
        self.asset_type = asset_type

    def execute(
        self,
        orders: list[Order],
        trade_date: date,
        open_prices: dict[str, float] | None = None,
    ) -> list[Fill]:
        """Execute orders at market prices, returning fills with costs."""
        fills = []
        for order in orders:
            price = self._execution_price(order, open_prices or {})
            commission = self._calc_commission(order, price)
            stamp_tax = self._calc_stamp_tax(order, price)
            fills.append(Fill(
                order_id=order.id,
                code=order.code,
                side=order.side,
                quantity=order.quantity,
                price=price,
                commission=commission,
                stamp_tax=stamp_tax,
                trade_date=trade_date,
            ))
        return fills

    def _execution_price(self, order: Order, open_prices: dict[str, float]) -> float:
        base = open_prices.get(order.code, order.price)
        if order.side == OrderSide.BUY:
            return base * (1 + self.SLIPPAGE)
        return base * (1 - self.SLIPPAGE)

    def _calc_commission(self, order: Order, price: float) -> float:
        if self.asset_type == "CONVERTIBLE_BOND":
            return price * order.quantity * self.CB_COMMISSION_RATE
        fee = price * order.quantity * self.COMMISSION_RATE
        return max(fee, self.MIN_COMMISSION)

    def _calc_stamp_tax(self, order: Order, price: float) -> float:
        if self.asset_type == "CONVERTIBLE_BOND":
            return 0.0
        if order.side == OrderSide.SELL:
            return price * order.quantity * self.STAMP_TAX_RATE
        return 0.0
