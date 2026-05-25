"""Strategy registry — factory for creating strategy instances."""

import logging
from datetime import date
from strategies.base import BaseStrategy
from strategies.stock.ma_cross import MACrossStrategy
from strategies.stock.momentum import MomentumStrategy
from strategies.stock.mean_reversion import BollingerBreakoutStrategy
from strategies.convertible_bond.double_low import DoubleLowStrategy
from strategies.convertible_bond.discount_conversion import DiscountConversionStrategy
from strategies.composite import CompositeStrategy

logger = logging.getLogger(__name__)

_STRATEGY_CLASSES: dict[str, type[BaseStrategy]] = {
    "ma_cross": MACrossStrategy,
    "momentum": MomentumStrategy,
    "bollinger_reversion": BollingerBreakoutStrategy,
    "double_low": DoubleLowStrategy,
    "discount_conversion": DiscountConversionStrategy,
}


def register_strategy(name: str, cls: type[BaseStrategy]) -> None:
    _STRATEGY_CLASSES[name] = cls
    logger.info(f"Registered strategy: {name}")


def get_strategy(name: str, params: dict | None = None) -> BaseStrategy:
    cls = _STRATEGY_CLASSES.get(name)
    if cls is None:
        available = list(_STRATEGY_CLASSES.keys())
        raise ValueError(f"Unknown strategy: '{name}'. Available: {available}")
    return cls(params)


def list_strategies() -> list[str]:
    return list(_STRATEGY_CLASSES.keys())


def create_active_strategies(active_strategies: list[dict]) -> list[BaseStrategy]:
    """Instantiate strategies from the active_strategies YAML config list."""
    strategies = []
    for entry in active_strategies:
        name = entry["name"]
        params = entry.get("params", {})
        try:
            strategy = get_strategy(name, params)
            strategies.append(strategy)
        except ValueError:
            logger.warning(f"Strategy '{name}' not registered, skipping")
    return strategies


def scan_all(strategies: list[BaseStrategy], trade_date: date | None = None) -> list:
    """Run all strategies and return signals. Sorted by confidence desc."""
    from strategies.signal import Signal

    if trade_date is None:
        trade_date = date.today()

    all_signals: list[Signal] = []
    for strategy in strategies:
        try:
            signals = strategy.scan(trade_date)
            all_signals.extend(signals)
            logger.info(f"{strategy.name}: {len(signals)} signals")
        except Exception:
            logger.error(f"Strategy {strategy.name} failed", exc_info=True)

    all_signals.sort(key=lambda s: s.confidence, reverse=True)
    return all_signals


if __name__ == "__main__":
    from utils.logging_config import setup_logging
    from utils.config import load_config

    setup_logging("INFO")
    config = load_config("config")
    strategies = create_active_strategies(config.active_strategies)
    logger.info(f"Active strategies: {[s.name for s in strategies]}")

    signals = scan_all(strategies)

    if signals:
        print(f"\n{'='*80}")
        print(f"Generated {len(signals)} signals:")
        print(f"{'='*80}")
        for s in signals[:30]:
            dir_icon = "BUY" if s.direction == "BUY" else "SELL"
            print(f"  [{dir_icon:>4}] {s.name:<10s} ({s.code:<12s}) "
                  f"conf={s.confidence:.2f} | {s.strategy_name:<20s} | {s.reasoning[:60]}")
    else:
        print("\nNo signals generated. Ensure data is synced first.")
