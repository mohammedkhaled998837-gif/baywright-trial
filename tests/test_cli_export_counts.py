"""`bay export counts`: the cycle counts with their variance."""

from __future__ import annotations

from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_posted_count_exports_its_variance(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--location", "A-01-01", "--number", "CC-1")
    invoke("count", "record", "CC-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "8")
    invoke("count", "post", "CC-1")
    document = invoke("export", "counts").stdout
    assert document.splitlines()[0] == "number,location_code,status,posted_at,lines,variance"
    assert "CC-1,A-01-01,posted" in document
    assert document.strip().splitlines()[-1].endswith(",-2")


def test_an_empty_book_exports_only_the_header(invoke: Invoke) -> None:
    invoke("init")
    document = invoke("export", "counts").stdout
    assert document.strip() == "number,location_code,status,posted_at,lines,variance"


def test_a_count_export_to_a_file_reports_how_many_rows(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--location", "A-01-01", "--number", "CC-1")
    target = tmp_path / "counts.csv"
    result = invoke("export", "counts", "--out", str(target))
    assert result.exit_code == 0
    assert "exported 1 counts" in result.stdout
