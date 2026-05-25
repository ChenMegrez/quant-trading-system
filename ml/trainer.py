"""Model training orchestrator — builds labels, features, trains, evaluates, saves."""

import logging
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, accuracy_score, classification_report

from ml.features.stock_features import StockFeatureEngineer
from ml.features.pipeline import FeaturePipeline, build_training_data
from ml.models.xgb_classifier import XGBStockClassifier
from ml.models.lgb_ranker import LGBStockRanker
from data.storage.repository import KlineRepository, StockInfoRepository

logger = logging.getLogger(__name__)


class MLTrainer:
    """Unified trainer for all ML models."""

    def __init__(
        self,
        model_dir: str = "data_cache/model_checkpoints",
        forecast_days: int = 5,
    ):
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.forecast_days = forecast_days
        self.kline_repo = KlineRepository()
        self.stock_repo = StockInfoRepository()
        self.engineer = StockFeatureEngineer()
        self.feature_pipeline = FeaturePipeline()

    def prepare_data(
        self,
        train_end_date: date | None = None,
        min_history: int = 80,
    ) -> tuple[pd.DataFrame, pd.Series]:
        """Build labeled training data from all stocks in DB."""
        if train_end_date is None:
            train_end_date = date.today() - timedelta(days=self.forecast_days + 5)

        stock_codes = self.stock_repo.get_codes()
        if not stock_codes:
            raise RuntimeError("No stock codes in database. Run data sync first.")

        # Limit to stocks with sufficient data
        valid_codes = []
        for code in stock_codes:
            df = self.kline_repo.get_daily(
                code,
                train_end_date - timedelta(days=365),
                train_end_date,
            )
            if len(df) >= min_history:
                valid_codes.append(code)

        logger.info(
            f"Preparing training data: {len(valid_codes)}/{len(stock_codes)} stocks "
            f"with >= {min_history} days history"
        )

        X, y = build_training_data(
            self.kline_repo,
            valid_codes,
            train_end_date,
            self.engineer,
            forecast_days=self.forecast_days,
        )

        # Balance check
        n_pos = y.sum()
        n_neg = len(y) - n_pos
        logger.info(
            f"Training data: {len(X)} samples, {len(X.columns)} features, "
            f"pos={n_pos} ({n_pos/len(y)*100:.1f}%), neg={n_neg}"
        )

        return X, y

    def train_xgboost(self, X: pd.DataFrame, y: pd.Series) -> dict:
        """Train XGBoost classifier and save."""
        logger.info("Training XGBoost classifier...")

        X_scaled = self.feature_pipeline.fit_transform(X)
        self.feature_pipeline.save(str(self.model_dir / "feature_pipeline.pkl"))

        model = XGBStockClassifier(str(self.model_dir))

        # Train/validation split (temporal: last 20% for eval)
        split_idx = int(len(X_scaled) * 0.8)
        X_train, X_val = X_scaled.iloc[:split_idx], X_scaled.iloc[split_idx:]
        y_train, y_val = y.iloc[:split_idx], y.iloc[split_idx:]

        result = model.train(X_train, y_train, eval_set=[(X_val, y_val)])

        # Evaluate
        if len(X_val) > 0:
            y_pred = model.predict_proba(X_val)
            y_class = (y_pred >= 0.5).astype(int)
            auc = roc_auc_score(y_val, y_class)
            acc = accuracy_score(y_val, y_class)
            result["auc"] = round(auc, 4)
            result["accuracy"] = round(acc, 4)
            logger.info(f"XGBoost eval: AUC={auc:.4f}, Accuracy={acc:.4f}")

        model.save("xgb_stock")
        return result

    def train_lightgbm(self, X: pd.DataFrame, y: pd.Series) -> dict:
        """Train LightGBM ranker and save."""
        logger.info("Training LightGBM ranker...")

        X_scaled = self.feature_pipeline.fit_transform(X)
        self.feature_pipeline.save(str(self.model_dir / "feature_pipeline.pkl"))

        model = LGBStockRanker(str(self.model_dir))

        # For ranking, each row is its own query (single-stock ranking)
        # Group sizes must sum to len(X)
        group_size = min(20, max(1, len(X) // 10))
        n_groups = len(X) // group_size
        groups = [group_size] * n_groups
        remainder = len(X) - sum(groups)
        if remainder > 0:
            groups.append(remainder)
        groups = np.array(groups, dtype=np.int32)

        model.train(X_scaled, y, groups=groups)
        model.save("lgb_ranker")

        return {"samples": len(X), "features": len(X.columns)}

    def run_full_training(
        self, train_end_date: date | None = None
    ) -> dict:
        """Run complete training pipeline: data → features → train → save."""
        X, y = self.prepare_data(train_end_date)

        if len(X) < 20:
            logger.warning("Not enough training data")
            return {"error": "insufficient data"}

        results = {}

        # XGBoost
        try:
            results["xgb"] = self.train_xgboost(X.copy(), y.copy())
        except Exception as e:
            logger.error(f"XGBoost training failed: {e}", exc_info=True)
            results["xgb"] = {"error": str(e)}

        # LightGBM
        try:
            results["lgb"] = self.train_lightgbm(X.copy(), y.copy())
        except Exception as e:
            logger.error(f"LightGBM training failed: {e}", exc_info=True)
            results["lgb"] = {"error": str(e)}

        logger.info(f"Training complete: {results}")
        return results


if __name__ == "__main__":
    from utils.logging_config import setup_logging
    setup_logging("INFO")

    trainer = MLTrainer(forecast_days=5)
    results = trainer.run_full_training()
    print(f"\nTraining results: {results}")
