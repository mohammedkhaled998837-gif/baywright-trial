"""The chase batch: one pass over every bill that needs a letter today."""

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


def test_a_bill_nobody_asked_about_gets_a_letter(invoke: Invoke) -> None:
    an_invoice(invoke)
    run = json.loads(invoke("--json", "invoice", "chase").stdout)
    assert len(run["letters"]) == 1
    assert run["letters"][0]["invoice"] == "INV-1"
    assert run["recorded"] == 0
    assert run["tone"] == "auto"


def test_recording_the_batch_leaves_nothing_to_chase_next_time(invoke: Invoke) -> None:
    an_invoice(invoke)
    first = json.loads(invoke("--json", "invoice", "chase", "--record").stdout)
    assert first["recorded"] == 1
    again = json.loads(invoke("--json", "invoice", "chase").stdout)
    assert again["letters"] == []
    printed = invoke("invoice", "chase")
    assert "nothing to chase" in printed.stdout


def test_a_bill_asked_about_inside_the_window_is_left_alone(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "remind", "INV-1", "--note", "rang them")
    run = json.loads(invoke("--json", "invoice", "chase", "--within-days", "14").stdout)
    assert run["letters"] == []
    loose = json.loads(invoke("--json", "invoice", "chase", "--within-days", "0").stdout)
    assert len(loose["letters"]) == 1


def test_a_paid_bill_is_not_chased(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    run = json.loads(invoke("--json", "invoice", "chase").stdout)
    assert run["letters"] == []


def test_the_batch_is_printed_one_bill_per_line(invoke: Invoke) -> None:
    an_invoice(invoke)
    printed = invoke("invoice", "chase", "--tone", "firm")
    assert printed.exit_code == 0
    assert "wrote 1 letters, firm" in printed.stdout
    assert "INV-1 Cafe Nile" in printed.stdout


def test_the_batch_can_write_its_letters_into_a_directory(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    out = tmp_path / "batch"
    printed = invoke("invoice", "chase", "--save-dir", str(out))
    assert printed.exit_code == 0
    assert "wrote 1 letters into" in printed.stdout
    assert (out / "INV-1.txt").read_text(encoding="utf-8").startswith("Subject: Invoice INV-1:")


def test_the_batch_can_be_narrowed_to_one_customer(invoke: Invoke) -> None:
    an_invoice(invoke)
    mine = json.loads(invoke("--json", "invoice", "chase", "--customer", "CUS-1").stdout)
    assert len(mine["letters"]) == 1
    other = json.loads(invoke("--json", "invoice", "chase", "--customer", "CUS-9").stdout)
    assert other["letters"] == []
