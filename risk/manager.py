"""RiskManager — the gate between signals and orders.

Filters signals through risk rules, sizes positions, and produces executable orders.
"""

import logging
from datetime import date
from dataclasses import dataclass, field
from uuid import uuid4

from risk.limits import RiskLimits, StopChecker, KillSwitch
from risk.sizer import PositionSizer
from strategies.signal import Signal, SignalDirection
from backtesting.broker_sim import Order, OrderSide

logger = logging.getLogger(__name__)


@dataclass
class PortfolioSnapshot:
    """Lightweight portfolio state for risk evaluation."""
    cash: float
    total_value: float
    position_count: int
    positions: dict[str, dict] = field(default_factory=dict)

    def get_weight(self, code: str) -> float:
        if code in self.positions and self.total_value > 0:
            return self.positions[code]["market_value"] / self.total_value
        return 0.0


class RiskManager:
    """Evaluates signals, applies risk rules, returns executable orders."""

    def __init__(
        self,
        limits: RiskLimits | None = None,
        sizer: PositionSizer | None = None,
    ):
        self.limits = limits or RiskLimits()
        self.sizer = sizer or PositionSizer("equal_weight")
        self.kill_switch = KillSwitch(self.limits)
        self.stop_checker = StopChecker(self.limits)

    def evaluate(
        self,
        signals: list[Signal],
        portfolio: PortfolioSnapshot,
        trade_date: date,
    ) -> list[Order]:
        """Process signals → orders with full risk checks."""

        # 1. Kill switch check
        triggered, reason = self.kill_switch.is_triggered(
            portfolio.total_value, portfolio.total_value
        )
        if triggered:
            logger.warning(f"Kill switch triggered: {reason}")
            return []

        # 2. Filter signals
        orders = []
        for signal in signals:
            # Skip if already at max positions
            if len(portfolio.positions) >= self.limits.max_positions:
                break

            # Position limit check
            current_weight = portfolio.get_weight(signal.code)
            if current_weight >= self.limits.max_position_pct:
                continue

            # Exposure check
            total_exposure = (portfolio.total_value - portfolio.cash) / portfolio.total_value
            if total_exposure >= self.limits.max_total_exposure:
                break

            # Skip sell signals for stocks we don't hold
            if signal.direction == SignalDirection.SELL:
                if signal.code not in portfolio.positions:
                    continue
                quantity = portfolio.positions[signal.code].get("quantity", 0)
            else:
                # Size the position
                quantity = self.sizer.compute(
                    price=signal.price,
                    total_value=portfolio.total_value,
                    available_cash=portfolio.cash,
                    current_weight=current_weight,
                    max_position_pct=self.limits.max_position_pct,
                )

            if quantity <= 0:
                continue

            orders.append(Order(
                code=signal.code,
                side=OrderSide.BUY if signal.direction == SignalDirection.BUY else OrderSide.SELL,
                quantity=quantity,
                price=signal.price,
                reason=f"[Risk: {self.sizer.method_name}] {signal.reasoning}",
            ))

        logger.info(
            f"RiskManager: {len(signals)} signals → {len(orders)} orders "
            f"({len(portfolio.positions)}/{self.limits.max_positions} positions)"
        )

        return orders

    def check_exits(
        self,
        portfolio: PortfolioSnapshot,
        trade_date: date,
    ) -> list[Order]:
        """Generate SELL orders for positions that hit stop-loss or take-profit."""
        orders = []
        for code, pos in portfolio.positions.items():
            avg_cost = pos.get("avg_cost", 0)
            current_price = pos.get("current_price", 0)
            highest_price = pos.get("highest_price", current_price)

            trigger = self.stop_checker.check_position(avg_cost, current_price, highest_price)
            if trigger:
                quantity = pos.get("quantity", 0)
                orders.append(Order(
                    code=code,
                    side=OrderSide.SELL,
                    quantity=quantity,
                    price=current_price,
                    reason=f"Risk exit: {trigger}",
                ))
                logger.info(f"Exit signal: {code} {trigger}")

        return orders

    @classmethod
    def from_config(cls, config: dict) -> "RiskManager":
        risk = config.get("risk", config)
        sizing = risk.get("sizing", {})
        limits = RiskLimits.from_config(risk)
        sizer_method = sizing.get("method", "equal_weight")
        sizer_params = {k: v for k, v in sizing.items() if k != "method"}
        sizer = PositionSizer(sizer_method, **sizer_params)
        return cls(limits=limits, sizer=sizer)
