"""Repository pattern for typed data access."""

import logging
from datetime import date, datetime, timedelta
from typing import Sequence

import pandas as pd
from sqlalchemy import and_

from data.storage.database import get_session
from data.storage.models import (
    StockInfo, DailyKline, ConvertibleBondInfo, CbDailyQuote, Signal, SyncLog,
)

logger = logging.getLogger(__name__)


class StockInfoRepository:
    def save_all(self, records: list[dict]) -> int:
        session = get_session()
        count = 0
        try:
            for r in records:
                existing = session.get(StockInfo, r["code"])
                if existing:
                    for k, v in r.items():
                        setattr(existing, k, v)
                else:
                    session.add(StockInfo(**r))
                    count += 1
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        return count

    def get_all(self) -> pd.DataFrame:
        session = get_session()
        try:
            rows = session.query(StockInfo).all()
            if not rows:
                return pd.DataFrame()
            return pd.DataFrame([{
                "code": r.code, "name": r.name,
                "market": r.market, "list_date": r.list_date,
                "is_st": r.is_st,
            } for r in rows])
        finally:
            session.close()

    def get_codes(self) -> list[str]:
        session = get_session()
        try:
            return [r[0] for r in session.query(StockInfo.code).all()]
        finally:
            session.close()


class KlineRepository:
    def upsert_daily(self, records: list[dict]) -> int:
        session = get_session()
        count = 0
        try:
            for r in records:
                existing = session.query(DailyKline).filter(
                    and_(
                        DailyKline.code == r["code"],
                        DailyKline.trade_date == r["trade_date"],
                    )
                ).first()
                if existing:
                    for k, v in r.items():
                        if k not in ("code", "trade_date"):
                            setattr(existing, k, v)
                else:
                    session.add(DailyKline(**{
                        k: v for k, v in r.items()
                        if k in DailyKline.__table__.columns.keys()
                    }))
                    count += 1
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        return count

    def get_daily(
        self, code: str, start: date, end: date
    ) -> pd.DataFrame:
        session = get_session()
        try:
            rows = session.query(DailyKline).filter(
                and_(
                    DailyKline.code == code,
                    DailyKline.trade_date >= start,
                    DailyKline.trade_date <= end,
                )
            ).order_by(DailyKline.trade_date).all()

            if not rows:
                return pd.DataFrame()
            return pd.DataFrame([{
                "trade_date": r.trade_date,
                "open": r.open, "high": r.high,
                "low": r.low, "close": r.close,
                "volume": r.volume, "amount": r.amount,
            } for r in rows])
        finally:
            session.close()

    def get_batch_latest(
        self, codes: list[str], trade_date: date
    ) -> pd.DataFrame:
        """Return one OHLCV row per code for the given date."""
        session = get_session()
        try:
            rows = session.query(DailyKline).filter(
                and_(
                    DailyKline.code.in_(codes),
                    DailyKline.trade_date == trade_date,
                )
            ).all()
            if not rows:
                return pd.DataFrame()
            return pd.DataFrame([{
                "code": r.code, "trade_date": r.trade_date,
                "open": r.open, "high": r.high,
                "low": r.low, "close": r.close,
                "volume": r.volume, "amount": r.amount,
            } for r in rows])
        finally:
            session.close()

    def latest_trade_date(self) -> date | None:
        session = get_session()
        try:
            row = session.query(DailyKline.trade_date).order_by(
                DailyKline.trade_date.desc()
            ).first()
            return row[0] if row else None
        finally:
            session.close()


