"""The morning brief: the book, the letters and the fees, and nothing written unasked."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.store import brief, dunning
from tests.conftest import Invoke, seed_open_order
from tests.desk_day import TODAY

YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
TERMS = 7
LATER = (TODAY + timedelta(days=TERMS * 2)).isoformat()


def a_late_invoice(invoke: Invoke, *, policy: bool = True) -> str:
    """Issue INV-1 on seven-day terms, with a late-fee policy unless asked otherwise."""
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", str(TERMS))
    if policy:
        invoke("partner", "late-fee", "CUS-1", "--rate", "3.00")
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


def test_the_brief_shows_the_letters_and_the_fees_without_writing(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    found = json.loads(invoke("--json", "report", "brief", "--as-of", LATER).stdout)
    assert found["open_invoices"] == 1
    assert found["letters"] == ["INV-1"]
    assert found["letters_recorded"] == 0
    assert float(found["fees"]) > 0
    assert found["fees_recorded"] == 0
    assert json.loads(invoke("--json", "invoice", "fees").stdout)["fees"] == []
    assert json.loads(invoke("--json", "invoice", "reminders").stdout)["reminders"] == []


def test_recording_the_brief_writes_the_reminders_and_the_fees(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    a_late_invoice(invoke)
    desk_clock.advance(days=2 * TERMS)
    found = json.loads(invoke("--json", "report", "brief", "--as-of", LATER, "--record").stdout)
    assert found["letters_recorded"] == 1
    assert found["fees_recorded"] == 1
    assert len(json.loads(invoke("--json", "invoice", "fees").stdout)["fees"]) == 1
    assert len(json.loads(invoke("--json", "invoice", "reminders").stdout)["reminders"]) == 1


def test_a_customer_with_no_policy_earns_no_fee_in_the_brief(invoke: Invoke) -> None:
    a_late_invoice(invoke, policy=False)
    found = json.loads(invoke("--json", "report", "brief", "--as-of", LATER).stdout)
    assert found["fees"] == "0.00"
    assert found["letters"] == ["INV-1"]


def test_a_paid_bill_is_in_neither_half_of_the_brief(invoke: Invoke) -> None:
    total = a_late_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    found = json.loads(invoke("--json", "report", "brief", "--as-of", LATER).stdout)
    assert found["letters"] == []
    assert found["fees"] == "0.00"
    assert found["open_invoices"] == 0


def test_the_brief_is_printed_section_by_section(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    printed = invoke("report", "brief", "--as-of", LATER)
    assert printed.exit_code == 0
    assert "calls" in printed.stdout
    assert "letters" in printed.stdout
    assert "run again with --record" in printed.stdout


def test_the_recorded_brief_says_what_it_wrote(invoke: Invoke, desk_clock: FixedClock) -> None:
    a_late_invoice(invoke)
    desk_clock.advance(days=2 * TERMS)
    printed = invoke("report", "brief", "--as-of", LATER, "--record")
    assert printed.exit_code == 0
    assert "written   1 reminders and 1 fees" in printed.stdout


def test_the_brief_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_late_invoice(invoke)
    target = tmp_path / "brief.csv"
    printed = invoke("report", "brief", "--as-of", LATER, "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 6 rows of the morning" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "MEASURE,COUNT,AMOUNT"
    assert lines[1].startswith("open bills,1,")
    assert lines[5].startswith("fees,1,")


def test_the_brief_names_the_bills_nobody_has_paid_anything_against(
    invoke: Invoke, tmp_path: Path
) -> None:
    a_late_invoice(invoke)
    later = (TODAY + timedelta(days=120)).isoformat()
    found = json.loads(invoke("--json", "report", "brief", "--as-of", later).stdout)
    assert found["write_off_candidates"] == 1
    printed = invoke("report", "brief", "--as-of", later)
    assert "write-offs 1 bills" in printed.stdout
    target = tmp_path / "brief.csv"
    invoke("report", "brief", "--as-of", later, "--csv", str(target))
    lines = target.read_text(encoding="utf-8").splitlines()
    assert any(line.startswith("write-offs,1,") for line in lines)


def test_a_bill_that_settles_mid_brief_is_skipped(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    """One customer paying between the read and the draft must not stop the morning."""

    def refuse(*_args: object, **_kwargs: object) -> object:
        raise ConflictError("this invoice owes nothing: there is nothing to ask for")

    monkeypatch.setattr(dunning, "draft", refuse)
    assert brief._draft_one(transaction, number="INV-1", as_of=TODAY) is None


def test_the_brief_can_write_every_letter_to_a_directory(invoke: Invoke, tmp_path: Path) -> None:
    a_late_invoice(invoke)
    out = tmp_path / "letters"
    printed = invoke("report", "brief", "--as-of", LATER, "--save-dir", str(out))
    assert printed.exit_code == 0
    assert "wrote 1 letters into" in printed.stdout
    written = sorted(path.name for path in out.iterdir())
    assert written == ["INV-1.txt"]
    assert "Dear Cafe Nile," in (out / "INV-1.txt").read_text(encoding="utf-8")


def test_the_brief_says_what_is_expected_in_the_next_weeks(invoke: Invoke) -> None:
    a_late_invoice(invoke)
    found = json.loads(invoke("--json", "report", "brief", "--weeks", "2").stdout)
    assert found["expected_weeks"] == 2
    printed = invoke("report", "brief", "--weeks", "2")
    assert "due in the next 2 weeks" in printed.stdout
