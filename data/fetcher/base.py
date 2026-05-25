"""Abstract base class for all data fetchers. Adapter pattern."""

from abc import ABC, abstractmethod
from datetime import date
import pandas as pd


class AbstractDataFetcher(ABC):
    """Every data source adapts to this interface.
    Adding a new source = one file + registry entry.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @abstractmethod
    def fetch_stock_list(self) -> pd.DataFrame:
        """Return all A-share stocks: columns [code, name, market, list_date]."""

    @abstractmethod
    def fetch_daily_kline(
        self, code: str, start: date, end: date, adjust: str = "qfq"
    ) -> pd.DataFrame:
        """Daily OHLCV: columns [date, open, high, low, close, volume, amount]."""

    @abstractmethod
    def fetch_convertible_bond_list(self) -> pd.DataFrame:
        """All CBs: [cb_code, stock_code, cb_name, list_date, maturity_date]."""

    @abstractmethod
    def fetch_cb_daily(self, code: str, start: date, end: date) -> pd.DataFrame:
        """CB daily: [cb_code, trade_date, close, premium_rate, conversion_value, conversion_price, volume]."""

    @abstractmethod
    def fetch_financials(self, code: str) -> pd.DataFrame:
        """Quarterly financials: revenue, net_profit, ROE, debt_ratio, etc."""

    @abstractmethod
    def fetch_news(self, code: str, days: int = 7) -> list[dict]:
        """Recent news: [{title, content, source, pub_time}]."""

    @abstractmethod
    def ping(self) -> bool:
        """Health check."""
