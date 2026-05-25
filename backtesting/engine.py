"""Event-driven backtesting engine for strategy evaluation."""

import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from collections import defaultdict

import numpy as np
import pandas as pd

from backtesting.broker_sim import SimulatedBroker, Order, OrderSide, Fill
from backtesting.metrics import compute_all_metrics
from data.storage.repository import KlineRepository, StockInfoRepository
from strategies.signal import Signal, SignalDirection
from strategies.base import BaseStrategy

logger = logging.getLogger(__name__)


@dataclass
class Position:
    code: str
    quantity: int
    avg_cost: float
    current_price: float = 0.0
    market_value: float = 0.0
    unrealized_pnl: float = 0.0
    highest_price: float = 0.0


@dataclass
class Portfolio:
    cash: float
    positions: dict[str, Position] = field(default_factory=dict)
    total_commission: float = 0.0
    total_stamp_tax: float = 0.0
    trade_count: int = 0

    @property
    def total_value(self) -> float:
        return self.cash + sum(p.market_value for p in self.positions.values())

    @property
    def position_value(self) -> float:
        return sum(p.market_value for p in self.positions.values())

    def get_weight(self, code: str) -> float:
        if code in self.positions and self.total_value > 0:
            return self.positions[code].market_value / self.total_value
        return 0.0


