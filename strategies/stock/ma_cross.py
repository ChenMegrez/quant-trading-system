"""Dual moving average crossover strategy (双均线交叉)."""

from datetime import date
import pandas as pd
from strategies.base import BaseStrategy
from strategies.signal import Signal, SignalDirection, AssetType


class MACrossStrategy(BaseStrategy):
    name = "ma_cross"
    asset_type = AssetType.STOCK
    description = "Golden/death cross of fast and slow moving averages"
    min_data_days = 120

    def __init__(self, params: dict | None = None):
        super().__init__(params)
        self.fast = int(self.params.get("fast", 20))
        self.slow = int(self.params.get("slow", 60))
        self.min_volume_ratio = float(self.params.get("min_volume_ratio", 1.0))

    def scan(self, trade_date: date) -> list[Signal]:
        signals = []
        stocks = self.get_stock_universe()
        if stocks.empty:
            return signals

        for _, row in stocks.iterrows():
            code = row["code"]
            name = row.get("name", code)

            df = self.get_history(code, trade_date)
            if len(df) < self.slow + 3:
                continue

            df["ma_fast"] = df["close"].rolling(self.fast).mean()
            df["ma_slow"] = df["close"].rolling(self.slow).mean()
            df["vol_ma"] = df["volume"].rolling(20).mean()

            # Golden cross
            if self._golden_cross(df):
                vol_ratio = df["volume"].iloc[-1] / (df["vol_ma"].iloc[-1] or 1)
                if vol_ratio >= self.min_volume_ratio:
                    conf = self._cross_strength(df, "golden")
                    signals.append(self.make_signal(
                        SignalDirection.BUY, code, name, conf,
                        df["close"].iloc[-1],
                        f"金叉 MA{self.fast}>{self.slow} | 量比={vol_ratio:.2f}",
                        volume_ratio=round(vol_ratio, 2),
                    ))

            # Death cross
            elif self._death_cross(df):
                conf = self._cross_strength(df, "death")
                signals.append(self.make_signal(
                    SignalDirection.SELL, code, name, conf,
                    df["close"].iloc[-1],
                    f"死叉 MA{self.fast}<{self.slow}",
                ))

        return signals

    def _golden_cross(self, df: pd.DataFrame) -> bool:
        return (df["ma_fast"].iloc[-2] <= df["ma_slow"].iloc[-2] and
                df["ma_fast"].iloc[-1] > df["ma_slow"].iloc[-1])

    def _death_cross(self, df: pd.DataFrame) -> bool:
        return (df["ma_fast"].iloc[-2] >= df["ma_slow"].iloc[-2] and
                df["ma_fast"].iloc[-1] < df["ma_slow"].iloc[-1])

    def _cross_strength(self, df: pd.DataFrame, cross_type: str) -> float:
        """Confidence based on MA separation, volume, and trend slope."""
        separation = abs(df["ma_fast"].iloc[-1] - df["ma_slow"].iloc[-1])
        separation_pct = separation / (df["ma_slow"].iloc[-1] or 1)
        conf = 0.45 + separation_pct * 30

        # Trend confirmation: close above/below both MAs
        if cross_type == "golden":
            if df["close"].iloc[-1] > df["ma_fast"].iloc[-1]:
                conf += 0.10
        else:
            if df["close"].iloc[-1] < df["ma_fast"].iloc[-1]:
                conf += 0.10

        # Volume confirmation
        last_vol = df["volume"].iloc[-1]
        avg_vol = df["volume"].rolling(20).mean().iloc[-1]
        if avg_vol and last_vol > avg_vol * 1.2:
            conf += 0.10

        return min(conf, 0.95)
