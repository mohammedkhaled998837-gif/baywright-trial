"""The holds page: who is stopped, why, and who the book says should be."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
LATER = (TODAY + timedelta(days=30)).isoformat()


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


def test_an_empty_page_says_nobody_is_stopped(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "holds")
    assert printed.exit_code == 0
    assert "nobody is on hold" in printed.stdout


def test_a_held_customer_is_listed_with_the_reason_and_the_money_behind_it(
    invoke: Invoke,
) -> None:
    total = an_invoice(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced on the 12th")
    found = json.loads(invoke("--json", "report", "holds").stdout)
    assert found["held_customers"] == 1
    assert found["held_money"] == total
    entry = found["held"][0]
    assert entry["customer"] == "CUS-1"
    assert entry["reason"] == "cheque bounced on the 12th"
    assert entry["days"] == 0
    printed = invoke("report", "holds")
    assert "CUS-1" in printed.stdout
    assert "cheque bounced" in printed.stdout
    assert "1 on hold holding" in printed.stdout


def test_a_hold_gets_older_as_the_days_pass(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced")
    found = json.loads(invoke("--json", "report", "holds", "--as-of", LATER).stdout)
    assert found["held"][0]["days"] == 30


def test_a_customer_over_their_limit_and_quiet_is_suggested(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "0.01")
    found = json.loads(invoke("--json", "report", "holds").stdout)
    assert found["held_customers"] == 0
    assert len(found["suggested"]) == 1
    suggestion = found["suggested"][0]
    assert suggestion["customer"] == "CUS-1"
    assert suggestion["days_since_payment"] is None
    printed = invoke("report", "holds")
    assert "worth a decision" in printed.stdout
    assert "never" in printed.stdout


def test_a_customer_who_is_already_held_is_not_suggested(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "0.01")
    invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced")
    found = json.loads(invoke("--json", "report", "holds").stdout)
    assert found["held_customers"] == 1
    assert found["suggested"] == []


def test_a_customer_who_paid_recently_is_not_suggested(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "0.01")
    invoke("invoice", "pay", "INV-1", "--amount", total)
    found = json.loads(invoke("--json", "report", "holds").stdout)
    assert found["suggested"] == []


def test_the_holds_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "the rate, as agreed")
    target = tmp_path / "holds.csv"
    printed = invoke("report", "holds", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of holds" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,NAME,SINCE,DAYS,OPEN,REVIEW,REASON"
    assert '"the rate, as agreed"' in lines[1]


def test_a_review_that_has_come_round_is_counted(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke(
        "partner",
        "hold",
        "CUS-1",
        "--reason",
        "cheque bounced",
        "--review-on",
        LATER,
    )
    early = json.loads(invoke("--json", "report", "holds").stdout)
    assert early["review_due"] == 0
    assert early["held"][0]["review_on"] == LATER
    late = json.loads(invoke("--json", "report", "holds", "--as-of", LATER).stdout)
    assert late["review_due"] == 1
    assert late["held"][0]["review_due"] is True
    printed = invoke("report", "holds", "--as-of", LATER)
    assert "1 of those are due for a review" in printed.stdout
