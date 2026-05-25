"""Data cleaner — handles A-share specific data quality issues."""

import logging
import pandas as pd

logger = logging.getLogger(__name__)


class DataCleaner:
    """Handles A-share data quirks: suspended stocks, ST flags, missing values."""

    def remove_suspended_stocks(self, df: pd.DataFrame) -> pd.DataFrame:
        """Filter out rows where volume is zero (停牌/suspended)."""
        if "volume" not in df.columns:
            return df
        before = len(df)
        df = df[df["volume"] > 0].copy()
        removed = before - len(df)
        if removed:
            logger.debug(f"Removed {removed} rows with zero volume (suspended)")
        return df

    def filter_st(self, df: pd.DataFrame, code_col: str = "code") -> pd.DataFrame:
        """Filter out ST stocks by name pattern if name column exists."""
        if "name" not in df.columns or code_col not in df.columns:
            return df
        before = len(df)
        st_mask = ~df["name"].str.contains(r"^\*?ST", na=False)
        df = df[st_mask].copy()
        removed = before - len(df)
        if removed:
            logger.info(f"Filtered out {removed} ST stocks")
        return df

    def drop_duplicate_rows(self, df: pd.DataFrame, subset: list[str]) -> pd.DataFrame:
        before = len(df)
        df = df.drop_duplicates(subset=subset, keep="last")
        removed = before - len(df)
        if removed:
            logger.debug(f"Dropped {removed} duplicate rows")
        return df

    def handle_outliers(self, df: pd.DataFrame, columns: list[str], n_std: float = 5.0) -> pd.DataFrame:
        """Clip values beyond n_std from the mean to the boundary value."""
        for col in columns:
            if col not in df.columns:
                continue
            mean = df[col].mean()
            std = df[col].std()
            lower = mean - n_std * std
            upper = mean + n_std * std
            clipped = df[col].clip(lower, upper)
            n_clipped = (df[col] != clipped).sum()
            if n_clipped:
                logger.debug(f"Clipped {n_clipped} outliers in {col}")
                df[col] = clipped
        return df

    def fill_small_gaps(self, df: pd.DataFrame, max_gap: int = 3) -> pd.DataFrame:
        """Forward-fill small gaps in price data, but don't fill across long suspensions."""
        if "close" not in df.columns:
            return df

        # Sort by trade_date if present
        if "trade_date" in df.columns:
            df = df.sort_values("trade_date")

        for col in ["open", "high", "low", "close"]:
            if col in df.columns:
                df[col] = df[col].ffill(limit=max_gap)
        return df

    def clean_kline(self, df: pd.DataFrame) -> pd.DataFrame:
        """Full kline cleaning pipeline."""
        df = self.remove_suspended_stocks(df)
        df = self.drop_duplicate_rows(df, subset=["trade_date"])
        df = self.fill_small_gaps(df)
        df = df.sort_values("trade_date").reset_index(drop=True)
        return df
