"""Data normalizer — column standardization and derived columns."""

import logging
import pandas as pd

logger = logging.getLogger(__name__)


class DataNormalizer:
    """Column name standardization and derived column computation."""

    COLUMN_MAP = {
        "日期": "trade_date",
        "date": "trade_date",
        "开盘": "open",
        "open": "open",
        "最高": "high",
        "high": "high",
        "最低": "low",
        "low": "low",
        "收盘": "close",
        "close": "close",
        "成交量": "volume",
        "volume": "volume",
        "成交额": "amount",
        "amount": "amount",
        "换手率": "turnover",
        "turnover": "turnover",
    }

    def normalize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Rename common Chinese / English column names to standard English."""
        df = df.rename(columns={
            k: v for k, v in self.COLUMN_MAP.items()
            if k in df.columns and k != v
        })
        return df

    def add_return_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add daily pct_change and log_return based on close price."""
        if "close" not in df.columns:
            return df

        df = df.sort_values("trade_date").reset_index(drop=True)
        df["pct_change"] = df["close"].pct_change()
        df["log_return"] = df["close"].apply(lambda x: __import__("math").log(x)).diff()
        return df

    def add_moving_averages(self, df: pd.DataFrame, periods: list[int] | None = None) -> pd.DataFrame:
        periods = periods or [5, 10, 20, 60]
        if "close" not in df.columns:
            return df

        for p in periods:
            df[f"ma_{p}"] = df["close"].rolling(window=p).mean()
        return df

    def add_volume_ma(self, df: pd.DataFrame, period: int = 20) -> pd.DataFrame:
        if "volume" not in df.columns:
            return df
        df["volume_ma"] = df["volume"].rolling(window=period).mean()
        df["volume_ratio"] = df["volume"] / df["volume_ma"]
        return df

    def normalize_daily_kline(self, df: pd.DataFrame) -> pd.DataFrame:
        """Full normalization pipeline for daily kline data."""
        df = self.normalize_columns(df)

        # Ensure date column is proper type
        if "trade_date" in df.columns:
            df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.date

        # Ensure numeric types for OHLCV
        for col in ["open", "high", "low", "close", "volume", "amount"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        # Add derived columns
        df = self.add_return_columns(df)
        df = self.add_moving_averages(df)
        df = self.add_volume_ma(df)

        return df
