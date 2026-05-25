"""Backtest report generation — text and chart outputs."""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def build_equity_figure(
    equity_curve: pd.DataFrame,
    strategy_name: str = "",
    benchmark_curve: pd.DataFrame | None = None,
) -> go.Figure:
    """Build an interactive equity curve chart with drawdown subplot."""

    if equity_curve.empty:
        fig = go.Figure()
        fig.add_annotation(text="No data", xref="paper", yref="paper", x=0.5, y=0.5)
        return fig

    df = equity_curve.copy()
    df = df.sort_values("date")

    # Normalize to starting value
    initial = df["total_value"].iloc[0]
    df["equity_norm"] = df["total_value"] / initial * 100

    # Drawdown
    cummax = df["equity_norm"].cummax()
    df["drawdown"] = (df["equity_norm"] - cummax) / cummax * 100

    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True,
        vertical_spacing=0.08,
        row_heights=[0.65, 0.35],
    )

    # Equity curve
    fig.add_trace(
        go.Scatter(
            x=df["date"], y=df["equity_norm"],
            mode="lines",
            line=dict(color="#2196F3", width=2),
            name=f"{strategy_name} (start=100)",
        ),
        row=1, col=1,
    )

    # Benchmark line (100)
    fig.add_hline(y=100, line_dash="dash", line_color="gray", opacity=0.5, row=1)

    # Benchmark curve if provided
    if benchmark_curve is not None and not benchmark_curve.empty:
        bench = benchmark_curve.copy()
        bench = bench.sort_values("date")
        bench_init = bench["total_value"].iloc[0]
        bench["bench_norm"] = bench["total_value"] / bench_init * 100
        fig.add_trace(
            go.Scatter(
                x=bench["date"], y=bench["bench_norm"],
                mode="lines",
                line=dict(color="gray", width=1.5, dash="dot"),
                name="Buy & Hold",
            ),
            row=1, col=1,
        )

    # Drawdown
    fig.add_trace(
        go.Scatter(
            x=df["date"], y=df["drawdown"],
            mode="lines",
            fill="tozeroy",
            line=dict(color="#FF5252", width=1),
            fillcolor="rgba(255,82,82,0.15)",
            name="Drawdown %",
        ),
        row=2, col=1,
    )

    # Layout
    fig.update_layout(
        title=dict(text=f"Backtest — {strategy_name}", font=dict(size=16)),
        height=550,
        margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", yanchor="top", y=1.12, xanchor="left", x=0),
        hovermode="x unified",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )

    fig.update_yaxes(title_text="Equity (base=100)", row=1, col=1,
                     gridcolor="rgba(128,128,128,0.1)")
    fig.update_yaxes(title_text="Drawdown %", row=2, col=1,
                     gridcolor="rgba(128,128,128,0.1)")
    fig.update_xaxes(gridcolor="rgba(128,128,128,0.1)")

    return fig


def build_metrics_table(metrics: dict) -> pd.DataFrame:
    """Convert metrics dict to a display-ready DataFrame."""
    rows = [
        ("Total Return", f"{metrics['total_return']:.2f}%"),
        ("Annual Return", f"{metrics['annual_return']:.2f}%"),
        ("Annual Volatility", f"{metrics['annual_volatility']:.2f}%"),
        ("Sharpe Ratio", f"{metrics['sharpe_ratio']:.2f}"),
        ("Sortino Ratio", f"{metrics['sortino_ratio']:.2f}"),
        ("Max Drawdown", f"{metrics['max_drawdown']:.2f}%"),
        ("Max DD Days", str(metrics['max_drawdown_days'])),
        ("Calmar Ratio", f"{metrics['calmar_ratio']:.2f}"),
        ("Win Rate", f"{metrics['win_rate']:.2f}%"),
        ("Profit Factor", f"{metrics['profit_factor']:.2f}"),
        ("Avg Win", f"{metrics['avg_win_pct']:.4f}%"),
        ("Avg Loss", f"{metrics['avg_loss_pct']:.4f}%"),
        ("Daily VaR 95%", f"{metrics['var_95_daily']:.4f}%"),
        ("Daily Expectancy", f"{metrics['expectancy_daily']:.4f}%"),
    ]
    return pd.DataFrame(rows, columns=["Metric", "Value"])
