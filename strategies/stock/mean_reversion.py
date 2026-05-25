"""Bollinger Bands mean reversion strategy (布林带均值回归)."""

from datetime import date
from strategies.base import BaseStrategy
from strategies.signal import Signal, SignalDirection, AssetType


class BollingerBreakoutStrategy(BaseStrategy):
    name = "bollinger_reversion"
    asset_type = AssetType.STOCK
    description = "Buy when price touches lower band and reverts; sell at upper band"
    min_data_days = 60

    def __init__(self, params: dict | None = None):
        super().__init__(params)
        self.period = int(self.params.get("period", 20))
        self.std_mult = float(self.params.get("std_mult", 2.0))
        self.oversold_threshold = float(self.params.get("oversold_threshold", 0.05))
        self.overbought_threshold = float(self.params.get("overbought_threshold", 0.95))

    def scan(self, trade_date: date) -> list[Signal]:
        signals = []
        stocks = self.get_stock_universe()
        if stocks.empty:
            return signals

        for _, row in stocks.iterrows():
            code = row["code"]
            name = row.get("name", code)

            df = self.get_history(code, trade_date)
            if len(df) < self.period + 5:
                continue

            # Bollinger Bands
            df["bb_mid"] = df["close"].rolling(self.period).mean()
            df["bb_std"] = df["close"].rolling(self.period).std()
            df["bb_upper"] = df["bb_mid"] + self.std_mult * df["bb_std"]
            df["bb_lower"] = df["bb_mid"] - self.std_mult * df["bb_std"]

            # Band position: 0 = lower band, 1 = upper band
            band_range = df["bb_upper"].iloc[-1] - df["bb_lower"].iloc[-1]
            if band_range <= 0:
                continue
            band_pos = (df["close"].iloc[-1] - df["bb_lower"].iloc[-1]) / band_range

            # Band width (normalized)
            band_width = band_range / df["bb_mid"].iloc[-1]

            # Oversold / buy signal: price near lower band, starting to reverse
            if band_pos <= self.oversold_threshold:
                if self._reversal_up(df):
                    conf = self._calc_confidence(band_pos, band_width, "buy")
                    # Only signal if bands are wide enough (meaningful reversion)
                    if band_width > 0.02:
                        signals.append(self.make_signal(
                            SignalDirection.BUY, code, name, conf,
                            df["close"].iloc[-1],
                            f"布林下轨反弹 | 位置={band_pos:.2f} | 带宽={band_width:.2%}",
                        ))

            # Overbought / sell signal: price near upper band
            elif band_pos >= self.overbought_threshold:
                if self._reversal_down(df):
                    conf = self._calc_confidence(band_pos, band_width, "sell")
                    signals.append(self.make_signal(
                        SignalDirection.SELL, code, name, conf,
                        df["close"].iloc[-1],
                        f"布林上轨遇阻 | 位置={band_pos:.2f} | 带宽={band_width:.2%}",
                    ))

        return signals

    def _reversal_up(self, df) -> bool:
        """Price closed higher than it opened (reversal candle)."""
        return df["close"].iloc[-1] > df["open"].iloc[-1]

    def _reversal_down(self, df) -> bool:
        """Price closed lower than it opened."""
        return df["close"].iloc[-1] < df["open"].iloc[-1]

    def _calc_confidence(self, band_pos: float, band_width: float, direction: str) -> float:
        """Confidence based on extremity of position and band width."""
        if direction == "buy":
            # Lower band — further below = higher confidence
            position_conf = 1.0 - band_pos / self.oversold_threshold
        else:
            position_conf = (band_pos - self.overbought_threshold) / (1 - self.overbought_threshold)

        # Wider bands = stronger signal
        band_conf = min(band_width / 0.05, 1.0)  # 5% band width = full score

        conf = 0.35 + 0.25 * position_conf + 0.15 * band_conf
        return min(conf, 0.85)
