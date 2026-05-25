"""Signal Board — the core review & confirm page."""

import streamlit as st
from datetime import datetime
from data.storage.repository import SignalRepository
from dashboard.components.signal_card import render_signal_card


def render():
    st.title("Trading Signal Board")
    st.caption(
        "Signals are generated after market data sync. "
        "Review each signal, check charts, and confirm or reject before trading."
    )

    repo = SignalRepository()
    pending = repo.get_pending()

    if not pending:
        st.success("No pending signals. Click 'Run Signal Scan Now' in the sidebar to generate signals.")
        _show_recent_history()
        return

    # --- Filters ---
    col1, col2, col3 = st.columns(3)
    with col1:
        asset_types = sorted(set(s.asset_type for s in pending))
        asset_filter = st.multiselect("Asset Type", asset_types, default=asset_types)
    with col2:
        strategy_names = sorted(set(s.strategy_name for s in pending))
        strategy_filter = st.multiselect("Strategy", strategy_names, default=[])
    with col3:
        min_confidence = st.slider("Min Confidence", 0.0, 1.0, 0.0, 0.05)

    # --- Filter ---
    filtered = [
        s for s in pending
        if s.asset_type in asset_filter
        and (not strategy_filter or s.strategy_name in strategy_filter)
        and s.confidence >= min_confidence
    ]

    # --- Stats row ---
    buy_count = sum(1 for s in filtered if s.direction == "BUY")
    sell_count = len(filtered) - buy_count
    avg_conf = sum(s.confidence for s in filtered) / len(filtered) if filtered else 0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Filtered Signals", len(filtered))
    m2.metric("Buy Signals", buy_count, delta_color="off")
    m3.metric("Sell Signals", sell_count, delta_color="off")
    m4.metric("Avg Confidence", f"{avg_conf:.0%}")

    st.divider()

    # --- Signal cards ---
    st.subheader(f"Signals ({len(filtered)} pending)")

    for signal in filtered:
        render_signal_card(signal)

    # --- Bulk actions ---
    if filtered:
        st.divider()
        c1, c2, _ = st.columns([1, 1, 4])
        with c1:
            if st.button("Confirm All Filtered", type="primary", use_container_width=True):
                repo.confirm_all_pending()
                st.rerun()
        with c2:
            if st.button("Expire Old (>3d)", use_container_width=True):
                expired = repo.expire_old_pending(3)
                st.success(f"Expired {expired} old signals")
                st.rerun()

    # --- Recent history ---
    st.divider()
    _show_recent_history()


def _show_recent_history():
    st.subheader("Recent Signal History")
    repo = SignalRepository()
    recent = repo.get_by_status("CONFIRMED", 10) + repo.get_by_status("REJECTED", 5)
    if not recent:
        st.caption("No signal history yet.")
        return

    rows = []
    for s in sorted(recent, key=lambda x: x.confirmed_at or datetime.min, reverse=True):
        status_icon = ":white_check_mark:" if s.status == "CONFIRMED" else ":x:"
        rows.append({
            "Status": status_icon,
            "Code": s.code,
            "Name": s.name,
            "Direction": s.direction,
            "Strategy": s.strategy_name,
            "Confidence": f"{s.confidence:.0%}",
            "Price": f"{s.price:.2f}",
            "Confirmed": s.confirmed_at.strftime("%m-%d %H:%M") if s.confirmed_at else "-",
        })

    st.dataframe(rows, use_container_width=True, hide_index=True)
