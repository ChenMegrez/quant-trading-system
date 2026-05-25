"""SQLAlchemy ORM models for the quant trading system."""

from sqlalchemy import (
    Column, String, Float, Integer, Date, DateTime, Index, UniqueConstraint, Text,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class StockInfo(Base):
    __tablename__ = "stock_info"

    code = Column(String(20), primary_key=True)
    name = Column(String(50))
    market = Column(String(10))
    list_date = Column(Date, nullable=True)
    is_st = Column(Integer, default=0)


class DailyKline(Base):
    __tablename__ = "daily_kline"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(20), index=True)
    trade_date = Column(Date, index=True)
    open = Column(Float)
    high = Column(Float)
    low = Column(Float)
    close = Column(Float)
    volume = Column(Float)
    amount = Column(Float, nullable=True)

    __table_args__ = (
        UniqueConstraint("code", "trade_date", name="uq_code_date"),
        Index("ix_code_date", "code", "trade_date"),
    )


class ConvertibleBondInfo(Base):
    __tablename__ = "cb_info"

    cb_code = Column(String(20), primary_key=True)
    stock_code = Column(String(20), index=True)
    cb_name = Column(String(100))
    list_date = Column(Date, nullable=True)
    maturity_date = Column(Date, nullable=True)


class CbDailyQuote(Base):
    __tablename__ = "cb_daily"

    id = Column(Integer, primary_key=True, autoincrement=True)
    cb_code = Column(String(20), index=True)
    trade_date = Column(Date, index=True)
    close = Column(Float, nullable=True)
    premium_rate = Column(Float, nullable=True)
    conversion_value = Column(Float, nullable=True)
    conversion_price = Column(Float, nullable=True)
    volume = Column(Float, nullable=True)

    __table_args__ = (
        UniqueConstraint("cb_code", "trade_date", name="uq_cb_date"),
    )


class Signal(Base):
    __tablename__ = "signal"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(20), index=True)
    name = Column(String(50))
    asset_type = Column(String(20))
    direction = Column(String(10))
    strategy_name = Column(String(50))
    confidence = Column(Float)
    price = Column(Float)
    reasoning = Column(String(1000))
    generated_at = Column(DateTime)
    status = Column(String(20), default="PENDING")
    confirmed_at = Column(DateTime, nullable=True)


class SyncLog(Base):
    __tablename__ = "sync_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_name = Column(String(50))
    started_at = Column(DateTime)
    completed_at = Column(DateTime, nullable=True)
    records_fetched = Column(Integer, default=0)
    status = Column(String(20))
    error_message = Column(Text, nullable=True)
