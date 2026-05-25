"""Fetcher registry — factory for creating data fetcher instances."""

import logging
from data.fetcher.base import AbstractDataFetcher
from data.fetcher.akshare_fetcher import AkshareDataFetcher

logger = logging.getLogger(__name__)

_FETCHER_CLASSES: dict[str, type[AbstractDataFetcher]] = {
    "akshare": AkshareDataFetcher,
}


def register_fetcher(name: str, cls: type[AbstractDataFetcher]) -> None:
    _FETCHER_CLASSES[name] = cls
    logger.info(f"Registered fetcher: {name}")


def get_fetcher(name: str = "akshare") -> AbstractDataFetcher:
    cls = _FETCHER_CLASSES.get(name)
    if cls is None:
        available = list(_FETCHER_CLASSES.keys())
        raise ValueError(f"Unknown fetcher: '{name}'. Available: {available}")
    return cls()


def list_fetchers() -> list[str]:
    return list(_FETCHER_CLASSES.keys())
