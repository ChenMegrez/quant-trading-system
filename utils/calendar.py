"""A-share trading calendar utilities."""

from datetime import date, timedelta
from functools import lru_cache
import logging

logger = logging.getLogger(__name__)

try:
    import akshare as ak
    _AKSHARE_AVAILABLE = True
except ImportError:
    _AKSHARE_AVAILABLE = False


def _fetch_trade_calendar(year: int) -> set[date]:
    """Fetch trading days for a year from akshare. Returns set of dates."""
    if not _AKSHARE_AVAILABLE:
        return _estimate_trading_days(year)
    try:
        df = ak.tool_trade_date_hist_sina()
        df.columns = [c.lower() for c in df.columns]
        trade_date_col = "trade_date" if "trade_date" in df.columns else df.columns[0]
        dates = pd.to_datetime(df[trade_date_col])
        year_dates = set(
            d.date() for d in dates
            if d.year == year
        )
        return year_dates
    except Exception:
        logger.warning("Failed to fetch trading calendar, using estimate", exc_info=True)
        return _estimate_trading_days(year)


def _estimate_trading_days(year: int) -> set[date]:
    """Fallback: all weekdays minus approximate holidays."""
    result = set()
    d = date(year, 1, 1)
    end = date(year, 12, 31)
    while d <= end:
        if d.weekday() < 5:
            result.add(d)
        d += timedelta(days=1)
    return result


@lru_cache(maxsize=4)
def get_trading_days(year: int) -> set[date]:
    return _fetch_trade_calendar(year)


def is_trading_day(d: date) -> bool:
    return d in get_trading_days(d.year)


def next_trading_day(d: date) -> date:
    """Return the next trading day on or after d."""
    while not is_trading_day(d):
        d += timedelta(days=1)
    return d


def prev_trading_day(d: date) -> date:
    """Return the previous trading day on or before d."""
    while not is_trading_day(d):
        d -= timedelta(days=1)
    return d


def trading_day_offset(d: date, offset: int) -> date:
    """Return a trading day offset days from d (positive = forward)."""
    step = 1 if offset > 0 else -1
    remaining = abs(offset)
    current = d
    while remaining > 0:
        current += timedelta(days=step)
        if is_trading_day(current):
            remaining -= 1
    return current


import pandas as pd
