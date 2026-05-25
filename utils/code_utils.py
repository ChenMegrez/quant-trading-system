"""Stock code normalization utilities for A-share market."""

import re

SH_PREFIXES = ("6", "5")
SZ_PREFIXES = ("0", "2", "3")
BJ_PREFIXES = ("8", "4")


def normalize_code(raw: str) -> str:
    """Normalize any A-share stock code to standard format 'XXXXXX.MARKET'.

    Examples:
        '600000' -> '600000.SH'
        '000001' -> '000001.SZ'
        'sh600000' -> '600000.SH'
        '600000.SH' -> '600000.SH'
        '123456.SZ' -> '123456.SZ' (convertible bond)
    """
    raw = str(raw).strip().lower()

    # Already normalized — always return uppercase market suffix
    m = re.match(r"^(\d{6})\.(sh|sz|bj)$", raw)
    if m:
        return f"{m.group(1)}.{m.group(2).upper()}"

    # With prefix like sh600000 / sz000001
    m = re.match(r"^(sh|sz|bj)(\d{6})$", raw)
    if m:
        code = m.group(2)
        market = _market_from_prefix(m.group(1))
        return f"{code}.{market}"

    # Bare 6-digit code
    m = re.match(r"^(\d{6})$", raw)
    if m:
        code = m.group(1)
        return f"{code}.{_market_from_code(code)}"

    # With suffix like 600000.SH
    m = re.match(r"^(\d{6})\.(SH|SZ|BJ)$", raw, re.IGNORECASE)
    if m:
        return raw.upper()

    raise ValueError(f"Cannot normalize stock code: {raw}")


def _market_from_code(code: str) -> str:
    first = code[0]
    if first in SH_PREFIXES:
        return "SH"
    if first in SZ_PREFIXES:
        return "SZ"
    if first in BJ_PREFIXES:
        return "BJ"
    return "SZ"


def _market_from_prefix(prefix: str) -> str:
    return {"sh": "SH", "sz": "SZ", "bj": "BJ"}[prefix]


def to_akshare_format(normalized: str) -> str:
    """Convert '600000.SH' to akshare format if needed."""
    code, market = normalized.split(".")
    return normalized


def to_tushare_format(normalized: str) -> str:
    """Convert '600000.SH' to tushare format '600000.SH'."""
    return normalized  # Same format


def is_stock(code: str) -> bool:
    """Check if code is a stock (not convertible bond)."""
    code = normalize_code(code)
    parts = code.split(".")
    # Convertible bonds start with '12' in SZ or '11' in SH
    return not parts[0].startswith(("11", "12"))


def is_convertible_bond(code: str) -> bool:
    return not is_stock(code)
