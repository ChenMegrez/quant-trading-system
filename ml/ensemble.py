"""ML Ensemble — combines multiple models into a confidence adjustment factor."""

import logging
from datetime import date
import pandas as pd
from ml.models.xgb_classifier import XGBStockClassifier
from ml.models.lgb_ranker import LGBStockRanker
from ml.models.sentiment import NewsSentimentAnalyzer

logger = logging.getLogger(__name__)


class MLEnsemble:
    """Wraps ML models into a single confidence-adjustment pipeline.

    Usage:
        ensemble = MLEnsemble(config)
        for signal in strategy_signals:
            signal.confidence = ensemble.adjust_confidence(signal, features)
    """

    def __init__(self, config: dict):
        self.config = config
        self.xgb: XGBStockClassifier | None = None
        self.lgb: LGBStockRanker | None = None
        self.sentiment = NewsSentimentAnalyzer()

        xgb_cfg = config.get("xgb", {})
        lgb_cfg = config.get("lgb", {})

        if xgb_cfg.get("enabled"):
            self.xgb = XGBStockClassifier()
            model_name = xgb_cfg.get("model_name", "xgb_stock")
            if self.xgb.is_available(model_name):
                self.xgb.load(model_name)
                logger.info("XGBoost model loaded")
            else:
                logger.warning("XGBoost enabled but model not found")
                self.xgb = None

        if lgb_cfg.get("enabled"):
            self.lgb = LGBStockRanker()
            model_name = lgb_cfg.get("model_name", "lgb_ranker")
            if self.lgb.is_available(model_name):
                self.lgb.load(model_name)
                logger.info("LightGBM model loaded")
            else:
                logger.warning("LightGBM enabled but model not found")
                self.lgb = None

    @property
    def is_enabled(self) -> bool:
        return self.config.get("enabled", False) and (self.xgb is not None or self.lgb is not None)

    def adjust_confidence(
        self,
        code: str,
        base_confidence: float,
        features: pd.Series | dict | None = None,
        news_articles: list[dict] | None = None,
    ) -> float:
        """Adjust a signal's confidence using available ML models.

        Returns adjusted confidence clamped to [0.05, 0.95].
        """
        if not self.is_enabled:
            return base_confidence

        adjustments = []
        weights = []

        # XGBoost prediction
        if self.xgb is not None and features is not None:
            try:
                if isinstance(features, dict):
                    features = pd.Series(features)
                fx = pd.DataFrame([features])
                proba = self.xgb.predict_proba(fx).iloc[0]
                ml_conf = proba
                adjustments.append(ml_conf)
                weights.append(0.40)
            except Exception:
                logger.debug(f"XGB prediction failed for {code}", exc_info=True)

        # LightGBM prediction
        if self.lgb is not None and features is not None:
            try:
                if isinstance(features, dict):
                    features = pd.Series(features)
                fx = pd.DataFrame([features])
                scores = self.lgb.predict(fx)
                # Normalize ranking score to [0, 1] via sigmoid
                ml_conf = 1.0 / (1.0 + float(__import__("numpy").exp(-scores.iloc[0] / 10)))
                adjustments.append(ml_conf)
                weights.append(0.30)
            except Exception:
                logger.debug(f"LGB prediction failed for {code}", exc_info=True)

        # Sentiment
        if news_articles:
            sent = self.sentiment.analyze_batch(news_articles)
            sent_conf = sent["sentiment_score"]
            adjustments.append(sent_conf)
            weights.append(0.30)

        if not adjustments:
            return base_confidence

        # Weighted average of ML predictions
        total_w = sum(weights)
        ml_confidence = sum(a * w for a, w in zip(adjustments, weights)) / total_w

        # Blend: 30% ML, 70% strategy
        adjusted = 0.30 * ml_confidence + 0.70 * base_confidence

        return round(max(0.05, min(0.95, adjusted)), 2)


class MLConfidenceBooster:
    """Pluggable into strategy pipeline: adjusts Signal.confidence using ML."""

    def __init__(self, ensemble: MLEnsemble | None = None):
        self.ensemble = ensemble
        self._feature_cache: dict[str, pd.Series] = {}

    def boost_signals(self, signals: list) -> list:
        """Apply ML confidence adjustment to each signal in place."""
        if self.ensemble is None or not self.ensemble.is_enabled:
            return signals

        for signal in signals:
            features = self._feature_cache.get(signal.code)
            signal.confidence = self.ensemble.adjust_confidence(
                signal.code,
                signal.confidence,
                features=features,
            )
        return signals

    def set_features(self, features_by_code: dict[str, pd.Series]):
        self._feature_cache = features_by_code
