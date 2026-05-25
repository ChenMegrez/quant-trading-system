"""Signal data class — the universal message format flowing through the system."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class SignalDirection(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class SignalStatus(str, Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class AssetType(str, Enum):
    STOCK = "STOCK"
    CONVERTIBLE_BOND = "CONVERTIBLE_BOND"


@dataclass
class Signal:
    code: str
    name: str
    asset_type: AssetType
    direction: SignalDirection
    strategy_name: str
    confidence: float
    price: float
    reasoning: str
    generated_at: datetime = field(default_factory=datetime.now)
    status: SignalStatus = SignalStatus.PENDING
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "name": self.name,
            "asset_type": self.asset_type.value,
            "direction": self.direction.value,
            "strategy_name": self.strategy_name,
            "confidence": self.confidence,
            "price": self.price,
            "reasoning": self.reasoning,
            "generated_at": self.generated_at.isoformat(),
            "status": self.status.value,
        }

    def to_db_model(self):
        """Convert to SQLAlchemy Signal model for storage."""
        from data.storage.models import Signal as SignalModel
        return SignalModel(
            code=self.code,
            name=self.name,
            asset_type=self.asset_type.value,
            direction=self.direction.value,
            strategy_name=self.strategy_name,
            confidence=self.confidence,
            price=self.price,
            reasoning=self.reasoning,
            generated_at=self.generated_at,
            status=self.status.value,
        )
