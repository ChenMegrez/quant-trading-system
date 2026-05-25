"""Position sizing methods — determines how many shares to buy."""

import numpy as np


def round_to_lot(shares: int, lot_size: int = 100) -> int:
    """Round down to whole lots (A-share minimum = 100 shares)."""
    return max((shares // lot_size) * lot_size, 0)


def equal_weight(
    price: float,
    total_value: float,
    max_position_pct: float,
    current_weight: float = 0.0,
    **kwargs,
) -> int:
    remaining_pct = max_position_pct - current_weight
    if remaining_pct <= 0:
        return 0
    target = total_value * remaining_pct
    return round_to_lot(int(target / price))


def fixed_fraction(
    price: float,
    available_cash: float,
    fraction: float = 0.20,
    **kwargs,
) -> int:
    return round_to_lot(int(available_cash * fraction / price))


def kelly_criterion(
    price: float,
    available_cash: float,
    win_prob: float = 0.50,
    avg_win_pct: float = 0.03,
    avg_loss_pct: float = 0.02,
    max_fraction: float = 0.25,
    **kwargs,
) -> int:
    if avg_loss_pct <= 0 or win_prob <= 0:
        return 0
    q = 1.0 - win_prob
    win_loss_ratio = avg_win_pct / avg_loss_pct
    kelly_f = win_prob - q / win_loss_ratio
    kelly_f = kelly_f * 0.5  # Half-Kelly
    kelly_f = max(0.0, min(kelly_f, max_fraction))
    return round_to_lot(int(available_cash * kelly_f / price))


def volatility_sized(
    price: float,
    total_value: float,
    volatility: float = 0.02,
    target_risk: float = 0.02,
    max_position_pct: float = 0.20,
    **kwargs,
) -> int:
    if volatility <= 0:
        return equal_weight(price=price, total_value=total_value,
                            max_position_pct=max_position_pct)
    risk_per_share = price * volatility
    if risk_per_share <= 0:
        return 0
    target_risk_amount = total_value * target_risk
    shares = int(target_risk_amount / risk_per_share)
    shares = round_to_lot(shares)
    max_shares = int(total_value * max_position_pct / price)
    return min(shares, max_shares)


class PositionSizer:
    METHODS = {
        "equal_weight": equal_weight,
        "fixed_fraction": fixed_fraction,
        "kelly": kelly_criterion,
        "volatility": volatility_sized,
    }

    def __init__(self, method: str = "equal_weight", **params):
        if method not in self.METHODS:
            raise ValueError(f"Unknown sizing: {method}. Options: {list(self.METHODS)}")
        self.method_name = method
        self.params = params

    def compute(
        self,
        price: float,
        total_value: float,
        available_cash: float,
        current_weight: float = 0.0,
        max_position_pct: float = 0.20,
        **kwargs,
    ) -> int:
        fn = self.METHODS[self.method_name]
        all_kwargs = {
            "price": price,
            "total_value": total_value,
            "available_cash": available_cash,
            "current_weight": current_weight,
            "max_position_pct": max_position_pct,
            **self.params,
            **kwargs,
        }
        return fn(**all_kwargs)
