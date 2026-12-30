"""The ageing comparison: each band now against the same band an earlier day."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from baywright.db.connection import Database
from baywright.store import aging
from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def an_invoice(invoke: Invoke) -> str:
    """Issue INV-1 for a priced period and hand back its total."""
    seed_open_order(invoke)
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.10", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "0.50", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)
    issued = json.loads(
        invoke(
            "--json",
            "invoice",
            "issue",
            "--number",
            "INV-1",
            "--customer",
            "CUS-1",
            "--from",
            YESTERDAY,
            "--to",
            TOMORROW,
        ).stdout
    )
    return str(issued["total"])


def test_the_bands_can_be_compared_with_an_earlier_day(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    found = json.loads(invoke("--json", "report", "aging", "--compare-days", "30").stdout)
    bands = {entry["band"]: entry for entry in found["bands"]}
    assert set(bands) == {"0-30", "31-60", "61-90", "90+"}
    assert bands["0-30"]["then"] == "0.00"
    assert bands["0-30"]["now"] == total
    assert bands["0-30"]["moved"] == total
    printed = invoke("report", "aging", "--compare-days", "30")
    assert "THEN" in printed.stdout
    assert "the book moved by" in printed.stdout


def test_the_bill_issued_today_is_the_money_that_moved(invoke: Invoke) -> None:
    """A bill that did not exist a month ago is the whole of the movement."""
    total = an_invoice(invoke)
    found = json.loads(invoke("--json", "report", "aging", "--compare-days", "30").stdout)
    moved = sum(float(entry["moved"]) for entry in found["bands"])
    assert f"{moved:.2f}" == total


def test_the_comparison_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    target = tmp_path / "shift.csv"
    printed = invoke("report", "aging", "--compare-days", "30", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 4 rows of bands" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "BAND,THEN,NOW,MOVED"
    assert lines[1].startswith("0-30,0.00,")


def test_a_bill_issued_late_in_the_evening_ages_from_the_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is already the next day three hours ahead, so the bill is one day younger."""
    an_invoice(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET issued_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = aging.open_invoices(tx, as_of=date(2026, 3, 5))
    assert rows[0].issued_on == date(2026, 3, 2)
    assert rows[0].days_open == 3
