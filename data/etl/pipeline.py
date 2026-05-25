"""ETL Pipeline — orchestrates fetch, clean, normalize, and store."""

import logging
from datetime import date, timedelta
import pandas as pd

from data.fetcher.registry import get_fetcher
from data.storage.database import init_db
from data.storage.repository import (
    StockInfoRepository, KlineRepository,
    ConvertibleBondRepository, SyncLogRepository,
)
from data.etl.cleaner import DataCleaner
from data.etl.normalizer import DataNormalizer
from utils.code_utils import normalize_code

logger = logging.getLogger(__name__)


class ETLPipeline:
    """Orchestrates the data ingestion pipeline: fetch -> clean -> normalize -> store."""

    def __init__(self, fetcher_name: str = "akshare"):
        self.fetcher = get_fetcher(fetcher_name)
        self.cleaner = DataCleaner()
        self.normalizer = DataNormalizer()
        self.stock_repo = StockInfoRepository()
        self.kline_repo = KlineRepository()
        self.cb_repo = ConvertibleBondRepository()
        self.sync_log_repo = SyncLogRepository()

    def sync_stock_list(self) -> int:
        """Fetch full stock list and store in DB."""
        log = self.sync_log_repo.create("sync_stock_list")
        try:
            df = self.fetcher.fetch_stock_list()
            if df.empty:
                self.sync_log_repo.complete(log, 0)
                return 0

            df = self.cleaner.filter_st(df)
            # Normalize codes to XXXXXX.MARKET format (match kline code format)
            df["code"] = df["code"].apply(normalize_code)
            records = df.to_dict(orient="records")
            count = self.stock_repo.save_all(records)
            self.sync_log_repo.complete(log, count)
            logger.info(f"Stock list synced: {count} stocks")
            return count
        except Exception as e:
            self.sync_log_repo.fail(log, str(e))
            logger.error(f"Stock list sync failed: {e}")
            raise

    def sync_daily_kline(
        self,
        codes: list[str] | None = None,
        days_back: int = 10,
        max_codes: int = 0,
        batch_size: int = 50,
        batch_delay: float = 2.0,
    ) -> int:
        """Sync daily kline for stocks. Supports batching to avoid API rate limits.

        Args:
            codes: List of stock codes. None = all stocks in DB.
            days_back: Days of history to fetch.
            max_codes: Max number of stocks to sync. 0 = no limit.
            batch_size: Stocks per batch.
            batch_delay: Seconds to sleep between batches.
        """
        import time
        log = self.sync_log_repo.create("sync_daily_kline")
        try:
            if codes is None:
                codes = self.stock_repo.get_codes()

            if max_codes and max_codes > 0:
                codes = codes[:max_codes]

            if not codes:
                logger.warning("No stock codes; run sync_stock_list first")
                self.sync_log_repo.complete(log, 0)
                return 0

            # Determine date range
            latest_db = self.kline_repo.latest_trade_date()
            if latest_db:
                start = latest_db + timedelta(days=1)
            else:
                start = date.today() - timedelta(days=days_back * 3)
            end = date.today()

            if start > end:
                logger.info("Kline data already up to date")
                self.sync_log_repo.complete(log, 0)
                return 0

            total_records = 0
            request_delay = batch_delay / batch_size if batch_size > 0 else 0.1
            for i, code in enumerate(codes):
                if request_delay > 0 and i > 0:
                    time.sleep(request_delay)
                try:
                    df = self.fetcher.fetch_daily_kline(code, start, end)
                    if df.empty:
                        continue

                    df = self.normalizer.normalize_daily_kline(df)
                    df = self.cleaner.clean_kline(df)

                    records = df.to_dict(orient="records")
                    for r in records:
                        r["code"] = normalize_code(code)

                    count = self.kline_repo.upsert_daily(records)
                    total_records += count
                except Exception:
                    logger.warning(f"Failed to sync kline for {code}", exc_info=True)
                    continue

                # Batch delay to avoid rate limiting
                if batch_size > 0 and (i + 1) % batch_size == 0:
                    remaining = len(codes) - i - 1
                    logger.info(f"Kline batch {i+1}/{len(codes)} done, {total_records} records. {batch_delay}s delay... ({remaining} remaining)")
                    time.sleep(batch_delay)

            self.sync_log_repo.complete(log, total_records)
            logger.info(f"Daily kline synced: {total_records} records across {len(codes)} codes, {start} -> {end}")
            return total_records
        except Exception as e:
            self.sync_log_repo.fail(log, str(e))
            logger.error(f"Kline sync failed: {e}")
            raise

    def sync_convertible_bonds(self) -> int:
        """Sync convertible bond info and daily quotes."""
        log = self.sync_log_repo.create("sync_convertible_bonds")
        try:
            df = self.fetcher.fetch_convertible_bond_list()
            if df.empty:
                self.sync_log_repo.complete(log, 0)
                return 0

            # Filter records to only include valid CB model fields
            valid_cols = {"cb_code", "stock_code", "cb_name", "list_date", "maturity_date"}
            records = []
            for _, row in df.iterrows():
                r = {c: row[c] for c in valid_cols & set(df.columns)}
                r["cb_code"] = str(r.get("cb_code", ""))
                if r["cb_code"]:
                    records.append(r)

            count = self.cb_repo.save_cb_info(records) if records else 0

            self.sync_log_repo.complete(log, count + 0)
            logger.info(f"CB synced: {count} bonds")
            return count
        except Exception as e:
            self.sync_log_repo.fail(log, str(e))
            logger.error(f"CB sync failed: {e}")
            raise

    def full_sync(self, max_stock_klines: int = 200) -> dict[str, int]:
        """Run all sync tasks in order. Initial data population.
        Limits kline sync to max_stock_klines to avoid long initial load.
        """
        logger.info("=== Starting full sync ===")
        init_db()

        stocks = self.sync_stock_list()
        klines = self.sync_daily_kline(
            days_back=60,
            max_codes=max_stock_klines,
            batch_size=50,
            batch_delay=2.0,
        )
        cbs = self.sync_convertible_bonds()

        results = {
            "stocks": stocks,
            "kline_records": klines,
            "cb_records": cbs,
        }
        logger.info(f"=== Full sync complete: {results} ===")
        return results

    def incremental_sync(self) -> dict[str, int]:
        """Sync only new data since last run."""
        logger.info("=== Starting incremental sync ===")

        # Refresh stock list if needed (once a week)
        stocks = self.sync_stock_list()
        klines = self.sync_daily_kline(days_back=5)
        cbs = self.sync_convertible_bonds()

        results = {
            "stocks": stocks,
            "kline_records": klines,
            "cb_records": cbs,
        }
        logger.info(f"=== Incremental sync complete: {results} ===")
        return results


if __name__ == "__main__":
    import sys
    from utils.logging_config import setup_logging
    setup_logging("INFO")

    pipeline = ETLPipeline()

    if "--full-sync" in sys.argv:
        pipeline.full_sync()
    elif "--incremental" in sys.argv:
        pipeline.incremental_sync()
    else:
        print("Usage: python -m data.etl.pipeline [--full-sync | --incremental]")
        sys.exit(1)
