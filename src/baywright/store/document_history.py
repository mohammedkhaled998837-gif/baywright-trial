"""
What has been changed on one receipt or order, newest first.

Every mutation already writes an audit row, so the history of a document exists; it just had
no way out. When a document looks wrong the first question is who changed what and when, and
until now the only answer was to search the whole audit summary by hand and guess at
identifiers.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import audit, invoicing, locations, orders, receiving
from baywright.store import items as item_store
from baywright.store import lots as lot_store

DEFAULT_LIMIT: Final[int] = 50


@dataclass(frozen=True, slots=True)
class DocumentHistory:
    """One document's audit rows, newest first."""

    number: str
    entries: tuple[dict[str, object], ...]

    @property
    def count(self) -> int:
        """How many changes the document carries."""
        return len(self.entries)

    @property
    def last_action(self) -> str:
        """The newest action taken on the document."""
        return str(self.entries[0]["action"])

    @property
    def actors(self) -> tuple[str, ...]:
        """Everyone who touched the document, in the order they appear."""
        seen: list[str] = []
        for entry in self.entries:
            actor = str(entry["actor"])
            if actor not in seen:
                seen.append(actor)
        return tuple(seen)


def receipt_history(tx: Transaction, *, number: str, limit: int = DEFAULT_LIMIT) -> DocumentHistory:
    """Read the change history of one receipt by its number."""
    found = receiving.require_by_number(tx, number)
    rows = audit.for_entity(tx, entity="receipt", entity_id=found.id, limit=limit)
    return DocumentHistory(number=found.number, entries=tuple(rows))


def order_history(tx: Transaction, *, number: str, limit: int = DEFAULT_LIMIT) -> DocumentHistory:
    """Read the change history of one order by its number."""
    found = orders.require_by_number(tx, number)
    rows = audit.for_entity(tx, entity="order", entity_id=found.id, limit=limit)
    return DocumentHistory(number=found.number, entries=tuple(rows))


def item_history(tx: Transaction, *, sku: str, limit: int = DEFAULT_LIMIT) -> DocumentHistory:
    """Read the change history of one item by its SKU."""
    found = item_store.require_by_sku(tx, sku)
    rows = audit.for_entity(tx, entity="item", entity_id=found.id, limit=limit)
    return DocumentHistory(number=found.sku, entries=tuple(rows))


def lot_history(tx: Transaction, *, code: str, limit: int = DEFAULT_LIMIT) -> DocumentHistory:
    """Read the change history of one lot by its code."""
    found = lot_store.resolve(tx, code)
    rows = audit.for_entity(tx, entity="lot", entity_id=found.id, limit=limit)
    return DocumentHistory(number=found.code, entries=tuple(rows))


def invoice_history(tx: Transaction, *, number: str, limit: int = DEFAULT_LIMIT) -> DocumentHistory:
    """Read the change history of one invoice by its number."""
    found = invoicing.require_by_number(tx, number)
    rows = audit.for_entity(tx, entity="invoice", entity_id=found.id, limit=limit)
    return DocumentHistory(number=found.number, entries=tuple(rows))


def location_history(tx: Transaction, *, code: str, limit: int = DEFAULT_LIMIT) -> DocumentHistory:
    """Read the change history of one location by its code."""
    found = locations.require_by_code(tx, code)
    rows = audit.for_entity(tx, entity="location", entity_id=found.id, limit=limit)
    return DocumentHistory(number=found.code, entries=tuple(rows))