class BacktestEngine:
    """Event-driven backtesting engine.

    Daily loop: load data -> strategy scan -> apply risk rules -> execute -> record.
    """

    def __init__(
        self,
        strategy: BaseStrategy,
        initial_capital: float = 100_000.0,
        start_date: date | None = None,
        end_date: date | None = None,
        risk_manager: "RiskManager | None" = None,
        ml_booster: "MLConfidenceBooster | None" = None,
    ):
        self.strategy = strategy
        self.initial_capital = initial_capital
        self.start_date = start_date or (date.today() - timedelta(days=365))
        self.end_date = end_date or date.today()

        # Risk management
        if risk_manager is None:
            from risk.manager import RiskManager, RiskLimits, PositionSizer
            risk_manager = RiskManager(
                limits=RiskLimits(),
                sizer=PositionSizer("equal_weight"),
            )
        self.risk_manager = risk_manager
        self.ml_booster = ml_booster

        self.broker = SimulatedBroker(strategy.asset_type.value)
        self.kline_repo = KlineRepository()
        self.stock_repo = StockInfoRepository()
        self.portfolio = Portfolio(cash=initial_capital)
        self.daily_records: list[dict] = []
        self.all_signals: list[Signal] = []
        self.all_fills: list[Fill] = []
        self._daily_start_value = initial_capital

    def run(self) -> pd.DataFrame:
        """Main event loop. Returns daily portfolio values as DataFrame."""
        stocks = self.stock_repo.get_all()
        if stocks.empty:
            logger.warning("No stocks in database")
            return pd.DataFrame()

        stock_codes = stocks["code"].tolist()
        trading_days = self._get_trading_days()

        logger.info(
            f"Backtest: {self.strategy.name} | "
            f"{self.start_date} -> {self.end_date} | "
            f"{len(trading_days)} trading days | "
            f"initial ¥{self.initial_capital:,.0f}"
        )

        for td in trading_days:
            self._process_day(td)

        return self._build_equity_curve()

    def get_metrics(self) -> dict:
        curve = self._build_equity_curve()
        if curve.empty:
            return compute_all_metrics(pd.Series(dtype=float))
        return compute_all_metrics(curve.set_index("date")["total_value"])

    def get_report(self) -> str:
        metrics = self.get_metrics()
        lines = [
            "=" * 60,
            f"  Backtest Report — {self.strategy.name}",
            f"  Period: {self.start_date} → {self.end_date}",
            "=" * 60,
            "",
            "Performance Metrics:",
            f"  Total Return:      {metrics['total_return']:>8.2f}%",
            f"  Annual Return:     {metrics['annual_return']:>8.2f}%",
            f"  Annual Volatility: {metrics['annual_volatility']:>8.2f}%",
            f"  Sharpe Ratio:      {metrics['sharpe_ratio']:>8.2f}",
            f"  Sortino Ratio:     {metrics['sortino_ratio']:>8.2f}",
            f"  Max Drawdown:      {metrics['max_drawdown']:>8.2f}%",
            f"  Calmar Ratio:      {metrics['calmar_ratio']:>8.2f}",
            f"  Win Rate:          {metrics['win_rate']:>8.2f}%",
            f"  Profit Factor:     {metrics['profit_factor']:>8.2f}",
            "",
            f"Trading Activity:",
            f"  Total Trades:      {self.portfolio.trade_count}",
            f"  Total Commission:  ¥{self.portfolio.total_commission:,.2f}",
            f"  Total Stamp Tax:   ¥{self.portfolio.total_stamp_tax:,.2f}",
            f"  Final Value:       ¥{self.portfolio.total_value:,.2f}",
            "=" * 60,
        ]
        return "\n".join(lines)

    # ── private ────────────────────────────────────────────

    def _process_day(self, trade_date: date):
        # 1. Mark to market
        self._mark_to_market(trade_date)

        # 2. Check exit conditions via RiskManager
        snapshot = self._to_portfolio_snapshot()
        exit_orders = self.risk_manager.check_exits(snapshot, trade_date)
        if exit_orders:
            fills = self.broker.execute(exit_orders, trade_date)
            self._apply_fills(fills)
            self.all_fills.extend(fills)
            self._mark_to_market(trade_date)
            snapshot = self._to_portfolio_snapshot()

        # 3. Kill switch check
        triggered, reason = self.risk_manager.kill_switch.is_triggered(
            snapshot.total_value, self._daily_start_value
        )
        if triggered:
            logger.warning(f"Kill switch: {reason}")
            self._record_snapshot(trade_date)
            return

        # 4. Generate signals
        try:
            signals = self.strategy.scan(trade_date)
        except Exception:
            logger.warning(f"Strategy scan failed on {trade_date}", exc_info=True)
            signals = []

        # 4b. ML confidence boost (optional)
        original_confs = [s.confidence for s in signals]
        if self.ml_booster is not None:
            signals = self.ml_booster.boost_signals(signals)
        self.all_signals.extend(signals)

        # 5. Risk-evaluated orders
        orders = self.risk_manager.evaluate(signals, snapshot, trade_date)

        # 6. Execute
        if orders:
            fills = self.broker.execute(orders, trade_date)
            self._apply_fills(fills)
            self.all_fills.extend(fills)

        # 7. Record
        self._mark_to_market(trade_date)
        self._record_snapshot(trade_date)
        self._daily_start_value = self.portfolio.total_value

    def _to_portfolio_snapshot(self):
        from risk.manager import PortfolioSnapshot
        positions = {}
        for code, pos in self.portfolio.positions.items():
            positions[code] = {
                "quantity": pos.quantity,
                "avg_cost": pos.avg_cost,
                "current_price": pos.current_price,
                "market_value": pos.market_value,
                "highest_price": getattr(pos, "highest_price", pos.current_price),
            }
        return PortfolioSnapshot(
            cash=self.portfolio.cash,
            total_value=self.portfolio.total_value,
            position_count=len(self.portfolio.positions),
            positions=positions,
        )

    def _record_snapshot(self, trade_date: date):
        self.risk_manager.kill_switch.update(
            trade_date,
            self.portfolio.total_value,
            self.portfolio.total_value - self._daily_start_value,
        )
        self.daily_records.append({
            "date": trade_date,
            "total_value": self.portfolio.total_value,
            "cash": self.portfolio.cash,
            "position_value": self.portfolio.position_value,
            "position_count": len(self.portfolio.positions),
        })

    def _apply_fills(self, fills: list[Fill]):
        for fill in fills:
            self.portfolio.total_commission += fill.commission
            self.portfolio.total_stamp_tax += fill.stamp_tax
            self.portfolio.trade_count += 1

            cost = fill.amount + fill.commission + fill.stamp_tax

            if fill.side == OrderSide.BUY:
                if fill.code in self.portfolio.positions:
                    pos = self.portfolio.positions[fill.code]
                    total_qty = pos.quantity + fill.quantity
                    pos.avg_cost = (
                        (pos.avg_cost * pos.quantity + fill.amount) / total_qty
                        if total_qty > 0 else fill.price
                    )
                    pos.quantity = total_qty
                else:
                    self.portfolio.positions[fill.code] = Position(
                        code=fill.code,
                        quantity=fill.quantity,
                        avg_cost=fill.price,
                    )
                self.portfolio.cash -= cost
            else:
                if fill.code in self.portfolio.positions:
                    pos = self.portfolio.positions[fill.code]
                    pos.quantity -= fill.quantity
                    self.portfolio.cash += fill.amount - fill.commission - fill.stamp_tax
                    if pos.quantity <= 0:
                        del self.portfolio.positions[fill.code]

    def _mark_to_market(self, trade_date: date):
        for code, pos in self.portfolio.positions.items():
            df = self.kline_repo.get_daily(code, trade_date, trade_date)
            if not df.empty:
                pos.current_price = df["close"].iloc[-1]
            elif pos.current_price == 0:
                pos.current_price = pos.avg_cost
            pos.market_value = pos.current_price * pos.quantity
            pos.unrealized_pnl = (pos.current_price - pos.avg_cost) * pos.quantity
            pos.highest_price = max(pos.highest_price, pos.current_price)

    def _get_trading_days(self) -> list[date]:
        """Get list of trading days in the backtest period from the DB."""
        from data.storage.database import get_session
        from data.storage.models import DailyKline
        session = get_session()
        try:
            rows = session.query(DailyKline.trade_date).filter(
                DailyKline.trade_date >= self.start_date,
                DailyKline.trade_date <= self.end_date,
            ).distinct().order_by(DailyKline.trade_date).all()
            return [r[0] for r in rows]
        finally:
            session.close()

    def _build_equity_curve(self) -> pd.DataFrame:
        return pd.DataFrame(self.daily_records)
