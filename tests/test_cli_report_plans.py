"""The plans page: which instalment plans are running and which have slipped."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
FIRST = (TODAY + timedelta(days=7)).isoformat()
LATER = (TODAY + timedelta(days=90)).isoformat()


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


def test_an_empty_page_says_nobody_is_paying_in_parts(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "plans")
    assert printed.exit_code == 0
    assert "no customer is paying a bill in parts" in printed.stdout


def test_a_plan_is_listed_with_its_parts_still_to_come(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "plan", "INV-1", "--parts", "3", "--first-on", FIRST, "--record")
    found = json.loads(invoke("--json", "report", "plans").stdout)
    assert found["count"] == 1
    assert found["at_risk"] == 0
    plan = found["plans"][0]
    assert plan["invoice"] == "INV-1"
    assert plan["customer"] == "CUS-1"
    assert plan["parts"] == 3
    assert plan["paid"] == 0
    assert plan["missed"] == 0
    assert plan["to_come"] == 3
    assert plan["next_on"] == FIRST
    printed = invoke("report", "plans")
    assert "INV-1" in printed.stdout
    assert "1 plans, 0 slipped" in printed.stdout


def test_a_plan_whose_parts_have_passed_is_at_risk(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "plan", "INV-1", "--parts", "2", "--first-on", FIRST, "--record")
    found = json.loads(invoke("--json", "report", "plans", "--as-of", LATER).stdout)
    assert found["at_risk"] == 1
    plan = found["plans"][0]
    assert plan["missed"] == 2
    assert plan["to_come"] == 0
    assert plan["next_on"] is None
    assert plan["at_risk"] is True
    printed = invoke("report", "plans", "--as-of", LATER)
    assert "1 plans, 1 slipped" in printed.stdout


def test_the_page_can_be_narrowed_to_the_plans_that_slipped(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "plan", "INV-1", "--parts", "2", "--first-on", FIRST, "--record")
    early = json.loads(invoke("--json", "report", "plans", "--at-risk").stdout)
    assert early["count"] == 0
    late = json.loads(invoke("--json", "report", "plans", "--as-of", LATER, "--at-risk").stdout)
    assert late["count"] == 1


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    invoke("invoice", "plan", "INV-1", "--parts", "2", "--first-on", FIRST, "--record")
    target = tmp_path / "plans.csv"
    printed = invoke("report", "plans", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of plans" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "INVOICE,CUSTOMER,PARTS,PAID,MISSED,TO COME,NEXT,OUTSTANDING"
    assert lines[1].startswith("INV-1,CUS-1,2,0,0,2,")
