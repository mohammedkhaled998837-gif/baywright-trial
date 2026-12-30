"""The rows a statement prints, shared by the invoice statement and the customer statement.

Both commands show the same thing at different scopes - one bill's movements, or a
customer's whole account - so the header, the JSON shape and the table row are written
once here. Two copies of a column list is how the two pages drift apart, and a statement
that disagrees with another statement about the same money is worse than either alone.
"""

from __future__ import annotations

from baywright.store.ledger import Entry

STATEMENT_HEADERS = ("WHEN", "KIND", "DETAIL", "AMOUNT", "BALANCE")


def entry_dict(entry: Entry, currency: str) -> dict[str, object]:
    """One statement line as a JSON-ready mapping."""
    return {
        "kind": entry.kind,
        "at": entry.at.isoformat(),
        "detail": entry.detail,
        "amount": entry.amount.format(),
        "balance_after": entry.balance_after.format(),
        "currency": currency,
    }


def entry_row(entry: Entry) -> list[str]:
    """One statement line as a table row."""
    return [
        entry.at.isoformat(),
        entry.kind,
        entry.detail,
        entry.amount.format(),
        entry.balance_after.format(),
    ]
