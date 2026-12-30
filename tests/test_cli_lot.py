"""The lot commands: registration, expiry handling, listing and status changes."""

from __future__ import annotations

import json

import pytest

from baywright.cli.commands.lots import expiry_from_date
from baywright.errors import InputError
from tests.conftest import CliResult, Invoke


def seed(invoke: Invoke) -> None:
    """An item and a supplier, which every lot needs."""
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")


def add_lot(
    invoke: Invoke,
    *extra: str,
    code: str = "L-100",
    expires: str | None = None,
    json_output: bool = False,
) -> CliResult:
    arguments = ["--json", "lot", "add"] if json_output else ["lot", "add"]
    arguments.extend(["--item", "MILK-1", "--code", code])
    if expires is not None:
        arguments.extend(["--expires", expires])
    return invoke(*arguments, *extra)


def test_a_lot_is_created_for_an_item(invoke: Invoke) -> None:
    seed(invoke)
    result = add_lot(invoke, "--supplier", "SUP-1", expires="2027-01-15")
    assert result.exit_code == 0
    assert "lot L-100 created for MILK-1, expires 2027-01-15" in result.stdout


def test_a_lot_without_expiry_is_created_too(invoke: Invoke) -> None:
    seed(invoke)
    result = add_lot(invoke)
    assert result.exit_code == 0
    assert result.stdout.strip() == "lot L-100 created for MILK-1"


def test_the_expiry_is_the_last_instant_of_the_day(invoke: Invoke) -> None:
    seed(invoke)
    created = add_lot(invoke, expires="2027-01-15")
    assert created.exit_code == 0
    payload = json.loads(invoke("--json", "lot", "list").stdout)
    assert payload["lots"][0]["expires_at"] == "2027-01-15T23:59:59+00:00"


def test_a_lot_cannot_expire_before_it_arrived(invoke: Invoke) -> None:
    seed(invoke)
    result = add_lot(invoke, "--received", "2027-02-01", expires="2027-01-15")
    assert result.exit_code != 0
    assert "expires_at" in result.stderr


def test_a_malformed_date_is_refused_with_the_field_named(invoke: Invoke) -> None:
    seed(invoke)
    result = add_lot(invoke, expires="15/01/2027")
    assert result.exit_code != 0
    assert "date is not in YYYY-MM-DD form" in result.stderr


def test_an_unknown_item_is_refused(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("lot", "add", "--item", "NOPE-1", "--code", "L-200")
    assert result.exit_code == 2
    assert "no item has this sku" in result.stderr


def test_an_unknown_supplier_is_refused(invoke: Invoke) -> None:
    seed(invoke)
    result = add_lot(invoke, "--supplier", "SUP-404")
    assert result.exit_code == 2
    assert "no partner has this code" in result.stderr


def test_the_listing_shows_the_sku_and_the_supplier_code(invoke: Invoke) -> None:
    seed(invoke)
    add_lot(invoke, "--supplier", "SUP-1", "--received", "2026-03-01", expires="2027-01-15")
    result = invoke("lot", "list")
    lines = [line for line in result.stdout.splitlines() if not line.startswith("-")]
    assert lines[0].split() == ["CODE", "ITEM", "SUPPLIER", "RECEIVED", "EXPIRES", "STATUS"]
    assert lines[1].split() == ["L-100", "MILK-1", "SUP-1", "2026-03-01", "2027-01-15", "available"]


def test_the_listing_puts_the_earliest_expiry_first(invoke: Invoke) -> None:
    seed(invoke)
    add_lot(invoke, code="L-LATE", expires="2027-06-01")
    add_lot(invoke, code="L-SOON", expires="2027-01-15")
    add_lot(invoke, code="L-NONE")
    payload = json.loads(invoke("--json", "lot", "list").stdout)
    assert [lot["code"] for lot in payload["lots"]] == ["L-SOON", "L-LATE", "L-NONE"]


def test_the_listing_can_be_narrowed_to_one_item(invoke: Invoke) -> None:
    seed(invoke)
    invoke("item", "add", "--sku", "BREAD-1", "--name", "Bread")
    add_lot(invoke, code="L-MILK")
    invoke("lot", "add", "--item", "BREAD-1", "--code", "L-BREAD")
    payload = json.loads(invoke("--json", "lot", "list", "--item", "BREAD-1").stdout)
    assert [lot["code"] for lot in payload["lots"]] == ["L-BREAD"]


def test_an_empty_listing_says_so(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("lot", "list")
    assert result.exit_code == 0
    assert "no lots" in result.stdout


def test_a_lot_is_put_on_hold_by_identifier(invoke: Invoke) -> None:
    seed(invoke)
    created = json.loads(add_lot(invoke, json_output=True).stdout)
    result = invoke("lot", "set-status", created["id"], "hold")
    assert result.exit_code == 0
    assert result.stdout.strip() == "lot L-100 is now hold"
    assert json.loads(invoke("--json", "lot", "list").stdout)["lots"][0]["status"] == "hold"


def test_setting_the_same_status_twice_is_refused(invoke: Invoke) -> None:
    seed(invoke)
    created = json.loads(add_lot(invoke, json_output=True).stdout)
    invoke("lot", "set-status", created["id"], "hold")
    result = invoke("lot", "set-status", created["id"], "hold")
    assert result.exit_code == 1
    assert "already has this status" in result.stderr


def test_an_unknown_status_is_refused_by_the_command_line(invoke: Invoke) -> None:
    seed(invoke)
    created = json.loads(add_lot(invoke, json_output=True).stdout)
    result = invoke("lot", "set-status", created["id"], "melted")
    assert result.exit_code == 2
    assert "melted" in result.stderr


def test_expiry_from_date_rejects_a_non_date() -> None:
    with pytest.raises(InputError):
        expiry_from_date("next tuesday")
