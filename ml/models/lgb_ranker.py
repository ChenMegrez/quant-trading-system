"""LightGBM ranker — cross-sectional stock ranking by expected return."""

import logging
from pathlib import Path
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class LGBStockRanker:
    """Learning-to-rank: ranks stocks within the same date by predicted return."""

    def __init__(self, model_dir: str = "data_cache/model_checkpoints"):
        self.model = None
        self.feature_names: list[str] = []
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)

    def train(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        groups: np.ndarray | None = None,
        n_estimators: int = 150,
    ) -> dict:
        import lightgbm as lgb

        self.feature_names = list(X.columns)

        self.model = lgb.LGBMRanker(
            objective="lambdarank",
            metric="ndcg",
            n_estimators=n_estimators,
            learning_rate=0.05,
            num_leaves=31,
            min_data_in_leaf=20,
            verbosity=-1,
            random_state=42,
        )

        if groups is None:
            groups = np.ones(len(X), dtype=int)

        self.model.fit(X, y, group=groups)

        logger.info(f"LightGBM ranker trained: {len(X)} samples")
        return {}

    def predict(self, X: pd.DataFrame) -> pd.Series:
        if self.model is None:
            raise RuntimeError("Model not trained.")
        X = X.reindex(columns=self.feature_names, fill_value=0)
        scores = self.model.predict(X)
        return pd.Series(scores, index=X.index)

    def rank_stocks(self, X: pd.DataFrame, top_n: int = 20) -> list[str]:
        scores = self.predict(X)
        return scores.nlargest(top_n).index.tolist()

    def save(self, name: str = "lgb_ranker"):
        import joblib
        joblib.dump(self.model, self.model_dir / f"{name}.pkl")
        joblib.dump(self.feature_names, self.model_dir / f"{name}_features.pkl")

    def load(self, name: str = "lgb_ranker"):
        import joblib
        self.model = joblib.load(self.model_dir / f"{name}.pkl")
        self.feature_names = joblib.load(self.model_dir / f"{name}_features.pkl")
        return self

    def is_available(self, name: str = "lgb_ranker") -> bool:
        return (self.model_dir / f"{name}.pkl").exists()
