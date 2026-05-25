"""Backtest Viewer — run and view strategy backtests."""

import streamlit as st
from datetime import date, timedelta
import pandas as pd

from backtesting.engine import BacktestEngine
from backtesting.reporter import build_equity_figure, build_metrics_table
from strategies.registry import get_strategy
from data.storage.repository import KlineRepository


def render():
    st.title("Backtest Viewer")

    # --- Configuration ---
    st.subheader("Backtest Configuration")

    col1, col2, col3 = st.columns(3)
    with col1:
        strategy_name = st.selectbox(
            "Strategy",
            ["ma_cross", "momentum", "bollinger_reversion"],
            help="Select the trading strategy to backtest"
        )
    with col2:
        initial_capital = st.number_input(
            "Initial Capital (¥)",
            min_value=10_000, max_value=10_000_000,
            value=100_000, step=10_000,
        )
    with col3:
        max_positions = st.number_input(
            "Max Positions",
            min_value=1, max_value=50, value=10,
        )

    col_a, col_b = st.columns(2)
    with col_a:
        default_start = date.today() - timedelta(days=180)
        start_date = st.date_input("Start Date", value=default_start)
    with col_b:
        end_date = st.date_input("End Date", value=date.today())

    # Strategy params (optional overrides)
    with st.expander("Strategy Parameters", expanded=False):
        if strategy_name == "ma_cross":
            fast = st.slider("Fast MA", 3, 50, 20)
            slow = st.slider("Slow MA", 10, 120, 60)
            params = {"fast": fast, "slow": slow}
        elif strategy_name == "momentum":
            lookback = st.slider("Lookback Days", 5, 60, 20)
            top_n = st.slider("Top N Stocks", 5, 50, 20)
            params = {"lookback": lookback, "top_n": top_n}
        elif strategy_name == "bollinger_reversion":
            period = st.slider("BB Period", 5, 50, 20)
            std_mult = st.slider("BB Std Multiplier", 1.0, 4.0, 2.0, 0.5)
            params = {"period": period, "std_mult": std_mult}
        else:
            params = {}

    # Risk params
    with st.expander("Risk Parameters", expanded=False):
        col_r1, col_r2 = st.columns(2)
        with col_r1:
            stop_loss = st.slider("Stop Loss %", -30.0, -2.0, -8.0, 1.0) / 100
            take_profit = st.slider("Take Profit %", 5.0, 50.0, 20.0, 1.0) / 100
        with col_r2:
            max_position_pct = st.slider("Max Position %", 5.0, 50.0, 20.0, 5.0) / 100
            sizing_method = st.selectbox("Sizing Method", ["equal_weight", "fixed_fraction", "kelly"])

    # --- Run button ---
    if not st.button("Run Backtest", type="primary", use_container_width=True):
        st.info("Configure parameters above and click 'Run Backtest'.")
        return

    # --- Run backtest ---
    with st.spinner(f"Running backtest for {strategy_name}..."):
        try:
            from risk.manager import RiskManager, RiskLimits, PositionSizer
            limits = RiskLimits(
                max_positions=max_positions,
                max_position_pct=max_position_pct,
                stop_loss_pct=stop_loss,
                take_profit_pct=take_profit,
            )
            sizer = PositionSizer(sizing_method)
            risk_mgr = RiskManager(limits=limits, sizer=sizer)

            strategy = get_strategy(strategy_name, params)
            engine = BacktestEngine(
                strategy=strategy,
                initial_capital=initial_capital,
                start_date=start_date,
                end_date=end_date,
                risk_manager=risk_mgr,
            )
            equity_curve = engine.run()
            metrics = engine.get_metrics()
        except Exception as e:
            st.error(f"Backtest failed: {e}")
            return

    if equity_curve.empty:
        st.warning(
            "No data for the selected period. "
            "Try a different date range or sync more data first."
        )
        return

    # --- Results ---
    st.divider()
    st.subheader("Performance Metrics")

    # Metrics grid
    cols = st.columns(6)
    display_metrics = [
        ("Total Return", f"{metrics['total_return']:.2f}%"),
        ("Annual Return", f"{metrics['annual_return']:.2f}%"),
        ("Sharpe Ratio", f"{metrics['sharpe_ratio']:.2f}"),
        ("Max Drawdown", f"{metrics['max_drawdown']:.2f}%"),
        ("Win Rate", f"{metrics['win_rate']:.2f}%"),
        ("Profit Factor", f"{metrics['profit_factor']:.2f}"),
    ]
    for col, (name, value) in zip(cols, display_metrics):
        col.metric(name, value)

    # Detailed metrics
    with st.expander("All Metrics", expanded=False):
        st.dataframe(build_metrics_table(metrics), use_container_width=True, hide_index=True)

    # Equity curve
    st.subheader("Equity Curve")
    fig = build_equity_figure(equity_curve, strategy_name)
    st.plotly_chart(fig, use_container_width=True)

    # Trade summary
    st.subheader("Summary")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Trading Days", len(equity_curve))
    c2.metric("Total Trades", engine.portfolio.trade_count)
    c3.metric("Commission", f"¥{engine.portfolio.total_commission:,.2f}")
    c4.metric("Stamp Tax", f"¥{engine.portfolio.total_stamp_tax:,.2f}")

    final = equity_curve["total_value"].iloc[-1]
    pnl = final - initial_capital
    st.metric(
        "Final Portfolio Value",
        f"¥{final:,.2f}",
        delta=f"¥{pnl:,.2f} ({pnl/initial_capital*100:.2f}%)",
    )
