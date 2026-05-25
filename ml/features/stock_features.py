"""Stock feature engineering — compute 35+ alpha factors from OHLCV data."""

import numpy as np
import pandas as pd


class StockFeatureEngineer:
    """Build features from raw OHLCV for ML models."""

    def __init__(self, lookback: int = 120):
        self.lookback = lookback

    def build_all_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute all features from a single stock's OHLCV history.

        Args:
            df: DataFrame with columns [trade_date, open, high, low, close, volume].

        Returns:
            DataFrame with the last row containing all feature values.
        """
        if len(df) < 20:
            return pd.DataFrame()

        o, h, l, c, v = df["open"], df["high"], df["low"], df["close"], df["volume"]

        features = {}

        # ── Returns ──────────────────────────────────────
        for period in [1, 3, 5, 10, 20, 60]:
            if len(c) > period:
                features[f"ret_{period}d"] = c.iloc[-1] / c.iloc[-(period + 1)] - 1

        # ── RSI ──────────────────────────────────────────
        for period in [6, 14, 28]:
            features.update(self._rsi(c, period))

        # ── ATR ──────────────────────────────────────────
        for period in [14, 28]:
            features.update(self._atr(h, l, c, period))

        # ── MACD ──────────────────────────────────────────
        features.update(self._macd(c))

        # ── KDJ ───────────────────────────────────────────
        features.update(self._kdj(h, l, c, period=9))

        # ── Bollinger Bands ──────────────────────────────
        for period in [20, 60]:
            features.update(self._bollinger(c, period))

        # ── Moving Average relationships ─────────────────
        for period in [5, 10, 20, 60]:
            if len(c) >= period:
                ma = c.rolling(period).mean()
                features[f"ma_{period}_deviation"] = (c.iloc[-1] - ma.iloc[-1]) / ma.iloc[-1]
                if period > 5 and len(c) >= period:
                    features[f"ma_{5}_{period}_cross"] = (
                        c.rolling(5).mean().iloc[-1] - ma.iloc[-1]
                    ) / ma.iloc[-1]

        # ── Volume ───────────────────────────────────────
        features.update(self._volume_factors(v, c))

        # ── Volatility ───────────────────────────────────
        for period in [5, 10, 20, 60]:
            if len(c) >= period:
                ret = c.pct_change()
                features[f"volatility_{period}d"] = ret.tail(period).std()

        # ── Skew / Kurtosis ──────────────────────────────
        ret = c.pct_change().dropna()
        if len(ret) >= 20:
            features["skew_20d"] = ret.tail(20).skew()
            features["kurt_20d"] = ret.tail(20).kurtosis()

        # ── OHLC ratios ──────────────────────────────────
        features["close_open_ratio"] = c.iloc[-1] / o.iloc[-1] - 1
        features["high_low_ratio"] = h.iloc[-1] / l.iloc[-1] - 1 if l.iloc[-1] > 0 else 0
        features["body_ratio"] = abs(c.iloc[-1] - o.iloc[-1]) / (h.iloc[-1] - l.iloc[-1] + 1e-9)

        # ── OBV divergence ───────────────────────────────
        if len(v) >= 20:
            obv = (v * np.sign(c.diff())).cumsum()
            features["obv_slope_10d"] = (obv.iloc[-1] - obv.iloc[-10]) / (abs(obv.iloc[-10]) + 1e-9)

        # ── Price position ───────────────────────────────
        for period in [20, 60, 120]:
            if len(c) >= period:
                hh = h.tail(period).max()
                ll = l.tail(period).min()
                rng = hh - ll
                features[f"price_position_{period}d"] = (c.iloc[-1] - ll) / (rng + 1e-9)

        # ── Returns consistency ──────────────────────────
        ret_series = c.pct_change().dropna()
        if len(ret_series) >= 20:
            recent = ret_series.tail(20)
            features["up_days_ratio_20d"] = (recent > 0).sum() / 20
            features["avg_up_return"] = recent[recent > 0].mean() if (recent > 0).any() else 0
            features["avg_down_return"] = abs(recent[recent < 0].mean()) if (recent < 0).any() else 0

        # ── Volume-Price relationship ────────────────────
        if len(c) >= 10:
            vol_ret_corr = v.tail(10).corr(c.tail(10).pct_change().dropna())
            features["vol_price_corr_10d"] = vol_ret_corr if not np.isnan(vol_ret_corr) else 0

        return pd.Series(features)

    # ── Factor implementations ──────────────────────────

    def _rsi(self, c: pd.Series, period: int) -> dict:
        delta = c.diff()
        gain = delta.clip(lower=0).rolling(period).mean()
        loss = (-delta.clip(upper=0)).rolling(period).mean()
        rs = gain / (loss + 1e-9)
        rsi_val = 100 - 100 / (1 + rs.iloc[-1])
        return {f"rsi_{period}": rsi_val}

    def _atr(self, h, l, c, period) -> dict:
        hl = h - l
        hc = (h - c.shift()).abs()
        lc = (l - c.shift()).abs()
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        atr_val = tr.rolling(period).mean().iloc[-1]
        return {f"atr_{period}": atr_val / c.iloc[-1]}  # Normalized ATR

    def _macd(self, c) -> dict:
        ema12 = c.ewm(span=12).mean()
        ema26 = c.ewm(span=26).mean()
        macd_line = ema12 - ema26
        signal = macd_line.ewm(span=9).mean()
        hist = macd_line - signal
        return {
            "macd": macd_line.iloc[-1] / c.iloc[-1],
            "macd_signal": signal.iloc[-1] / c.iloc[-1],
            "macd_hist": hist.iloc[-1] / c.iloc[-1],
        }

    def _kdj(self, h, l, c, period=9) -> dict:
        low_n = l.rolling(period).min()
        high_n = h.rolling(period).max()
        rsv = (c - low_n) / (high_n - low_n + 1e-9) * 100
        k = rsv.ewm(com=2).mean()
        d = k.ewm(com=2).mean()
        j = 3 * k - 2 * d
        return {"kdj_k": k.iloc[-1], "kdj_d": d.iloc[-1], "kdj_j": j.iloc[-1]}

    def _bollinger(self, c, period) -> dict:
        mid = c.rolling(period).mean()
        std = c.rolling(period).std()
        upper = mid + 2 * std
        lower = mid - 2 * std
        band_range = upper.iloc[-1] - lower.iloc[-1]
        if band_range > 0:
            pos = (c.iloc[-1] - lower.iloc[-1]) / band_range
        else:
            pos = 0.5
        width = band_range / mid.iloc[-1] if mid.iloc[-1] > 0 else 0
        return {
            f"bb_position_{period}": pos,
            f"bb_width_{period}": width,
        }

    def _volume_factors(self, v, c) -> dict:
        result = {}
        for period in [5, 20]:
            if len(v) >= period:
                ma = v.rolling(period).mean()
                result[f"vol_ratio_{period}"] = v.iloc[-1] / ma.iloc[-1]
        if len(v) >= 10:
            result["vol_trend"] = v.tail(5).mean() / v.head(5).mean() - 1
        return result
