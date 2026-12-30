"""Importing a statement of receipts: judged first, written only when asked."""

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


def a_statement(tmp_path: Path, *lines: str) -> Path:
    """A CSV of receipts with the columns the command expects."""
    path = tmp_path / "statement.csv"
    path.write_text(
        "paid_on,amount,invoice,reference\n" + "\n".join(lines) + "\n", encoding="utf-8"
    )
    return path


def test_a_clean_statement_is_shown_and_not_written(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    path = a_statement(tmp_path, f"{TODAY},{total},INV-1,TRX-1")
    shown = json.loads(invoke("--json", "invoice", "import", "--file", str(path)).stdout)
    assert shown["payable"] == 1
    assert shown["problems"] == 0
    assert shown["recorded"] == 0
    assert shown["rows"][0]["problem"] is None
    still_open = json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)
    assert still_open["outstanding"] == total


def test_recording_the_statement_pays_the_bill(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    path = a_statement(tmp_path, f"{TODAY},{total},INV-1,TRX-1")
    recorded = json.loads(
        invoke("--json", "invoice", "import", "--file", str(path), "--record").stdout
    )
    assert recorded["recorded"] == 1
    paid = json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)
    assert paid["outstanding"] == "0.00"


def test_the_same_statement_imported_twice_does_not_pay_twice(
    invoke: Invoke, tmp_path: Path
) -> None:
    total = an_invoice(invoke)
    path = a_statement(tmp_path, f"{TODAY},{total},INV-1,TRX-1")
    invoke("invoice", "import", "--file", str(path), "--record")
    again = json.loads(
        invoke("--json", "invoice", "import", "--file", str(path), "--record").stdout
    )
    assert again["payable"] == 0
    assert again["rows"][0]["problem"] == "this payment is already recorded"


def test_a_bad_line_is_reported_with_its_number_and_the_rest_still_pay(
    invoke: Invoke, tmp_path: Path
) -> None:
    total = an_invoice(invoke)
    path = a_statement(
        tmp_path,
        "not-a-date,10.00,INV-1,TRX-1",
        f"{TODAY},{total},INV-1,TRX-2",
    )
    shown = json.loads(invoke("--json", "invoice", "import", "--file", str(path)).stdout)
    assert shown["rows"][0]["line"] == 2
    assert "not a date" in str(shown["rows"][0]["problem"])
    assert shown["payable"] == 1
    assert shown["problems"] == 1


def test_more_than_the_bill_owes_is_a_problem(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    over = f"{float(total) + 10:.2f}"
    path = a_statement(tmp_path, f"{TODAY},{over},INV-1,TRX-1")
    shown = json.loads(invoke("--json", "invoice", "import", "--file", str(path)).stdout)
    assert shown["payable"] == 0
    assert "more than the" in str(shown["rows"][0]["problem"])


def test_an_unknown_invoice_is_a_problem(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    path = a_statement(tmp_path, f"{TODAY},10.00,INV-9,TRX-1")
    shown = json.loads(invoke("--json", "invoice", "import", "--file", str(path)).stdout)
    assert shown["rows"][0]["problem"] == "no such invoice"


def test_a_file_without_the_right_columns_is_refused(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    path = tmp_path / "wrong.csv"
    path.write_text("when,how_much\n2026-01-01,10.00\n", encoding="utf-8")
    refused = invoke("invoice", "import", "--file", str(path))
    assert refused.exit_code != 0
    assert "header does not match" in refused.stderr


def test_the_statement_is_printed_line_by_line(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    path = a_statement(tmp_path, f"{TODAY},{total},INV-1,TRX-1")
    printed = invoke("invoice", "import", "--file", str(path))
    assert printed.exit_code == 0
    assert "1 of 1 lines can be paid" in printed.stdout
    assert "run again with --record" in printed.stdout


def test_a_line_without_an_invoice_settles_across_the_customer(
    invoke: Invoke, tmp_path: Path
) -> None:
    """A bank statement names the payer, not the bill: settle oldest first instead."""
    total = an_invoice(invoke)
    path = a_statement(tmp_path, f"{TODAY},{total},,TRX-9")
    shown = json.loads(
        invoke("--json", "invoice", "import", "--file", str(path), "--customer", "CUS-1").stdout
    )
    assert shown["payable"] == 1
    assert shown["rows"][0]["invoice"] == "CUS-1"
    recorded = json.loads(
        invoke(
            "--json",
            "invoice",
            "import",
            "--file",
            str(path),
            "--customer",
            "CUS-1",
            "--record",
        ).stdout
    )
    assert recorded["recorded"] == 1
    assert json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)["outstanding"] == "0.00"


def test_a_line_without_an_invoice_and_no_customer_is_a_problem(
    invoke: Invoke, tmp_path: Path
) -> None:
    an_invoice(invoke)
    path = a_statement(tmp_path, f"{TODAY},10.00,,TRX-9")
    shown = json.loads(invoke("--json", "invoice", "import", "--file", str(path)).stdout)
    assert shown["rows"][0]["problem"] == "no invoice number"


def test_a_customer_who_owes_nothing_cannot_settle_a_blank_line(
    invoke: Invoke, tmp_path: Path
) -> None:
    an_invoice(invoke)
    path = a_statement(tmp_path, f"{TODAY},10.00,,TRX-9")
    shown = json.loads(
        invoke("--json", "invoice", "import", "--file", str(path), "--customer", "CUS-9").stdout
    )
    assert shown["rows"][0]["problem"] == "the customer owes nothing to settle against"
