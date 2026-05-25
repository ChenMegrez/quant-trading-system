"""Feature pipeline — standardization, NaN handling, temporal splitting."""

import logging
import numpy as np
import pandas as pd
from sklearn.preprocessing import RobustScaler

logger = logging.getLogger(__name__)


class FeaturePipeline:
    """Standardizes features with RobustScaler and handles NaNs."""

    def __init__(self, scaler=None):
        self.scaler = scaler or RobustScaler()
        self.fitted = False
        self.feature_names: list[str] = []

    def fit(self, X: pd.DataFrame):
        """Fit scaler on training data."""
        self.feature_names = list(X.columns)
        X_clean = self._preprocess(X)
        self.scaler.fit(X_clean)
        self.fitted = True
        logger.info(f"Fitted FeaturePipeline on {len(self.feature_names)} features, {len(X)} samples")

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        if not self.fitted:
            raise RuntimeError("FeaturePipeline not fitted. Call fit() first.")
        X_clean = self._preprocess(X)
        # Ensure same columns
        missing = set(self.feature_names) - set(X_clean.columns)
        for col in missing:
            X_clean[col] = 0.0
        X_clean = X_clean[self.feature_names]
        scaled = self.scaler.transform(X_clean)
        return pd.DataFrame(scaled, index=X_clean.index, columns=self.feature_names)

    def fit_transform(self, X: pd.DataFrame) -> pd.DataFrame:
        self.fit(X)
        return self.transform(X)

    def _preprocess(self, X: pd.DataFrame) -> pd.DataFrame:
        X = X.copy()
        # Drop columns that are all NaN
        X = X.dropna(axis=1, how="all")
        # Fill infinite values
        X = X.replace([np.inf, -np.inf], np.nan)
        # Fill NaNs with median
        for col in X.columns:
            if X[col].isna().any():
                median_val = X[col].median()
                X[col] = X[col].fillna(median_val if not np.isnan(median_val) else 0)
        return X

    def save(self, path: str):
        import joblib
        joblib.dump({"scaler": self.scaler, "feature_names": self.feature_names}, path)
        logger.info(f"FeaturePipeline saved to {path}")

    def load(self, path: str):
        import joblib
        data = joblib.load(path)
        self.scaler = data["scaler"]
        self.feature_names = data["feature_names"]
        self.fitted = True
        logger.info(f"FeaturePipeline loaded from {path}")
        return self


def build_training_data(
    kline_repo,
    stock_codes: list[str],
    trade_date,
    engineer,
    forecast_days: int = 5,
) -> tuple[pd.DataFrame, pd.Series]:
    """Build feature matrix X and label vector y from historical data.

    For each stock, compute features as of trade_date, then look ahead
    forecast_days to determine if the stock went up (y=1) or not (y=0).

    Returns:
        X: Feature DataFrame, index=stock_code
        y: Binary label Series, index=stock_code
    """
    features_list = []
    labels = {}

    from datetime import timedelta

    for code in stock_codes:
        df = kline_repo.get_daily(
            code,
            trade_date - timedelta(days=365),
            trade_date,
        )
        if len(df) < 60:
            continue

        feats = engineer.build_all_features(df)
        if feats.empty:
            continue

        # Look ahead for label
        future = kline_repo.get_daily(
            code,
            trade_date + timedelta(days=1),
            trade_date + timedelta(days=forecast_days + 10),
        )
        if len(future) >= forecast_days:
            future_price = future["close"].iloc[min(forecast_days - 1, len(future) - 1)]
            current_price = df["close"].iloc[-1]
            labels[code] = 1 if future_price > current_price else 0
        else:
            continue

        feats.name = code
        features_list.append(feats)

    if not features_list:
        return pd.DataFrame(), pd.Series(dtype=int)

    X = pd.DataFrame(features_list)
    y = pd.Series(labels, name="label")
    return X, y
