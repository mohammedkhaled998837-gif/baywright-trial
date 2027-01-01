"""The receipt commands: opening a delivery, adding lines and posting it."""

from __future__ import annotations

import json

from tests.conftest import CliResult, Invoke


def seed(invoke: Invoke) -> None:
    """A supplier and two items: one plain, one with a shelf life."""
    invoke("init")
    invoke("item", "add", "--sku", "BOLT-M8", "--name", "Hex bolt M8")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L", "--shelf-life-days", "10")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")


def open_receipt(invoke: Invoke, *, number: str = "DN-1001") -> CliResult:
    return invoke("receipt", "add", "--number", number, "--supplier", "SUP-1")


def add_line(
    invoke: Invoke, *extra: str, number: str = "DN-1001", item: str = "BOLT-M8"
) -> CliResult:
    return invoke("receipt", "add-line", number, "--item", item, *extra)


def test_a_receipt_opens_as_a_draft(invoke: Invoke) -> None:
    seed(invoke)
    result = open_receipt(invoke)
    assert result.exit_code == 0
    assert result.stdout.strip() == "receipt DN-1001 opened for SUP-1 (draft)"


def test_the_expected_date_is_kept_as_the_end_of_that_day(invoke: Invoke) -> None:
    seed(invoke)
    invoke("receipt", "add", "--number", "DN-1", "--supplier", "SUP-1", "--expected", "2026-12-28")
    payload = json.loads(invoke("--json", "receipt", "show", "DN-1").stdout)
    assert payload["receipt"]["expected_at"] == "2026-12-28T23:59:59+00:00"


