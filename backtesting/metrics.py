"""Performance metrics for backtesting."""

import numpy as np
import pandas as pd


def compute_all_metrics(
    equity_curve: pd.Series,
    risk_free_rate: float = 0.03,
) -> dict:
    """Compute all standard trading performance metrics.

    Args:
        equity_curve: Daily portfolio values indexed by date.
        risk_free_rate: Annual risk-free rate (default 3%).

    Returns:
        Dict of metric_name -> value.
    """
    if len(equity_curve) < 2:
        return _empty_metrics()

    returns = equity_curve.pct_change().dropna()
    if len(returns) == 0 or returns.std() == 0:
        return _empty_metrics()

    years = len(returns) / 252

    # Total return
    total_return = equity_curve.iloc[-1] / equity_curve.iloc[0] - 1

    # Annualized return
    if years > 0 and total_return > -1:
        annual_return = (1 + total_return) ** (1 / years) - 1
    else:
        annual_return = total_return

    # Annualized volatility
    annual_vol = returns.std() * np.sqrt(252)

    # Sharpe ratio
    excess = returns - risk_free_rate / 252
    sharpe = float(np.sqrt(252) * excess.mean() / returns.std())

    # Sortino ratio (downside deviation only)
    downside = returns[returns < 0]
    downside_std = downside.std() if len(downside) > 0 else returns.std()
    sortino = float(np.sqrt(252) * excess.mean() / downside_std) if downside_std > 0 else 0

    # Max drawdown
    cumulative = (1 + returns).cumprod()
    running_max = cumulative.cummax()
    drawdown = (cumulative - running_max) / running_max
    max_drawdown = float(drawdown.min())

    # Max drawdown duration (trading days)
    dd_start = None
    max_dd_days = 0
    current_dd_days = 0
    for i, dd in enumerate(drawdown):
        if dd < 0:
            if current_dd_days == 0:
                dd_start = i
            current_dd_days += 1
            max_dd_days = max(max_dd_days, current_dd_days)
        else:
            current_dd_days = 0

    # Calmar ratio
    calmar = float(annual_return / abs(max_drawdown)) if max_drawdown < 0 else 0

    # Win rate
    wins = (returns > 0).sum()
    total = len(returns)
    win_rate = wins / total if total > 0 else 0

    # Profit factor
    gross_profit = returns[returns > 0].sum()
    gross_loss = abs(returns[returns < 0].sum())
    profit_factor = float(gross_profit / gross_loss) if gross_loss > 0 else float("inf")

    # Average win / loss
    avg_win = float(returns[returns > 0].mean()) if wins > 0 else 0
    avg_loss = float(abs(returns[returns < 0].mean())) if wins < total else 0

    # VaR 95%
    var_95 = float(returns.quantile(0.05))

    # Expectancy (average return per day)
    expectancy = float(returns.mean())

    return {
        "total_return": round(total_return * 100, 2),
        "annual_return": round(annual_return * 100, 2),
        "annual_volatility": round(annual_vol * 100, 2),
        "sharpe_ratio": round(sharpe, 2),
        "sortino_ratio": round(sortino, 2),
        "max_drawdown": round(max_drawdown * 100, 2),
        "max_drawdown_days": max_dd_days,
        "calmar_ratio": round(calmar, 2),
        "win_rate": round(win_rate * 100, 2),
        "profit_factor": round(profit_factor, 2),
        "avg_win_pct": round(avg_win * 100, 4),
        "avg_loss_pct": round(avg_loss * 100, 4),
        "var_95_daily": round(var_95 * 100, 4),
        "expectancy_daily": round(expectancy * 100, 4),
        "total_trading_days": total,
    }


def _empty_metrics() -> dict:
    return {
        "total_return": 0.0,
        "annual_return": 0.0,
        "annual_volatility": 0.0,
        "sharpe_ratio": 0.0,
        "sortino_ratio": 0.0,
        "max_drawdown": 0.0,
        "max_drawdown_days": 0,
        "calmar_ratio": 0.0,
        "win_rate": 0.0,
        "profit_factor": 0.0,
        "avg_win_pct": 0.0,
        "avg_loss_pct": 0.0,
        "var_95_daily": 0.0,
        "expectancy_daily": 0.0,
        "total_trading_days": 0,
    }
