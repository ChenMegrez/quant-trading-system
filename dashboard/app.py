"""Quant Trading Signal Board — Streamlit entry point with scheduler."""

import sys
from pathlib import Path

# Ensure project root is on sys.path regardless of launch directory
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st
from datetime import date, datetime
from utils.logging_config import setup_logging
from data.storage.repository import SignalRepository, SyncLogRepository

setup_logging("INFO")

st.set_page_config(
    page_title="Quant Trading Signal Board",
    page_icon=":chart:",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _init_scheduler():
    """Lazy-init the scheduler singleton in session state."""
    if "scheduler" not in st.session_state:
        from data.scheduler import QuantScheduler
        st.session_state.scheduler = QuantScheduler()
    return st.session_state.scheduler


def main():
    st.sidebar.title("Quant Trading System")
    scheduler = _init_scheduler()

    # Data freshness
    signal_repo = SignalRepository()
    sync_repo = SyncLogRepository()

    pending_count = len(signal_repo.get_pending())
    logs = sync_repo.get_recent(5)
    latest_sync = logs[0].started_at.strftime("%m-%d %H:%M") if logs else "Never"

    st.sidebar.metric("Data updated", latest_sync)
    st.sidebar.metric("Pending Signals", pending_count)

    # Scheduler status
    status_color = "green" if scheduler.is_running else "red"
    status_text = "Running" if scheduler.is_running else "Stopped"
    st.sidebar.markdown(f"**Scheduler:** :{status_color}[{status_text}]")

    # Navigation
    page = st.sidebar.radio(
        "Navigation",
        ["Signal Board", "Strategy Monitor", "Backtest Viewer", "Data Status"],
    )

    st.sidebar.divider()

    # Scheduler controls
    st.sidebar.subheader("Automation")
    col_a, col_b = st.sidebar.columns(2)

    if not scheduler.is_running:
        with col_a:
            if st.button("Start Scheduler", use_container_width=True, type="primary"):
                scheduler.configure()
                scheduler.start()
                st.rerun()
    else:
        with col_a:
            if st.button("Stop Scheduler", use_container_width=True):
                scheduler.stop()
                st.rerun()

    with col_b:
        if st.button("Sync Now", use_container_width=True):
            with st.spinner("Syncing data..."):
                result = scheduler.run_now("sync")
                st.sidebar.success(f"Sync: {result.get('status', '?')}")

    if st.sidebar.button("Run Signal Scan Now", use_container_width=True):
        with st.spinner("Running strategies..."):
            result = scheduler.run_now("signals")
            st.rerun()

    # Show next run times if running
    if scheduler.is_running:
        jobs = scheduler.get_jobs_status()
        if jobs:
            with st.sidebar.expander("Scheduled Jobs"):
                for j in jobs:
                    next_run = j["next_run"][:16] if j["next_run"] != "-" else "-"
                    st.caption(f"**{j['name']}**: {next_run}")

    st.sidebar.divider()
    st.sidebar.caption("Quant Trading System v1.0")

    # Route pages
    if page == "Signal Board":
        from dashboard.pages.signal_board import render
    elif page == "Strategy Monitor":
        from dashboard.pages.strategy_monitor import render
    elif page == "Backtest Viewer":
        from dashboard.pages.backtest_viewer import render
    elif page == "Data Status":
        from dashboard.pages.data_status import render

    render()


if __name__ == "__main__":
    main()
