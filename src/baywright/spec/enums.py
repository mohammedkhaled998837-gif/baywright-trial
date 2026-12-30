"""Closed vocabularies used across master data and documents.

Each enum is a string value so it can be stored, printed and compared without a
lookup table, and so a database row stays readable to a person with sqlite3 open.
A value outside the enum is a typed input error, never a silently accepted string.
"""

from __future__ import annotations

from enum import Enum


class RecordStatus(str, Enum):
    """Whether a master-data record may be used by new documents."""

    ACTIVE = "active"
    BLOCKED = "blocked"
    ARCHIVED = "archived"


class UnitOfMeasure(str, Enum):
    """How a quantity of an item is counted."""

    EACH = "each"
    CASE = "case"
    KILOGRAM = "kg"
    LITRE = "litre"
    METRE = "metre"


class HandlingClass(str, Enum):
    """What handling an item needs when it is moved or stored."""

    STANDARD = "standard"
    FRAGILE = "fragile"
    HAZARDOUS = "hazardous"
    HIGH_VALUE = "high_value"
    OVERSIZED = "oversized"


class StorageRequirement(str, Enum):
    """The storage environment an item needs.

    A location states the environment it provides; a putaway suggestion only
    offers locations whose environment satisfies the item.
    """

    AMBIENT = "ambient"
    CHILLED = "chilled"
    FROZEN = "frozen"
    HAZARDOUS = "hazardous"


class LocationKind(str, Enum):
    """What a location is for. Only storage kinds can hold stock."""

    PICK = "pick"
    BULK = "bulk"
    RECEIVING = "receiving"
    STAGING = "staging"
    QUARANTINE = "quarantine"
    SHIPPING = "shipping"

    @property
    def stores_stock(self) -> bool:
        """Whether a location of this kind can hold inventory."""
        return self in {LocationKind.PICK, LocationKind.BULK, LocationKind.QUARANTINE}


class PartnerRole(str, Enum):
    """What a partner does in the warehouse's trading relationships."""

    SUPPLIER = "supplier"
    CUSTOMER = "customer"
    CARRIER = "carrier"


class HandlingKind(str, Enum):
    """Which document the handling work is attached to."""

    RECEIPT = "receipt"
    SHIPMENT = "shipment"


class LotStatus(str, Enum):
    """Whether a lot may be allocated to an outbound order."""

    AVAILABLE = "available"
    HOLD = "hold"
    REJECTED = "rejected"


class ReceiptStatus(str, Enum):
    """Where a receipt document is in its life.

    A draft can still be edited; posting it writes stock; a cancelled receipt is
    kept so the number is never reused for a different delivery.
    """

    DRAFT = "draft"
    POSTED = "posted"
    CANCELLED = "cancelled"


class OrderStatus(str, Enum):
    """Where a customer order is in its life.

    A draft can still take lines, an open order is waiting for stock to be
    allocated and picked, and a closed order has left the building or been
    cancelled.
    """

    DRAFT = "draft"
    OPEN = "open"
    PICKED = "picked"
    SHIPPED = "shipped"
    CANCELLED = "cancelled"


class CountStatus(str, Enum):
    """Where a cycle count is in its life.

    A draft is being walked and still takes counted quantities; posting it turns
    every variance into a correction in the ledger; a cancelled count is kept so
    the number is not reused for a different walk.
    """

    DRAFT = "draft"
    POSTED = "posted"
    CANCELLED = "cancelled"


class MoveKind(str, Enum):
    """Why inventory moved. Every ledger row states one."""

    RECEIPT = "receipt"
    PUTAWAY = "putaway"
    TRANSFER = "transfer"
    ADJUSTMENT = "adjustment"
    PICK = "pick"
    SHIPMENT = "shipment"
    COUNT_CORRECTION = "count_correction"
    RETURN = "return"
