"""The invoice-number page: which numbers in the run nobody holds a bill for."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from baywright.store import invoice_audit
from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
LATER = (TODAY + timedelta(days=3)).isoformat()


def two_priced_periods(invoke: Invoke) -> None:
    """Seed the world, price two periods and ship the order, so two bills can be issued."""
    seed_open_order(invoke)
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.10", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "0.50", "--from", YESTERDAY)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("billing", "run", "--from", TOMORROW, "--to", LATER)


def issue(invoke: Invoke, number: str, *, start: str = YESTERDAY, end: str = TOMORROW) -> None:
    """Issue one bill for one of the priced periods."""
    invoke(
        "invoice",
        "issue",
        "--number",
        number,
        "--customer",
        "CUS-1",
        "--from",
        start,
        "--to",
        end,
    )


def test_an_empty_book_has_no_run_to_check(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "invoice-gaps")
    assert printed.exit_code == 0
    assert "no invoice has been issued yet" in printed.stdout


def test_a_complete_run_says_every_number_is_accounted_for(invoke: Invoke) -> None:
    two_priced_periods(invoke)
    issue(invoke, "INV-1")
    found = json.loads(invoke("--json", "report", "invoice-gaps").stdout)
    assert found["count"] == 1
    assert found["gaps"] == 0
    run = found["runs"][0]
    assert run["prefix"] == "INV"
    assert run["first"] == 1
    assert run["last"] == 1
    assert run["missing"] == []
    printed = invoke("report", "invoice-gaps")
    assert "every number in every run is accounted for" in printed.stdout


def test_a_missing_number_is_named_by_the_rule_itself() -> None:
    runs = invoice_audit.runs_from(["INV-1", "INV-3"])
    assert len(runs) == 1
    assert runs[0].missing == [2]
    assert runs[0].issued == 2
    assert not runs[0].complete


def test_each_prefix_is_its_own_run() -> None:
    runs = invoice_audit.runs_from(["INV-1", "INV-2", "CR-1"])
    assert {run.prefix for run in runs} == {"INV", "CR"}
    assert all(run.complete for run in runs)


def test_a_number_that_does_not_end_in_a_whole_number_is_ignored() -> None:
    runs = invoice_audit.runs_from(["INV-A", "INV-1", "INV-2"])
    assert len(runs) == 1
    assert runs[0].prefix == "INV"
    assert runs[0].missing == []


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    two_priced_periods(invoke)
    issue(invoke, "INV-1")
    target = tmp_path / "gaps.csv"
    printed = invoke("report", "invoice-gaps", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of runs" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "PREFIX,FIRST,LAST,ISSUED,MISSING"
    assert lines[1] == "INV,1,1,1,"
