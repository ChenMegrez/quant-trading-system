"""Chinese financial news sentiment analysis — keyword-based baseline."""


class NewsSentimentAnalyzer:
    """Lightweight Chinese financial sentiment using keyword matching.

    Upgrade path: replace with FinBERT or similar transformer model.
    """

    POSITIVE = [
        "利好", "增长", "突破", "翻倍", "利润大增", "订单饱满",
        "涨停", "大涨", "机构增持", "回购", "分红", "业绩预增",
        "中标", "创新高", "盈利改善", "产能扩张", "扭亏为盈",
        "超预期", "景气", "需求旺盛", "量价齐升", "龙头",
        "突破新高", "放量上涨", "主力资金", "北向资金",
    ]

    NEGATIVE = [
        "利空", "减持", "亏损", "下滑", "跌停", "爆雷",
        "调查", "监管函", "退市", "暂停上市", "业绩预降",
        "商誉减值", "债务违约", "质押风险", "诉讼",
        "处罚", "整改", "关停", "限产", "原材料上涨",
        "低于预期", "需求疲软", "量缩", "股东减持", "套现",
    ]

    INTENSIFIERS = {
        "大幅": 1.5, "严重": 1.5, "连续": 1.3,
        "持续": 1.2, "首次": 1.2, "创": 1.3,
    }

    def __init__(self, method: str = "keyword"):
        self.method = method

    def analyze_batch(self, articles: list[dict]) -> dict:
        if not articles:
            return self._neutral_result("no articles")

        scores = []
        for a in articles:
            text = a.get("title", "") + " " + a.get("content", "")
            scores.append(self._score_text(text))

        avg = sum(scores) / len(scores)
        pos_count = sum(1 for s in scores if s > 0.55)
        neg_count = sum(1 for s in scores if s < 0.45)

        label = "positive" if avg > 0.55 else "negative" if avg < 0.45 else "neutral"
        return {
            "sentiment_score": round(avg, 3),
            "sentiment_label": label,
            "positive_articles": pos_count,
            "negative_articles": neg_count,
            "total_articles": len(scores),
        }

    def analyze_single(self, text: str) -> float:
        """Return sentiment score 0-1 (0=negative, 1=positive)."""
        return self._score_text(text)

    def _score_text(self, text: str) -> float:
        pos_hits = sum(1 for w in self.POSITIVE if w in text)
        neg_hits = sum(1 for w in self.NEGATIVE if w in text)

        # Intensity modifiers
        intensity = 1.0
        for word, factor in self.INTENSIFIERS.items():
            if word in text:
                intensity = max(intensity, factor)

        if pos_hits + neg_hits == 0:
            return 0.5

        raw_score = pos_hits / (pos_hits + neg_hits)
        # Push toward extremes based on intensity
        adjusted = 0.5 + (raw_score - 0.5) * intensity
        return max(0.0, min(1.0, adjusted))

    @staticmethod
    def _neutral_result(reason: str = "") -> dict:
        return {
            "sentiment_score": 0.5,
            "sentiment_label": "neutral",
            "positive_articles": 0,
            "negative_articles": 0,
            "total_articles": 0,
        }
