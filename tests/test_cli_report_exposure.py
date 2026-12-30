"""Exposure: the open money each customer holds, beside the limit they were given."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from baywright.db.connection import Database
from baywright.store import exposure
from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def an_invoice(invoke: Invoke, number: str = "INV-1") -> str:
    """Issue one invoice for a priced period and hand back its total."""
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
            number,
            "--customer",
            "CUS-1",
            "--from",
            YESTERDAY,
            "--to",
            TOMORROW,
        ).stdout
    )
    return str(issued["total"])


def test_a_customer_under_their_limit_has_headroom(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1000.00")
    found = json.loads(invoke("--json", "report", "exposure").stdout)
    assert found["limited"] == 1
    assert found["over_limit"] == 0
    entry = found["customers"][0]
    assert entry["open"] == total
    assert float(entry["headroom"]) == round(1000.00 - float(total), 2)
    assert entry["over"] is False


def test_a_customer_past_their_limit_is_flagged_with_no_headroom(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "0.01")
    found = json.loads(invoke("--json", "report", "exposure").stdout)
    assert found["over_limit"] == 1
    assert found["customers"][0]["over"] is True
    assert found["customers"][0]["headroom"] == "0.00"


def test_open_money_with_no_limit_is_counted_apart(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    found = json.loads(invoke("--json", "report", "exposure").stdout)
    assert found["limited"] == 0
    assert found["open_without_limits"] == total
    assert found["customers"][0]["limit"] is None
    assert found["customers"][0]["over"] is False


def test_over_only_narrows_the_list_to_the_customers_over(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1000.00")
    narrowed = json.loads(invoke("--json", "report", "exposure", "--over").stdout)
    assert narrowed["customers"] == []


def test_a_paid_bill_holds_no_exposure(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    printed = invoke("report", "exposure")
    assert printed.exit_code == 0
    assert "no customer holds open money" in printed.stdout


def test_the_exposure_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1000.00")
    target = tmp_path / "exposure.csv"
    printed = invoke("report", "exposure", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,NAME,LIMIT,OPEN,HEADROOM,OVER"
    assert lines[1].startswith(f"CUS-1,Cafe Nile,1000.00,{total},")
    assert lines[1].endswith(",no")


def test_a_hold_reads_the_limit_and_the_money_at_the_moment_it_is_asked(
    invoke: Invoke, database: Database
) -> None:
    total = an_invoice(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1000.00")
    with database.transaction() as tx:
        inside = exposure.hold_for(tx, customer="CUS-1")
        assert inside.limit is not None
        assert not inside.held
        assert inside.over.cents == 0
    invoke("partner", "credit-limit", "CUS-1", "--amount", "0.01")
    with database.transaction() as tx:
        held = exposure.hold_for(tx, customer="CUS-1")
        assert held.held
        assert held.over.cents == held.open.cents - 1
        assert held.open.format() == total


def test_a_customer_with_no_limit_is_never_held(invoke: Invoke, database: Database) -> None:
    an_invoice(invoke)
    with database.transaction() as tx:
        hold = exposure.hold_for(tx, customer="CUS-1")
    assert hold.limit is None
    assert not hold.held
    assert hold.over.cents == 0


def test_a_limit_can_be_suggested_from_what_the_customer_is_billed(
    invoke: Invoke,
) -> None:
    total = an_invoice(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "30")
    printed = invoke("partner", "credit-limit", "CUS-1", "--suggest")
    assert printed.exit_code == 0
    assert "was billed" in printed.stdout
    assert "a limit of" in printed.stdout
    found = json.loads(invoke("--json", "partner", "credit-limit", "CUS-1", "--suggest").stdout)
    assert found["billed"] == total
    assert found["months"] == 6
    assert found["terms_days"] == 30
    assert Decimal(found["suggested"]) > Decimal(total) / 6


def test_a_customer_with_no_bills_gets_no_suggestion(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("partner", "credit-limit", "CUS-1", "--suggest")
    assert printed.exit_code == 0
    assert "nothing to base a limit on" in printed.stdout


def test_suggesting_a_limit_writes_nothing(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--suggest")
    shown = json.loads(invoke("--json", "partner", "credit-limit", "CUS-1").stdout)
    assert shown["credit_limit"] is None
