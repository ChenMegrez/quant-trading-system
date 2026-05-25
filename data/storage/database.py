"""Database connection and initialization."""

import logging
from pathlib import Path
from sqlalchemy import create_engine, Engine
from sqlalchemy.orm import sessionmaker, Session

logger = logging.getLogger(__name__)

_engine: Engine | None = None
_SessionFactory: sessionmaker | None = None


def get_engine(db_path: str = "data_cache/quant.db") -> Engine:
    global _engine
    if _engine is None:
        db_file = Path(db_path)
        db_file.parent.mkdir(parents=True, exist_ok=True)
        connection_string = f"sqlite:///{db_path}"
        _engine = create_engine(
            connection_string,
            echo=False,
            future=True,
        )
        logger.info(f"Database engine created: {db_path}")
    return _engine


def get_session_factory(db_path: str = "data_cache/quant.db") -> sessionmaker:
    global _SessionFactory
    if _SessionFactory is None:
        engine = get_engine(db_path)
        _SessionFactory = sessionmaker(bind=engine)
    return _SessionFactory


def get_session(db_path: str = "data_cache/quant.db") -> Session:
    return get_session_factory(db_path)()


def init_db(db_path: str = "data_cache/quant.db") -> None:
    """Create all tables if they don't exist."""
    from data.storage.models import Base
    engine = get_engine(db_path)
    Base.metadata.create_all(engine)
    logger.info("Database tables created/verified")


def reset_db(db_path: str = "data_cache/quant.db") -> None:
    """Drop all tables and recreate. Destructive — use with care."""
    from data.storage.models import Base
    engine = get_engine(db_path)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    logger.warning("Database reset — all tables dropped and recreated")
