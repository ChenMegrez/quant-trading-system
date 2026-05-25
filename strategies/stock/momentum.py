"""Momentum strategy — ranks stocks by N-day return, selects top performers."""

from datetime import date
import numpy as np
from strategies.base import BaseStrategy
from strategies.signal import Signal, SignalDirection, AssetType


class MomentumStrategy(BaseStrategy):
    name = "momentum"
    asset_type = AssetType.STOCK
    description = "N-day return ranking with volume confirmation"
    min_data_days = 120

    def __init__(self, params: dict | None = None):
        super().__init__(params)
        self.lookback = int(self.params.get("lookback", 20))
        self.skip_recent = int(self.params.get("skip_recent", 5))
        self.top_n = int(self.params.get("top_n", 20))
        self.min_volume = float(self.params.get("min_volume", 1e6))

    def scan(self, trade_date: date) -> list[Signal]:
        stocks = self.get_stock_universe()
        if stocks.empty:
            return []

        scores = []
        for _, row in stocks.iterrows():
            code = row["code"]
            name = row.get("name", code)

            df = self.get_history(code, trade_date)
            if len(df) < self.lookback + self.skip_recent:
                continue

            # Average daily volume must exceed minimum
            recent_vol = df["volume"].tail(10).mean()
            if recent_vol < self.min_volume:
                continue

            # Skip delisted/suspended
            if df["close"].tail(5).std() == 0:
                continue

            # Momentum score: return over lookback period, excluding skip_recent days
            past_price = df["close"].iloc[-(self.lookback + self.skip_recent)]
            recent_price = df["close"].iloc[-self.skip_recent]
            momentum = (recent_price - past_price) / past_price

            # Smoothness bonus: higher Sharpe-like ratio = more consistent trend
            returns = df["close"].pct_change().tail(self.lookback)
            if returns.std() > 0:
                sharpe_like = returns.mean() / returns.std()
                momentum *= (1 + max(0, sharpe_like))

            scores.append({
                "code": code,
                "name": name,
                "momentum": momentum,
                "price": df["close"].iloc[-1],
            })

        if not scores:
            return []

        # Sort by momentum, select top
        scores.sort(key=lambda x: x["momentum"], reverse=True)
        top = scores[:self.top_n]

        max_momentum = top[0]["momentum"]
        min_momentum = top[-1]["momentum"]
        score_range = max_momentum - min_momentum or 0.01

        signals = []
        for s in top:
            conf = 0.4 + 0.3 * (s["momentum"] - min_momentum) / score_range
            signals.append(self.make_signal(
                SignalDirection.BUY,
                s["code"], s["name"],
                conf, s["price"],
                f"动量排名前{self.top_n} | {self.lookback}日收益={s['momentum']:.2%}",
                momentum=round(s["momentum"], 4),
            ))

        return signals
