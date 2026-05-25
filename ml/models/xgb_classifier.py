"""XGBoost classifier — predicts up/down probability over forecast horizon."""

import logging
from pathlib import Path
import numpy as np
import pandas as pd
import xgboost as xgb

logger = logging.getLogger(__name__)


class XGBStockClassifier:
    """Binary classifier: predicts P(stock goes up in next N days)."""

    def __init__(self, model_dir: str = "data_cache/model_checkpoints"):
        self.model: xgb.XGBClassifier | None = None
        self.feature_names: list[str] = []
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)

    def train(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        eval_set=None,
        n_estimators: int = 150,
        max_depth: int = 5,
        learning_rate: float = 0.05,
    ) -> dict:
        self.feature_names = list(X.columns)

        pos_weight = (len(y) - y.sum()) / max(y.sum(), 1)

        self.model = xgb.XGBClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            learning_rate=learning_rate,
            subsample=0.8,
            colsample_bytree=0.8,
            scale_pos_weight=min(pos_weight, 5.0),
            eval_metric="logloss",
            random_state=42,
            verbosity=0,
        )

        if eval_set is None:
            eval_set = [(X, y)]

        self.model.fit(
            X, y,
            eval_set=eval_set,
            verbose=False,
        )

        # Compute feature importance
        importance = dict(zip(self.feature_names, self.model.feature_importances_))
        top5 = sorted(importance.items(), key=lambda x: x[1], reverse=True)[:5]

        logger.info(
            f"XGBoost trained: {len(X)} samples, "
            f"top features: {[f'{n}({v:.3f})' for n, v in top5]}"
        )
        return {"top_features": top5}

    def predict_proba(self, X: pd.DataFrame) -> pd.Series:
        if self.model is None:
            raise RuntimeError("Model not trained. Call train() or load().")
        X = X.reindex(columns=self.feature_names, fill_value=0)
        proba = self.model.predict_proba(X)[:, 1]
        return pd.Series(proba, index=X.index)

    def predict(self, X: pd.DataFrame, threshold: float = 0.5) -> pd.Series:
        proba = self.predict_proba(X)
        return (proba >= threshold).astype(int)

    def save(self, name: str = "xgb_stock"):
        import joblib
        joblib.dump(self.model, self.model_dir / f"{name}.pkl")
        joblib.dump(self.feature_names, self.model_dir / f"{name}_features.pkl")
        logger.info(f"XGBoost model saved: {name}")

    def load(self, name: str = "xgb_stock"):
        import joblib
        self.model = joblib.load(self.model_dir / f"{name}.pkl")
        self.feature_names = joblib.load(self.model_dir / f"{name}_features.pkl")
        logger.info(f"XGBoost model loaded: {name}")
        return self

    def is_available(self, name: str = "xgb_stock") -> bool:
        return (self.model_dir / f"{name}.pkl").exists()
