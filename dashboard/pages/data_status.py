"""Data Status — data freshness, sync logs, database stats."""

import streamlit as st
from datetime import datetime
from data.storage.repository import SyncLogRepository
from data.storage.database import get_session
from data.storage.models import StockInfo, DailyKline, ConvertibleBondInfo, Signal


def render():
    st.title("Data Status")

    # --- Database overview ---
    st.subheader("Database Overview")
    session = get_session()

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Stocks", f"{session.query(StockInfo).count():,}")
    with c2:
        st.metric("Kline Records", f"{session.query(DailyKline).count():,}")
    with c3:
        st.metric("Convertible Bonds", session.query(ConvertibleBondInfo).count())
    with c4:
        st.metric("Signals (Total)", session.query(Signal).count())

    session.close()

    # --- Latest data info ---
    st.subheader("Data Freshness")

    session2 = get_session()
    from data.storage.models import DailyKline as DK
    latest_date = session2.query(DK.trade_date).order_by(
        DK.trade_date.desc()
    ).first()
    session2.close()

    if latest_date:
        latest = latest_date[0]
        days_ago = (datetime.now().date() - latest).days if hasattr(latest, 'days') else "?"
        st.metric("Latest Kline Date", f"{latest} ({days_ago}d ago)")
    else:
        st.warning("No kline data in database. Run data sync first.")

    # --- Sync logs ---
    st.subheader("Recent Sync Logs")
    repo = SyncLogRepository()
    logs = repo.get_recent(10)

    if logs:
        rows = []
        for log in logs:
            status_icon = {
                "SUCCESS": ":white_check_mark:",
                "FAILED": ":x:",
                "RUNNING": ":arrows_counterclockwise:",
            }.get(log.status, ":grey_question:")
            rows.append({
                "Status": status_icon,
                "Task": log.task_name,
                "Started": log.started_at.strftime("%m-%d %H:%M:%S"),
                "Records": log.records_fetched,
                "Duration": _format_duration(log),
            })
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.caption("No sync logs yet.")


def _format_duration(log) -> str:
    if log.completed_at and log.started_at:
        delta = log.completed_at - log.started_at
        seconds = delta.total_seconds()
        if seconds < 60:
            return f"{seconds:.0f}s"
        return f"{seconds/60:.1f}m"
    return "-"
