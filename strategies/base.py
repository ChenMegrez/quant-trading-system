"""Base strategy class — every strategy inherits from this."""

from abc import ABC, abstractmethod
from datetime import date
import logging
import pandas as pd
from data.storage.repository import KlineRepository, StockInfoRepository, ConvertibleBondRepository
from strategies.signal import Signal, SignalDirection, AssetType

logger = logging.getLogger(__name__)


class BaseStrategy(ABC):
    """Strategies are stateless — they read from DB, compute, return signals."""

    name: str = "base"
    asset_type: AssetType = AssetType.STOCK
    description: str = ""
    version: str = "1.0.0"
    min_data_days: int = 120

    def __init__(self, params: dict | None = None):
        self.params = params or {}
        self._kline_repo = KlineRepository()
        self._stock_repo = StockInfoRepository()
        self._cb_repo = ConvertibleBondRepository()

    @abstractmethod
    def scan(self, trade_date: date) -> list[Signal]:
        """Scan the universe on trade_date and return signals."""

    def get_history(self, code: str, trade_date: date) -> pd.DataFrame:
        """Pull historical kline up to trade_date from DB."""
        from datetime import timedelta
        start = trade_date - timedelta(days=self.min_data_days * 2)
        return self._kline_repo.get_daily(code, start, trade_date)

    def get_stock_universe(self) -> pd.DataFrame:
        """Return all stock codes and names from DB."""
        return self._stock_repo.get_all()

    def get_cb_universe(self) -> pd.DataFrame:
        """Return all convertible bond info."""
        return self._cb_repo.get_cb_list()

    def make_signal(
        self,
        direction: SignalDirection,
        code: str,
        name: str,
        confidence: float,
        price: float,
        reasoning: str,
        **extra,
    ) -> Signal:
        confidence = max(0.0, min(1.0, confidence))
        return Signal(
            code=code,
            name=name,
            asset_type=self.asset_type,
            direction=direction,
            strategy_name=self.name,
            confidence=round(confidence, 2),
            price=round(price, 2),
            reasoning=reasoning,
            extra=extra,
        )
