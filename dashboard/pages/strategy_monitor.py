"""Strategy Monitor — per-strategy performance overview."""

import streamlit as st
from data.storage.repository import SignalRepository
from collections import Counter


def render():
    st.title("Strategy Monitor")

    repo = SignalRepository()
    confirmed = repo.get_by_status("CONFIRMED", 200)
    rejected = repo.get_by_status("REJECTED", 50)

    all_signals = confirmed + rejected

    if not all_signals:
        st.info("No signal history yet. Confirm or reject signals on the Signal Board first.")
        return

    # --- Strategy breakdown ---
    st.subheader("Strategy Performance")

    strategies = sorted(set(s.strategy_name for s in all_signals))
    rows = []
    for strategy_name in strategies:
        strat_signals = [s for s in all_signals if s.strategy_name == strategy_name]
        confirmed_count = sum(1 for s in strat_signals if s.status == "CONFIRMED")
        rejected_count = sum(1 for s in strat_signals if s.status == "REJECTED")
        total = len(strat_signals)
        confirm_rate = confirmed_count / total if total else 0
        avg_conf = sum(s.confidence for s in strat_signals) / total if total else 0

        buy_signals = [s for s in strat_signals if s.direction == "BUY"]
        sell_signals = [s for s in strat_signals if s.direction == "SELL"]

        rows.append({
            "Strategy": strategy_name,
            "Total Signals": total,
            "Confirmed": confirmed_count,
            "Rejected": rejected_count,
            "Confirm Rate": f"{confirm_rate:.0%}",
            "Avg Confidence": f"{avg_conf:.2f}",
            "Buy/Sell": f"{len(buy_signals)}/{len(sell_signals)}",
        })

    st.dataframe(rows, use_container_width=True, hide_index=True)

    # --- Direction breakdown ---
    st.subheader("Signal Direction")

    buy_count = sum(1 for s in all_signals if s.direction == "BUY")
    sell_count = len(all_signals) - buy_count

    c1, c2 = st.columns(2)
    with c1:
        st.metric("Total Buy Signals", buy_count)
    with c2:
        st.metric("Total Sell Signals", sell_count)

    # --- Asset type breakdown ---
    st.subheader("Asset Distribution")
    asset_counter = Counter(s.asset_type for s in all_signals)
    for asset, count in asset_counter.most_common():
        st.metric(f"{asset}", count)

    # --- Recent confirmed signals ---
    st.subheader("Recently Confirmed")
    if confirmed:
        recent = sorted(confirmed, key=lambda s: s.confirmed_at or "", reverse=True)[:20]
        rows = [{
            "Date": (s.confirmed_at.strftime("%m-%d %H:%M") if s.confirmed_at else "-"),
            "Code": s.code,
            "Name": s.name,
            "Direction": s.direction,
            "Strategy": s.strategy_name,
            "Confidence": f"{s.confidence:.0%}",
        } for s in recent]
        st.dataframe(rows, use_container_width=True, hide_index=True)
