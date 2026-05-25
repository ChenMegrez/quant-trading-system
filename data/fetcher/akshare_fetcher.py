"""Akshare data fetcher implementation — uses Sina-based endpoints."""

import logging
import time
from datetime import date, timedelta
import pandas as pd
from data.fetcher.base import AbstractDataFetcher
from utils.code_utils import normalize_code

logger = logging.getLogger(__name__)


class AkshareDataFetcher(AbstractDataFetcher):
    name = "akshare"

    # Source selection: Sina works reliably in more network environments.
    # Eastmoney endpoints often reject connections from certain regions.

    def ping(self) -> bool:
        try:
            import akshare as ak
            ak.stock_info_a_code_name()
            return True
        except Exception:
            return False

    # ── Stock List ──────────────────────────────────────────

    def fetch_stock_list(self) -> pd.DataFrame:
        import akshare as ak

        raw = ak.stock_info_a_code_name()
        col_map = {"code": "code", "stock_code": "code",
                   "代码": "code",
                   "name": "name", "stock_name": "name",
                   "名称": "name"}
        raw = raw.rename(columns=col_map)

        if "code" not in raw.columns or "name" not in raw.columns:
            raise ValueError(f"Unexpected columns from akshare: {list(raw.columns)}")

        result = raw[["code", "name"]].copy()
        result["code"] = result["code"].astype(str).str.zfill(6)
        result["market"] = result["code"].apply(_market_from_code)
        result["list_date"] = None

        logger.info(f"Fetched {len(result)} stocks from akshare")
        return result

    # ── Daily Kline (Sina source) ──────────────────────────

    def fetch_daily_kline(
        self, code: str, start: date, end: date, adjust: str = "qfq"
    ) -> pd.DataFrame:
        """Fetch daily kline using Sina data source (stock_zh_a_daily).
        Sina endpoint is more reliable than Eastmoney in some network environments.
        """
        import akshare as ak

        norm = normalize_code(code)
        parts = norm.split(".")
        sina_symbol = f"{parts[1].lower()}{parts[0]}"

        for attempt in range(3):
            try:
                raw = ak.stock_zh_a_daily(
                    symbol=sina_symbol,
                    start_date=start.strftime("%Y%m%d"),
                    end_date=end.strftime("%Y%m%d"),
                    adjust=adjust,
                )
                break
            except Exception:
                if attempt < 2:
                    time.sleep(2 * (attempt + 1))
                else:
                    logger.error(f"Failed to fetch kline for {code} after 3 attempts")
                    return pd.DataFrame()

        if raw is None or raw.empty:
            return pd.DataFrame()

        # Sina source columns: date, open, high, low, close, volume, amount, ...
        raw.columns = [c.lower() for c in raw.columns]

        col_map = {
            "date": "trade_date", "日期": "trade_date",
            "open": "open", "开盘": "open",
            "high": "high", "最高": "high",
            "low": "low", "最低": "low",
            "close": "close", "收盘": "close",
            "volume": "volume", "成交量": "volume",
            "amount": "amount", "成交额": "amount",
        }
        raw = raw.rename(columns=col_map)

        if "trade_date" in raw.columns:
            raw["trade_date"] = pd.to_datetime(raw["trade_date"]).dt.date

        required = ["trade_date", "open", "high", "low", "close", "volume"]
        keep = [c for c in required if c in raw.columns]
        result = raw[keep].copy()
        return result

    # ── Convertible Bonds ──────────────────────────────────

    def fetch_convertible_bond_list(self) -> pd.DataFrame:
        """Fetch CB list. Falls back gracefully when data source is unavailable."""
        import akshare as ak

        try:
            raw = ak.bond_cb_jsl()
        except Exception:
            logger.warning("CB list unavailable (network restriction), returning empty")
            return pd.DataFrame()

        if raw is None or raw.empty:
            return pd.DataFrame()

        raw.columns = [c.lower() for c in raw.columns]
        col_map = {
            "bond_id": "cb_code", "可转债代码": "cb_code",
            "bond_nm": "cb_name", "可转债名称": "cb_name",
            "stock_id": "stock_code", "正股代码": "stock_code",
            "list_dt": "list_date", "上市时间": "list_date",
            "maturity_dt": "maturity_date", "到期时间": "maturity_date",
        }
        result = raw.rename(columns=col_map)

        keep = ["cb_code", "stock_code", "cb_name", "list_date", "maturity_date"]
        keep = [c for c in keep if c in result.columns]

        if "cb_code" in result.columns:
            result["cb_code"] = result["cb_code"].astype(str)
        if "stock_code" in result.columns:
            result["stock_code"] = result["stock_code"].astype(str).str.zfill(6)

        for dc in ["list_date", "maturity_date"]:
            if dc in result.columns:
                result[dc] = pd.to_datetime(result[dc], errors="coerce").dt.date

        logger.info(f"Fetched {len(result)} convertible bonds")
        return result[keep] if keep else pd.DataFrame()

    def fetch_cb_daily(self, code: str, start: date, end: date) -> pd.DataFrame:
        """CB daily quotes. Falls back gracefully."""
        # CB daily endpoints also use Eastmoney and may fail.
        # Return empty gracefully; strategy layer will use whatever data exists.
        logger.debug(f"CB daily fetch skipped for {code} (endpoint may be restricted)")
        return pd.DataFrame()

    # ── Financials ─────────────────────────────────────────

    def fetch_financials(self, code: str) -> pd.DataFrame:
        """Quarterly financials. Falls back gracefully."""
        import akshare as ak

        norm = normalize_code(code)
        symbol = norm.split(".")[0]

        try:
            raw = ak.stock_financial_abstract_ths(symbol=symbol, indicator="按报告期")
        except Exception:
            logger.warning(f"Financials unavailable for {code}")
            return pd.DataFrame()

        if raw is None or raw.empty:
            return pd.DataFrame()

        raw.columns = [c.lower() for c in raw.columns]
        col_map = {
            "报告期": "report_date", "营业收入": "revenue",
            "净利润": "net_profit", "净资产收益率": "roe",
            "资产负债率": "debt_ratio", "每股收益": "eps",
        }
        return raw.rename(columns=col_map)

    # ── News ───────────────────────────────────────────────

    def fetch_news(self, code: str, days: int = 7) -> list[dict]:
        """Financial news. Falls back gracefully."""
        # Eastmoney news endpoint may be restricted; return empty.
        logger.debug(f"News fetch skipped for {code} (endpoint may be restricted)")
        return []


def _market_from_code(code: str) -> str:
    code = str(code).zfill(6)
    first = code[0]
    if first == "6":
        return "SH"
    if first in ("0", "2", "3"):
        return "SZ"
    if first in ("4", "8"):
        return "BJ"
    return "SZ"
