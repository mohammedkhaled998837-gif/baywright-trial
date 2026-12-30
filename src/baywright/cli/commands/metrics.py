"""``bay metrics export``: publish warehouse counters for a monitoring agent.

The file is the whole interface: a scraper such as node_exporter's textfile
collector reads it on its own schedule, so Baywright never runs a server and
never holds a port open. ``docs/operations.md`` documents the cron entry and the
collector configuration this command is written for.
"""

from __future__ import annotations

from pathlib import Path

import click

from baywright import io_metrics
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.config import Paths


@click.command("export")
@click.option(
    "--path",
    "destination",
    type=click.Path(path_type=Path, dir_okay=False),
    default=None,
    help="File to write. Defaults to $BAY_METRICS_DIR/baywright.prom, else stdout.",
)
@click.pass_obj
def metrics_export_command(app: AppContext, destination: Path | None) -> int:
    """Write the warehouse counters in the Prometheus text format."""
    database = app.require_database()
    counts = io_metrics.collect_counts(database.read())
    target = destination
    if target is None:
        configured = Paths.from_config(app.config).metrics
        target = None if configured is None else configured / io_metrics.EXPOSITION_FILENAME
    if target is None:
        text = io_metrics.render(counts)
        if app.json_output:
            emit_json({"path": None, "counts": counts})
        else:
            emit_line(text)
        return 0
    written = io_metrics.write(target, counts)
    if app.json_output:
        emit_json({"path": str(written), "counts": counts})
    else:
        emit_line(f"metrics written to {written}")
    return 0


@click.group("metrics")
def metrics_group() -> None:
    """Counters for a monitoring agent."""


metrics_group.add_command(metrics_export_command)