def test_an_unknown_supplier_is_refused(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("receipt", "add", "--number", "DN-9", "--supplier", "SUP-404")
    assert result.exit_code == 2
    assert "no partner has this code" in result.stderr


def test_a_delivery_number_cannot_be_reused(invoke: Invoke) -> None:
    seed(invoke)
    open_receipt(invoke)
    result = open_receipt(invoke)
    assert result.exit_code == 1
    assert "number is already in use" in result.stderr


def test_a_line_is_added_and_numbered(invoke: Invoke) -> None:
    seed(invoke)
    open_receipt(invoke)
    first = add_line(invoke, "--quantity", "12")
    second = add_line(invoke, "--quantity", "2.5")
    assert first.stdout.strip() == "line 1 added to DN-1001: 12 BOLT-M8"
    assert second.stdout.strip() == "line 2 added to DN-1001: 2.5 BOLT-M8"


def test_a_perishable_item_needs_an_expiry_on_the_line(invoke: Invoke) -> None:
    seed(invoke)
    open_receipt(invoke)
    refused = add_line(invoke, "--quantity", "6", item="MILK-1")
    assert refused.exit_code == 1
    assert "needs an expiry date" in refused.stderr
    accepted = add_line(
        invoke, "--quantity", "6", "--lot", "L-1", "--expires", "2027-01-15", item="MILK-1"
    )
    assert accepted.exit_code == 0


def test_a_line_needs_a_known_item(invoke: Invoke) -> None:
    seed(invoke)
    open_receipt(invoke)
    result = add_line(invoke, "--quantity", "1", item="NOPE-1")
    assert result.exit_code == 2
    assert "no item has this sku" in result.stderr


def test_a_line_needs_a_known_receipt(invoke: Invoke) -> None:
    seed(invoke)
    result = add_line(invoke, "--quantity", "1", number="DN-404")
    assert result.exit_code == 2
    assert "no receipt has this number" in result.stderr


def test_posting_reports_what_it_put_into_stock(invoke: Invoke) -> None:
    seed(invoke)
    open_receipt(invoke)
    add_line(invoke, "--quantity", "12")
    add_line(invoke, "--quantity", "8")
    result = invoke("receipt", "post", "DN-1001")
    assert result.exit_code == 0
    assert result.stdout.splitlines() == [
        "receipt DN-1001 posted (2 lines, 20 units into stock)",
        "Nobody will be billed for this stock. Use bay receipt assign DN-1001 --customer CODE",
    ]


def test_posting_creates_the_lot_the_lines_named(invoke: Invoke) -> None:
    seed(invoke)
    open_receipt(invoke)
    add_line(invoke, "--quantity", "6", "--lot", "L-9", "--expires", "2027-02-01", item="MILK-1")
    invoke("receipt", "post", "DN-1001")
    lots = json.loads(invoke("--json", "lot", "list").stdout)
    assert [lot["code"] for lot in lots["lots"]] == ["L-9"]


def test_posting_twice_is_refused(invoke: Invoke) -> None:
    seed(invoke)
    open_receipt(invoke)
    add_line(invoke, "--quantity", "1")
    invoke("receipt", "post", "DN-1001")
    result = invoke("receipt", "post", "DN-1001")
    assert result.exit_code == 1
    assert "only a draft receipt can be posted" in result.stderr


def test_an_empty_receipt_cannot_be_posted(invoke: Invoke) -> None:
    seed(invoke)
    open_receipt(invoke)
    result = invoke("receipt", "post", "DN-1001")
    assert result.exit_code == 1
    assert "needs at least one line" in result.stderr


def test_a_posted_receipt_takes_no_more_lines(invoke: Invoke) -> None:
    seed(invoke)
    open_receipt(invoke)
    add_line(invoke, "--quantity", "1")
    invoke("receipt", "post", "DN-1001")
    result = add_line(invoke, "--quantity", "1")
    assert result.exit_code == 1
    assert "only a draft receipt takes new lines" in result.stderr


def test_show_prints_the_header_and_the_lines_with_skus(invoke: Invoke) -> None:
    seed(invoke)
    open_receipt(invoke)
    add_line(invoke, "--quantity", "12", "--lot", "L-1", "--expires", "2027-01-15", item="MILK-1")
    result = invoke("receipt", "show", "DN-1001")
    assert result.exit_code == 0
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert lines[0].split() == ["NUMBER", "SUPPLIER", "STATUS", "EXPECTED", "POSTED"]
    assert lines[2].split() == ["DN-1001", "SUP-1", "draft"]
    assert lines[-1].split() == ["1", "MILK-1", "L-1", "12", "2027-01-15"]


def test_show_says_so_when_a_receipt_has_no_lines(invoke: Invoke) -> None:
    seed(invoke)
    open_receipt(invoke)
    result = invoke("receipt", "show", "DN-1001")
    assert "no lines" in result.stdout


def test_show_reports_an_unknown_number(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("receipt", "show", "DN-404")
    assert result.exit_code == 2
    assert "no receipt has this number" in result.stderr


def test_the_list_can_be_narrowed_by_status_and_supplier(invoke: Invoke) -> None:
    seed(invoke)
    open_receipt(invoke, number="DN-1")
    open_receipt(invoke, number="DN-2")
    add_line(invoke, "--quantity", "1", number="DN-1")
    invoke("receipt", "post", "DN-1")
    posted = json.loads(invoke("--json", "receipt", "list", "--status", "posted").stdout)
    assert [entry["number"] for entry in posted["receipts"]] == ["DN-1"]
    drafts = json.loads(invoke("--json", "receipt", "list", "--status", "draft").stdout)
    assert [entry["number"] for entry in drafts["receipts"]] == ["DN-2"]
    by_supplier = json.loads(invoke("--json", "receipt", "list", "--supplier", "SUP-1").stdout)
    assert by_supplier["count"] == 2


def test_an_empty_listing_says_so(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("receipt", "list")
    assert result.exit_code == 0
    assert "no receipts" in result.stdout


def test_a_draft_receipt_can_be_cancelled_and_keeps_its_number(invoke: Invoke) -> None:
    """A delivery that never came is closed, not deleted: the number is not reused."""
    invoke("init")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-1", "--supplier", "SUP-1")
    cancelled = json.loads(invoke("--json", "receipt", "cancel", "DN-1").stdout)
    assert cancelled["number"] == "DN-1"
    assert cancelled["status"] == "cancelled"
    posted = invoke("receipt", "post", "DN-1")
    assert posted.exit_code == 1
    assert "only a draft receipt can be posted" in posted.stderr


def test_a_posted_receipt_cannot_be_cancelled(invoke: Invoke) -> None:
    """Its stock is in the ledger; a count or a transfer corrects that, not a cancel."""
    invoke("init")
    invoke("item", "add", "--sku", "BOLT-M8", "--name", "Hex bolt M8")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-1", "--supplier", "SUP-1")
    invoke("receipt", "add-line", "DN-1", "--item", "BOLT-M8", "--quantity", "3")
    assert invoke("receipt", "post", "DN-1").exit_code == 0
    result = invoke("receipt", "cancel", "DN-1")
    assert result.exit_code == 1
    assert "only a draft receipt can be cancelled" in result.stderr
    shown = json.loads(invoke("--json", "receipt", "show", "DN-1").stdout)
    assert (shown.get("receipt") or shown)["status"] == "posted"


def test_cancelling_a_receipt_that_does_not_exist_is_refused(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("receipt", "cancel", "DN-404")
    assert result.exit_code == 1
    assert "no receipt has that number" in result.stderr
