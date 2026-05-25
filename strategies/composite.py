"""Composite strategy — runs multiple sub-strategies and merges signals."""

from datetime import date
from collections import defaultdict
from strategies.base import BaseStrategy
from strategies.signal import Signal, SignalDirection, AssetType


class CompositeStrategy(BaseStrategy):
    """Runs multiple sub-strategies. When strategies agree, confidence increases."""

    name = "composite"
    description = "Multi-strategy voting with confidence boost"

    def __init__(self, strategies: list[BaseStrategy], min_votes: int = 1):
        super().__init__()
        self.strategies = strategies
        self.min_votes = min_votes

    def scan(self, trade_date: date) -> list[Signal]:
        all_signals: list[Signal] = []
        for strategy in self.strategies:
            try:
                signals = strategy.scan(trade_date)
                all_signals.extend(signals)
            except Exception:
                continue

        return self._merge(all_signals)

    def _merge(self, signals: list[Signal]) -> list[Signal]:
        """Group by (code, direction), boost confidence for multi-strategy agreement."""
        groups: dict[tuple[str, str], list[Signal]] = defaultdict(list)
        for s in signals:
            groups[(s.code, s.direction)].append(s)

        merged = []
        for (code, direction), group in groups.items():
            if len(group) < self.min_votes:
                continue

            # Average confidence, with bonus for agreement
            base_conf = sum(s.confidence for s in group) / len(group)
            agreement_bonus = min(0.15 * (len(group) - 1), 0.20)
            boost_conf = min(base_conf + agreement_bonus, 1.0)

            # Use the signal with highest individual confidence as reference
            best = max(group, key=lambda s: s.confidence)
            merged.append(Signal(
                code=code,
                name=best.name,
                asset_type=best.asset_type,
                direction=direction,
                strategy_name=self.name,
                confidence=round(boost_conf, 2),
                price=best.price,
                reasoning=f"[{len(group)} strategies agree] {best.reasoning}",
                extra={"source_strategies": [s.strategy_name for s in group]},
            ))

        merged.sort(key=lambda s: s.confidence, reverse=True)
        return merged
