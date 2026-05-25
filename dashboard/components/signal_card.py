"""Signal card component — displays one trading signal with actions."""

import streamlit as st
from datetime import datetime, date, timedelta
from data.storage.repository import SignalRepository
from dashboard.state import mark_confirmed, mark_rejected


def render_signal_card(signal):
    """Display a single signal as a card with chart and confirm/reject buttons."""
    sig_id = signal.id

    with st.container(border=True):
        # --- Header row ---
        col_code, col_dir, col_conf, col_price = st.columns([2, 1, 1, 1])

        with col_code:
            direction_color = "green" if signal.direction == "BUY" else "red"
            st.markdown(
                f"### {signal.name} ({signal.code}) "
                f"<span style='color:{direction_color};font-weight:bold'>{signal.direction}</span>",
                unsafe_allow_html=True,
            )
            st.caption(f"**{signal.strategy_name}** | {signal.asset_type}")

        with col_dir:
            st.metric("Direction", signal.direction)

        with col_conf:
            color = (
                "green" if signal.confidence > 0.7
                else "orange" if signal.confidence > 0.4
                else "red"
            )
            st.markdown(
                f"<div style='text-align:center;font-size:1.8em;color:{color};"
                f"font-weight:bold'>{signal.confidence:.0%}</div>",
                unsafe_allow_html=True,
            )
            st.caption("Confidence", help="0=low, 1=high")

        with col_price:
            st.metric("Price", f"¥{signal.price:.2f}")

        # --- Reasoning ---
        with st.expander("Reasoning", expanded=True):
            st.write(signal.reasoning)

        # --- Chart ---
        with st.expander("Price Chart", expanded=False):
            from dashboard.components.kline_chart import render_kline_chart
            render_kline_chart(signal.code, days_back=120)

        # --- Actions ---
        c1, c2, c3, c4 = st.columns([1, 1, 3, 1])

        # Check if already acted on in this session
        from dashboard.state import init_session_state
        init_session_state()

        is_confirmed = sig_id in st.session_state.confirmed_signals
        is_rejected = sig_id in st.session_state.rejected_signals

        with c1:
            disabled = is_confirmed or is_rejected
            label = ":white_check_mark: Confirmed" if is_confirmed else "Confirm"
            if st.button(label, key=f"confirm_{sig_id}", type="primary", disabled=disabled,
                         use_container_width=True):
                repo = SignalRepository()
                repo.update_status(sig_id, "CONFIRMED")
                mark_confirmed(sig_id)
                st.rerun()

        with c2:
            label_r = ":x: Rejected" if is_rejected else "Reject"
            if st.button(label_r, key=f"reject_{sig_id}", disabled=disabled,
                         use_container_width=True):
                repo = SignalRepository()
                repo.update_status(sig_id, "REJECTED")
                mark_rejected(sig_id)
                st.rerun()

        with c4:
            st.caption(
                f"Generated: {signal.generated_at.strftime('%m-%d %H:%M')}"
                if signal.generated_at else ""
            )