class ConvertibleBondRepository:
    def save_cb_info(self, records: list[dict]) -> int:
        session = get_session()
        count = 0
        try:
            for r in records:
                existing = session.get(ConvertibleBondInfo, r["cb_code"])
                if existing:
                    for k, v in r.items():
                        setattr(existing, k, v)
                else:
                    session.add(ConvertibleBondInfo(**r))
                    count += 1
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        return count

    def upsert_cb_daily(self, records: list[dict]) -> int:
        session = get_session()
        count = 0
        try:
            for r in records:
                existing = session.query(CbDailyQuote).filter(
                    and_(
                        CbDailyQuote.cb_code == r["cb_code"],
                        CbDailyQuote.trade_date == r["trade_date"],
                    )
                ).first()
                if existing:
                    for k, v in r.items():
                        if k not in ("cb_code", "trade_date"):
                            setattr(existing, k, v)
                else:
                    session.add(CbDailyQuote(**{
                        k: v for k, v in r.items()
                        if k in CbDailyQuote.__table__.columns.keys()
                    }))
                    count += 1
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        return count

    def get_cb_list(self) -> pd.DataFrame:
        session = get_session()
        try:
            rows = session.query(ConvertibleBondInfo).all()
            if not rows:
                return pd.DataFrame()
            return pd.DataFrame([{
                "cb_code": r.cb_code, "stock_code": r.stock_code,
                "cb_name": r.cb_name,
                "list_date": r.list_date, "maturity_date": r.maturity_date,
            } for r in rows])
        finally:
            session.close()

    def get_cb_daily(
        self, cb_code: str, start: date, end: date
    ) -> pd.DataFrame:
        session = get_session()
        try:
            rows = session.query(CbDailyQuote).filter(
                and_(
                    CbDailyQuote.cb_code == cb_code,
                    CbDailyQuote.trade_date >= start,
                    CbDailyQuote.trade_date <= end,
                )
            ).order_by(CbDailyQuote.trade_date).all()
            if not rows:
                return pd.DataFrame()
            return pd.DataFrame([{
                "trade_date": r.trade_date,
                "cb_code": r.cb_code,
                "close": r.close,
                "premium_rate": r.premium_rate,
                "conversion_value": r.conversion_value,
                "conversion_price": r.conversion_price,
                "volume": r.volume,
            } for r in rows])
        finally:
            session.close()

    def get_all_cb_latest(self) -> pd.DataFrame:
        """Return the latest quote for all CBs from DB."""
        session = get_session()
        try:
            # subquery approach for SQLite
            from sqlalchemy import func as F
            subq = session.query(
                CbDailyQuote.cb_code,
                F.max(CbDailyQuote.trade_date).label("max_date")
            ).group_by(CbDailyQuote.cb_code).subquery()

            rows = session.query(CbDailyQuote).join(
                subq, and_(
                    CbDailyQuote.cb_code == subq.c.cb_code,
                    CbDailyQuote.trade_date == subq.c.max_date,
                )
            ).all()

            if not rows:
                return pd.DataFrame()
            return pd.DataFrame([{
                "cb_code": r.cb_code,
                "trade_date": r.trade_date,
                "close": r.close,
                "premium_rate": r.premium_rate,
                "conversion_value": r.conversion_value,
                "conversion_price": r.conversion_price,
            } for r in rows])
        finally:
            session.close()


class SignalRepository:
    def save(self, signals: list[Signal]) -> int:
        session = get_session()
        count = 0
        try:
            for s in signals:
                session.add(s)
                count += 1
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        return count

    def get_pending(self) -> list[Signal]:
        session = get_session()
        try:
            return session.query(Signal).filter(
                Signal.status == "PENDING"
            ).order_by(Signal.confidence.desc()).all()
        finally:
            session.close()

    def get_by_status(self, status: str, limit: int = 100) -> list[Signal]:
        session = get_session()
        try:
            return session.query(Signal).filter(
                Signal.status == status
            ).order_by(Signal.generated_at.desc()).limit(limit).all()
        finally:
            session.close()

    def update_status(self, signal_id: int, status: str) -> None:
        session = get_session()
        try:
            signal = session.get(Signal, signal_id)
            if signal:
                signal.status = status
                if status in ("CONFIRMED", "REJECTED"):
                    signal.confirmed_at = datetime.now()
                session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def confirm_all_pending(self) -> int:
        session = get_session()
        try:
            count = session.query(Signal).filter(
                Signal.status == "PENDING"
            ).update({
                "status": "CONFIRMED",
                "confirmed_at": datetime.now(),
            })
            session.commit()
            return count
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def expire_old_pending(self, days: int = 3) -> int:
        cutoff = datetime.now() - timedelta(days=days)
        session = get_session()
        try:
            count = session.query(Signal).filter(
                Signal.status == "PENDING",
                Signal.generated_at < cutoff,
            ).update({"status": "EXPIRED"})
            session.commit()
            return count
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


class SyncLogRepository:
    def create(self, task_name: str) -> int:
        session = get_session()
        log = SyncLog(
            task_name=task_name,
            started_at=datetime.now(),
            status="RUNNING",
        )
        try:
            session.add(log)
            session.commit()
            return log.id
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def complete(self, log_id: int, records: int = 0) -> None:
        session = get_session()
        try:
            log = session.get(SyncLog, log_id)
            if log:
                log.completed_at = datetime.now()
                log.records_fetched = records
                log.status = "SUCCESS"
                session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def fail(self, log_id: int, error: str) -> None:
        session = get_session()
        try:
            log = session.get(SyncLog, log_id)
            if log:
                log.completed_at = datetime.now()
                log.status = "FAILED"
                log.error_message = error[:500]
                session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_recent(self, limit: int = 10) -> list[SyncLog]:
        session = get_session()
        try:
            return session.query(SyncLog).order_by(
                SyncLog.started_at.desc()
            ).limit(limit).all()
        finally:
            session.close()
