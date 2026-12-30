"""The metrics export: real counts, a real file, and a document a scraper can read."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from prometheus_client.parser import text_string_to_metric_families

from baywright import io_metrics
from tests.conftest import CliResult

Invoke = Callable[..., CliResult]


def _samples(document: str) -> dict[str, float]:
    samples: dict[str, float] = {}
    for family in text_string_to_metric_families(document):
        for sample in family.samples:
            key = sample.name + "".join(f'{{{k}="{v}"}}' for k, v in sorted(sample.labels.items()))
            samples[key] = sample.value
    return samples


def test_export_writes_a_parseable_file_with_real_counts(invoke: Invoke, data_dir: Path) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "A-1", "--name", "First")
    invoke("item", "add", "--sku", "B-2", "--name", "Second")
    destination = data_dir / "metrics" / "baywright.prom"
    result = invoke("metrics", "export", "--path", str(destination))
    assert result.exit_code == 0
    assert f"metrics written to {destination}" in result.stdout
    samples = _samples(destination.read_text(encoding="utf-8"))
    assert samples['baywright_item_total{status="active"}'] == 2.0
    assert samples['baywright_location_total{status="active"}'] == 0.0


def test_export_uses_the_configured_metrics_directory(invoke: Invoke, data_dir: Path) -> None:
    invoke("init")
    metrics_dir = data_dir / "scrape"
    result = invoke("metrics", "export", env={"BAY_METRICS_DIR": str(metrics_dir)})
    assert result.exit_code == 0
    written = metrics_dir / io_metrics.EXPOSITION_FILENAME
    assert written.exists()
    assert str(written) in result.stdout


def test_export_prints_to_stdout_without_a_destination(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("metrics", "export")
    assert result.exit_code == 0
    assert 'baywright_item_total{status="active"} 0.0' in result.stdout


def test_export_json_reports_the_path_and_counts(invoke: Invoke, data_dir: Path) -> None:
    invoke("init")
    destination = data_dir / "m.prom"
    result = invoke("--json", "metrics", "export", "--path", str(destination))
    assert result.exit_code == 0
    assert '"path"' in result.stdout
    assert '"counts"' in result.stdout


def test_export_needs_an_initialised_database(invoke: Invoke) -> None:
    result = invoke("metrics", "export")
    assert result.exit_code == 2
    assert "error [storage]" in result.stderr


def test_the_written_file_is_owner_only(invoke: Invoke, data_dir: Path) -> None:
    invoke("init")
    destination = data_dir / "m.prom"
    invoke("metrics", "export", "--path", str(destination))
    if os.name != "nt":  # Windows has no owner-only mode bits
        assert destination.stat().st_mode & 0o777 == 0o600
