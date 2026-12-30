"""The aging report as a file: the bands, and one line per customer."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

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


def test_the_bands_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    target = tmp_path / "aging.csv"
    printed = invoke("report", "aging", "--csv", str(target))
    assert printed.exit_code == 0
    assert "rows of aging bands" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "BUCKET,INVOICES,OPEN"


def test_the_customer_bands_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    target = tmp_path / "aging-customers.csv"
    printed = invoke("report", "aging", "--by-customer", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[1].startswith("CUS-1,")
    assert lines[1].endswith(f",{total},0.00")


def test_the_bands_can_show_what_is_promised(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    found = json.loads(invoke("--json", "report", "aging", "--promised").stdout)
    promised = [bucket for bucket in found["buckets"] if bucket["promised"] != "0.00"]
    assert promised[0]["promised"] == total
    printed = invoke("report", "aging", "--promised")
    assert "PROMISED" in printed.stdout
    target = tmp_path / "aging-promised.csv"
    invoke("report", "aging", "--promised", "--csv", str(target))
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "BUCKET,INVOICES,OPEN,PROMISED"


def test_a_bill_with_no_promise_has_nothing_promised(invoke: Invoke) -> None:
    an_invoice(invoke)
    found = json.loads(invoke("--json", "report", "aging", "--promised").stdout)
    assert all(bucket["promised"] == "0.00" for bucket in found["buckets"])


def test_the_customer_bands_can_show_what_is_promised(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    target = tmp_path / "aging-customers-promised.csv"
    printed = invoke("report", "aging", "--by-customer", "--promised", "--csv", str(target))
    assert printed.exit_code == 0
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0].endswith(",PROMISED")
    assert lines[1].endswith(f",{total}")
