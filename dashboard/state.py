"""Streamlit session state management."""

import streamlit as st


def init_session_state():
    defaults = {
        "confirmed_signals": [],
        "rejected_signals": [],
        "show_all": False,
        "selected_strategy": "All",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def mark_confirmed(signal_id: int):
    if signal_id not in st.session_state.confirmed_signals:
        st.session_state.confirmed_signals.append(signal_id)


def mark_rejected(signal_id: int):
    if signal_id not in st.session_state.rejected_signals:
        st.session_state.rejected_signals.append(signal_id)
