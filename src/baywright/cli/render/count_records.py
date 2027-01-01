"""One mapping and one table row per cycle count and its lines.

A count is the shelf checked against the ledger, and each line carries the
difference it found.
"""

from __future__ import annotations

from baywright.cli.render.inbound_records import document_dict
from baywright.quantity import Quantity
from baywright.store.counting import CycleCount, CycleCountLine

COUNT_HEADERS = ("NUMBER", "LOCATION", "STATUS", "POSTED")
COUNT_LINE_HEADERS = ("LINE", "ITEM", "LOT", "OWNER", "EXPECTED", "COUNTED", "VARIANCE")


def count_dict(count: CycleCount) -> dict[str, object]:
    """One cycle count header as a JSON-ready mapping."""
    return {
        **document_dict(count),
        "location_id": count.location_id,
        "posted_at": None if count.posted_at is None else count.posted_at.isoformat(),
        "note": count.note,
    }


def count_row(count: CycleCount, *, location_label: str | None = None) -> list[str]:
    """One cycle count header as a table row, naming the location by its code."""
    return [
        count.number,
        location_label or count.location_id,
        count.status.value,
        "" if count.posted_at is None else count.posted_at.date().isoformat(),
    ]


def count_line_dict(line: CycleCountLine) -> dict[str, object]:
    """One cycle count line as a JSON-ready mapping, variance included."""
    variance = line.variance_milli
    return {
        "id": line.id,
        "count_id": line.count_id,
        "line_no": line.line_no,
        "item_id": line.item_id,
        "lot_id": line.lot_id,
        "owner_id": line.owner_id,
        "expected": Quantity(line.expected_milli).format(),
        "counted": None if line.counted_milli is None else Quantity(line.counted_milli).format(),
        "variance": None if variance is None else Quantity(variance).format(),
    }


def count_line_row(
    line: CycleCountLine,
    *,
    item_label: str | None = None,
    lot_label: str | None = None,
    owner: str = "unassigned",
) -> list[str]:
    """One cycle count line as a table row: expected, counted, and the difference."""
    variance = line.variance_milli
    return [
        str(line.line_no),
        item_label or line.item_id,
        lot_label or "",
        owner,
        Quantity(line.expected_milli).format(),
        "" if line.counted_milli is None else Quantity(line.counted_milli).format(),
        "" if variance is None else Quantity(variance).format(),
    ]
