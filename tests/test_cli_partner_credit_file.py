"""A customer's credit file: one page with the limit, the money and the bills on it."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
LATER = (TODAY + timedelta(days=30)).isoformat()


def an_invoice(invoke: Invoke, *, terms: int | None = None) -> str:
    """Issue INV-1 for a priced period and hand back its total."""
    seed_open_order(invoke)
    if terms is not None:
        invoke("partner", "terms", "CUS-1", "--days", str(terms))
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


def test_the_file_carries_the_limit_and_the_money(invoke: Invoke) -> None:
    total = an_invoice(invoke, terms=7)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "100000.00")
    found = json.loads(invoke("--json", "partner", "credit-file", "CUS-1").stdout)
    assert found["customer"] == "CUS-1"
    assert found["name"] == "Cafe Nile"
    assert found["limit"] == "100000.00"
    assert found["open"] == total
    assert found["over"] == "0.00"
    assert found["held"] is False
    assert found["last_payment"] is None
    assert len(found["bills"]) == 1
    assert found["bills"][0]["invoice"] == "INV-1"


def test_the_file_says_what_is_promised_and_what_is_argued(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", LATER)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    found = json.loads(invoke("--json", "partner", "credit-file", "CUS-1").stdout)
    assert found["promises"]["standing"] == 1
    assert found["disputes_open"] == 1
    assert found["disputes_money"] == found["open"]


def test_the_file_says_why_the_customer_is_held(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced", "--review-on", LATER)
    printed = invoke("partner", "credit-file", "CUS-1")
    assert printed.exit_code == 0
    assert "hold       since" in printed.stdout
    assert "cheque bounced" in printed.stdout
    assert f"review     {LATER}" in printed.stdout


def test_the_file_can_be_saved(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    target = tmp_path / "credit.txt"
    printed = invoke("partner", "credit-file", "CUS-1", "--save", str(target))
    assert printed.exit_code == 0
    assert "wrote the credit file for CUS-1" in printed.stdout
    text = target.read_text(encoding="utf-8")
    assert text.startswith("CREDIT FILE  CUS-1  Cafe Nile")
    assert "INV-1" in text


def test_an_unknown_customer_has_no_credit_file(invoke: Invoke) -> None:
    seed_open_order(invoke)
    missing = invoke("partner", "credit-file", "CUS-9")
    assert missing.exit_code == 2
    assert "no partner has this code" in missing.stderr


def test_a_customer_who_owes_nothing_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("partner", "credit-file", "CUS-1")
    assert printed.exit_code == 0
    assert "bills      none open" in printed.stdout
    assert "hold       none" in printed.stdout
