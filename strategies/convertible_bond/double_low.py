"""Double Low Strategy (双低策略) — the classic convertible bond strategy.

Selects CBs with low price AND low premium rate.
双低值 = price + premium_rate (both normalized).
"""

from datetime import date
from strategies.base import BaseStrategy
from strategies.signal import Signal, SignalDirection, AssetType


class DoubleLowStrategy(BaseStrategy):
    name = "double_low"
    asset_type = AssetType.CONVERTIBLE_BOND
    description = "Buy CBs with low price + low premium rate — classic CB strategy"
    min_data_days = 10

    def __init__(self, params: dict | None = None):
        super().__init__(params)
        self.max_price = float(self.params.get("max_price", 130))
        self.max_premium = float(self.params.get("max_premium", 30))
        self.top_n = int(self.params.get("top_n", 10))

    def scan(self, trade_date: date) -> list[Signal]:
        cb_list = self.get_cb_universe()
        if cb_list.empty:
            return []

        # Get latest quotes from DB for CB screening
        latest = self._cb_repo.get_all_cb_latest()
        if latest.empty:
            return []

        # Merge with CB info for names
        merged = latest.merge(
            cb_list[["cb_code", "stock_code", "cb_name"]],
            on="cb_code", how="left"
        )
        merged["cb_name"] = merged["cb_name"].fillna(merged["cb_code"])

        # Filter: price and premium rate
        if "close" in merged.columns:
            merged = merged[merged["close"] <= self.max_price]
        if "premium_rate" in merged.columns:
            merged = merged[merged["premium_rate"] <= self.max_premium]

        if merged.empty:
            return []

        # Double-low score: price + premium_rate
        merged["double_low_score"] = 0.0
        if "close" in merged.columns:
            merged["double_low_score"] += merged["close"]
        if "premium_rate" in merged.columns:
            merged["double_low_score"] += merged["premium_rate"].fillna(50)

        top = merged.nsmallest(self.top_n, "double_low_score")

        if top.empty:
            return []

        score_min = top["double_low_score"].min()
        score_max = top["double_low_score"].max()
        score_range = score_max - score_min or 1.0

        signals = []
        for _, row in top.iterrows():
            conf = 1.0 - (row["double_low_score"] - score_min) / score_range
            price = row.get("close", 100)
            premium = row.get("premium_rate", 0)

            signals.append(self.make_signal(
                SignalDirection.BUY,
                row["cb_code"],
                row.get("cb_name", row["cb_code"]),
                round(conf, 2),
                float(price),
                f"双低值={row['double_low_score']:.1f} (价格={price:.1f}, 溢价率={premium:.1f}%)",
                premium_rate=float(premium),
                double_low_score=float(row["double_low_score"]),
            ))

        return signals
