"""Discount Conversion Arbitrage (折价转股套利).

Signals when a CB trades below its conversion value (negative premium rate),
creating an arbitrage opportunity: buy CB, convert to stock, sell stock.
"""

from datetime import date
from strategies.base import BaseStrategy
from strategies.signal import Signal, SignalDirection, AssetType


class DiscountConversionStrategy(BaseStrategy):
    name = "discount_conversion"
    asset_type = AssetType.CONVERTIBLE_BOND
    description = "Signal when CB trades at a discount to conversion value"
    min_data_days = 10

    def __init__(self, params: dict | None = None):
        super().__init__(params)
        self.max_premium = float(self.params.get("max_premium", -3.0))
        self.require_in_conversion_period = bool(
            self.params.get("require_in_conversion_period", True)
        )

    def scan(self, trade_date: date) -> list[Signal]:
        cb_list = self.get_cb_universe()
        if cb_list.empty:
            return []

        latest = self._cb_repo.get_all_cb_latest()
        if latest.empty:
            return []

        merged = latest.merge(
            cb_list[["cb_code", "stock_code", "cb_name", "list_date"]],
            on="cb_code", how="left"
        )
        merged["cb_name"] = merged["cb_name"].fillna(merged["cb_code"])

        # Only CBs with negative premium (折价)
        if "premium_rate" not in merged.columns:
            return []

        # Premium rate must be negative (discount) and below threshold
        discounts = merged[merged["premium_rate"] <= self.max_premium].copy()

        if discounts.empty:
            return []

        # Check conversion period if required
        if self.require_in_conversion_period and "list_date" in discounts.columns:
            from datetime import timedelta
            # CBs typically enter conversion period 6 months after listing
            min_convert_date = trade_date - timedelta(days=180)
            discounts = discounts[discounts["list_date"].notna()]
            if "list_date" in discounts.columns:
                discounts = discounts[
                    pd.to_datetime(discounts["list_date"]).dt.date <= min_convert_date
                ]

        if discounts.empty:
            return []

        # Sort by magnitude of discount (most negative premium first)
        discounts = discounts.sort_values("premium_rate")

        signals = []
        for _, row in discounts.head(10).iterrows():
            premium = float(row["premium_rate"])
            discount = abs(premium)
            price = float(row.get("close", 100))

            # Deeper discount = higher confidence
            conf = min(0.50 + discount / 20, 0.90)

            signals.append(self.make_signal(
                SignalDirection.BUY,
                row["cb_code"],
                row.get("cb_name", row["cb_code"]),
                round(conf, 2),
                price,
                f"折价{discount:.1f}% | 转股价值={row.get('conversion_value', 'N/A')} | 溢价率={premium:.1f}%",
                premium_rate=premium,
                conversion_value=float(row.get("conversion_value", 0)),
            ))

        return signals


import pandas as pd
