"""The credit-use report: how much of each customer's limit is already used."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke, *, number: str = "INV-1") -> float:
    """A priced period, invoiced to one customer, with its total."""
    price_a_period(invoke)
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
    return float(issued["total"])


def test_a_limit_and_what_is_owed_are_one_row(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1000.00")
    report = json.loads(invoke("--json", "report", "credit-use").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["limit"] == "1000.00"
    assert row["open"] == f"{total:.2f}"
    # Money in this book rounds half up, so a total of 26.85 is 269 basis points, not 268.
    exact = Decimal(f"{total:.2f}") / Decimal("1000.00") * 10_000
    assert row["used_basis_points"] == int(exact.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def test_a_customer_over_the_limit_shows_negative_headroom(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1.00")
    report = json.loads(invoke("--json", "report", "credit-use", "--over").stdout)
    assert report["count"] == 1
    assert report["customers"][0]["headroom"].startswith("-")


def test_a_customer_with_no_limit_is_not_on_the_page(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "credit-use")
    assert result.exit_code == 0
    assert "no customer has a credit limit recorded" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1000.00")
    result = invoke("report", "credit-use")
    assert result.exit_code == 0
    assert "HEADROOM" in result.stdout
    assert "limits, the fullest is CUS-1" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1000.00")
    target = tmp_path / "use.csv"
    result = invoke("report", "credit-use", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,NAME,LIMIT,OPEN,HEADROOM,USED %"
    assert "CUS-1" in text
