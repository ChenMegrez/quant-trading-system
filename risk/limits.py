"""Risk limit rules — stop loss, take profit, max drawdown, kill switch."""

from dataclasses import dataclass, field
from datetime import date


@dataclass
class RiskLimits:
    """All risk limits in one configurable object."""

    max_position_pct: float = 0.20
    max_total_exposure: float = 0.80
    max_positions: int = 10
    max_positions_per_sector: int = 3

    stop_loss_pct: float = -0.08
    trailing_stop_pct: float = -0.05
    take_profit_pct: float = 0.20

    max_daily_drawdown: float = -0.05
    max_total_drawdown: float = -0.20

    min_volume_hands: float = 100  # minimum 100 lots traded per day
    max_single_order_pct: float = 0.10  # max 10% of daily volume

    @classmethod
    def from_config(cls, config: dict) -> "RiskLimits":
        risk = config.get("risk", config)
        sizing = risk.get("sizing", {})
        return cls(
            max_position_pct=float(risk.get("max_position_pct", 0.20)),
            max_total_exposure=float(risk.get("max_total_exposure", 0.80)),
            max_positions=int(risk.get("max_positions", 10)),
            stop_loss_pct=float(risk.get("stop_loss_pct", -0.08)),
            take_profit_pct=float(risk.get("take_profit_pct", 0.20)),
            max_daily_drawdown=float(risk.get("max_drawdown_daily", -0.05)),
        )


class StopChecker:
    """Check individual positions for stop-loss / take-profit triggers."""

    def __init__(self, limits: RiskLimits):
        self.limits = limits

    def check_position(
        self, avg_cost: float, current_price: float, highest_price: float
    ) -> str | None:
        """Returns 'stop_loss', 'trailing_stop', 'take_profit', or None."""
        if avg_cost <= 0 or current_price <= 0:
            return None

        pnl_pct = (current_price - avg_cost) / avg_cost

        # Hard stop loss
        if pnl_pct <= self.limits.stop_loss_pct:
            return "stop_loss"

        # Trailing stop from highest price
        if highest_price > avg_cost:
            trail_pnl = (current_price - highest_price) / highest_price
            if trail_pnl <= self.limits.trailing_stop_pct:
                return "trailing_stop"

        # Take profit
        if pnl_pct >= self.limits.take_profit_pct:
            return "take_profit"

        return None


class KillSwitch:
    """System-level circuit breakers."""

    def __init__(self, limits: RiskLimits):
        self.limits = limits
        self._daily_pnl_history: dict[date, float] = {}
        self._peak_value: float = 0.0
        self._triggered: bool = False
        self._trigger_reason: str = ""

    def update(self, trade_date: date, current_value: float, daily_pnl: float):
        self._daily_pnl_history[trade_date] = daily_pnl
        self._peak_value = max(self._peak_value, current_value)

    def is_triggered(self, current_value: float, daily_value_start: float) -> tuple[bool, str]:
        """Check if any kill switch condition is met."""
        if self._triggered:
            return True, self._trigger_reason

        # Daily drawdown
        if daily_value_start > 0:
            daily_dd = (current_value - daily_value_start) / daily_value_start
            if daily_dd <= self.limits.max_daily_drawdown:
                self._triggered = True
                self._trigger_reason = f"Daily drawdown {daily_dd:.2%} exceeded limit {self.limits.max_daily_drawdown:.2%}"
                return True, self._trigger_reason

        # Total drawdown from peak
        if self._peak_value > 0:
            total_dd = (current_value - self._peak_value) / self._peak_value
            if total_dd <= self.limits.max_total_drawdown:
                self._triggered = True
                self._trigger_reason = f"Total drawdown {total_dd:.2%} exceeded limit {self.limits.max_total_drawdown:.2%}"
                return True, self._trigger_reason

        return False, ""

    def reset(self):
        self._triggered = False
        self._trigger_reason = ""
