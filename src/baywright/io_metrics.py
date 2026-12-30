"""Warehouse counters in the Prometheus text exposition format.

A warehouse operator already runs a monitoring agent that scrapes textfiles, so
Baywright writes one file it can pick up rather than running a server of its own.
The numbers come from grouped queries, so the file costs one statement per record
type and never walks a table row by row.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from prometheus_client import CollectorRegistry, Gauge, generate_latest

from baywright.db.connection import Transaction
from baywright.spec.enums import LotStatus, RecordStatus

EXPOSITION_FILENAME: Final[str] = "baywright.prom"
TABLES: Final[tuple[str, ...]] = ("item", "location", "partner", "lot")
STATUSES: Final[dict[str, tuple[str, ...]]] = {
    "item": tuple(status.value for status in RecordStatus),
    "location": tuple(status.value for status in RecordStatus),
    "partner": tuple(status.value for status in RecordStatus),
    "lot": tuple(status.value for status in LotStatus),
}


def collect_counts(tx: Transaction) -> dict[str, dict[str, int]]:
    """Count the master-data records by status, one grouped query per table."""
    counts: dict[str, dict[str, int]] = {}
    for table in TABLES:
        rows = tx.query_all(
            f"SELECT status, count(*) AS total FROM {table} GROUP BY status"  # noqa: S608
        )
        counts[table] = {str(row["status"]): int(row["total"]) for row in rows}
    return counts


def render(counts: dict[str, dict[str, int]]) -> str:
    """Render the counts as a Prometheus exposition document."""
    registry = CollectorRegistry()
    for table, known_statuses in STATUSES.items():
        gauge = Gauge(
            f"baywright_{table}_total",
            f"Number of {table} records by status.",
            labelnames=("status",),
            registry=registry,
        )
        by_status = counts.get(table, {})
        for status in known_statuses:
            gauge.labels(status=status).set(by_status.get(status, 0))
    exposition: bytes = generate_latest(registry)
    return exposition.decode("utf-8")


def write(destination: Path, counts: dict[str, dict[str, int]]) -> Path:
    """Write the exposition atomically so a scraper never reads a half file."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    temporary.write_text(render(counts), encoding="utf-8")
    temporary.chmod(0o600)
    temporary.replace(destination)
    return destination
