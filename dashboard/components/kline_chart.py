"""Interactive K-line chart component using Plotly."""

import streamlit as st
from datetime import date, timedelta
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from data.storage.repository import KlineRepository


def render_kline_chart(code: str, days_back: int = 120):
    """Render an interactive candlestick chart with volume and MAs."""
    repo = KlineRepository()
    end = date.today()
    start = end - timedelta(days=days_back * 2)

    df = repo.get_daily(code, start, end)
    if df.empty:
        st.warning("No chart data available for this stock")
        return

    df["trade_date"] = df["trade_date"].apply(
        lambda d: d if hasattr(d, "strftime") else d
    )

    # --- Build figure with volume subplot ---
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True,
        vertical_spacing=0.05,
        row_heights=[0.7, 0.3],
    )

    # Candlesticks (A-share colors: red up, green down)
    fig.add_trace(
        go.Candlestick(
            x=df["trade_date"],
            open=df["open"], high=df["high"],
            low=df["low"], close=df["close"],
            name="Price",
            increasing=dict(line=dict(color="#FF4444"), fillcolor="#FF4444"),
            decreasing=dict(line=dict(color="#00AA00"), fillcolor="#00AA00"),
            showlegend=False,
        ),
        row=1, col=1,
    )

    # Moving averages
    df["ma_20"] = df["close"].rolling(20).mean()
    df["ma_60"] = df["close"].rolling(60).mean()

    fig.add_trace(
        go.Scatter(
            x=df["trade_date"], y=df["ma_20"],
            line=dict(color="#2196F3", width=1.2), name="MA20",
        ),
        row=1, col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=df["trade_date"], y=df["ma_60"],
            line=dict(color="#9C27B0", width=1.2), name="MA60",
        ),
        row=1, col=1,
    )

    # Bollinger Bands (20-period, 2std)
    bb_mid = df["close"].rolling(20).mean()
    bb_std = df["close"].rolling(20).std()
    bb_upper = bb_mid + 2 * bb_std
    bb_lower = bb_mid - 2 * bb_std

    fig.add_trace(
        go.Scatter(
            x=df["trade_date"], y=bb_upper,
            line=dict(color="gray", width=0.5, dash="dash"),
            name="BB Upper", showlegend=False,
        ),
        row=1, col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=df["trade_date"], y=bb_lower,
            line=dict(color="gray", width=0.5, dash="dash"),
            name="BB Lower", showlegend=False,
            fill="tonexty", fillcolor="rgba(128,128,128,0.05)",
        ),
        row=1, col=1,
    )

    # Volume bars (color-coded)
    colors = [
        "#FF4444" if row["close"] >= row["open"] else "#00AA00"
        for _, row in df.iterrows()
    ]
    fig.add_trace(
        go.Bar(
            x=df["trade_date"], y=df["volume"],
            marker_color=colors, name="Volume",
            showlegend=False,
        ),
        row=2, col=1,
    )

    # Layout
    fig.update_layout(
        title=dict(text=code, font=dict(size=14)),
        xaxis_rangeslider_visible=False,
        height=450,
        margin=dict(l=10, r=10, t=35, b=10),
        legend=dict(orientation="h", yanchor="top", y=1.15, xanchor="left", x=0.3),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )

    fig.update_xaxes(gridcolor="rgba(128,128,128,0.1)")
    fig.update_yaxes(title_text="Price", row=1, col=1, gridcolor="rgba(128,128,128,0.1)")
    fig.update_yaxes(title_text="Volume", row=2, col=1, gridcolor="rgba(128,128,128,0.1)")

    st.plotly_chart(fig, use_container_width=True)
