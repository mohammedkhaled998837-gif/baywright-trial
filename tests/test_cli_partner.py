"""The partner commands: registration, listing, lookup and refusals."""

from __future__ import annotations

import json

from tests.conftest import CliResult, Invoke
from tests.test_cli_invoice import TOMORROW, YESTERDAY, price_a_period


def add_partner(
    invoke: Invoke,
    *extra: str,
    code: str = "SUP-1",
    name: str = "Nile Dairy",
    roles: tuple[str, ...] = ("supplier",),
    json_output: bool = False,
) -> CliResult:
    arguments = ["--json", "partner", "add"] if json_output else ["partner", "add"]
    arguments.extend(["--code", code, "--name", name])
    for role in roles:
        arguments.extend(["--role", role])
    return invoke(*arguments, *extra)


def test_a_partner_is_created_with_its_roles(invoke: Invoke) -> None:
    invoke("init")
    result = add_partner(invoke, roles=("supplier", "carrier"))
    assert result.exit_code == 0
    assert "partner SUP-1 created (Nile Dairy, roles carrier, supplier)" in result.stdout


def test_a_partner_code_and_email_are_normalised(invoke: Invoke) -> None:
    invoke("init")
    result = add_partner(invoke, "--email", "Ops@NileDairy.example", code=" sup-2 ", name="Nile")
    assert result.exit_code == 0
    assert "partner SUP-2 created" in result.stdout
    shown = invoke("--json", "partner", "show", "SUP-2")
    payload = json.loads(shown.stdout)
    assert payload["email"] == "ops@niledairy.example"
    assert payload["code"] == "SUP-2"


def test_a_duplicate_code_is_refused(invoke: Invoke) -> None:
    invoke("init")
    add_partner(invoke)
    result = add_partner(invoke)
    assert result.exit_code != 0
    assert "code is already in use" in result.stderr


def test_a_partner_without_a_role_is_refused(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("partner", "add", "--code", "SUP-3", "--name", "Nobody")
    assert result.exit_code != 0
    assert "role" in result.stderr


def test_json_output_carries_the_whole_record(invoke: Invoke) -> None:
    invoke("init")
    result = add_partner(invoke, roles=("supplier", "customer"), json_output=True)
    payload = json.loads(result.stdout)
    assert payload["code"] == "SUP-1"
    assert payload["name"] == "Nile Dairy"
    assert payload["roles"] == ["customer", "supplier"]
    assert payload["status"] == "active"
    assert payload["id"].startswith("prt_")


def test_partners_are_listed_by_code(invoke: Invoke) -> None:
    invoke("init")
    add_partner(invoke, code="SUP-9", name="Second")
    add_partner(invoke, code="SUP-1", name="First")
    result = invoke("partner", "list")
    assert result.exit_code == 0
    lines = [line for line in result.stdout.splitlines() if not line.startswith("-")]
    assert lines[0].split() == ["CODE", "NAME", "ROLES", "EMAIL", "STATUS"]
    assert [line.split()[0] for line in lines[1:]] == ["SUP-1", "SUP-9"]


def test_the_list_can_be_filtered_by_role(invoke: Invoke) -> None:
    invoke("init")
    add_partner(invoke, code="SUP-1", roles=("supplier",))
    add_partner(invoke, code="CUS-1", roles=("customer",))
    result = invoke("--json", "partner", "list", "--role", "customer")
    payload = json.loads(result.stdout)
    assert payload["count"] == 1
    assert payload["partners"][0]["code"] == "CUS-1"


def test_an_empty_list_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("partner", "list")
    assert result.exit_code == 0
    assert "no partners" in result.stdout


def test_show_reports_a_missing_partner_as_not_found(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("partner", "show", "NOPE")
    assert result.exit_code == 2
    assert "error [not_found]: no partner has this code" in result.stderr


def test_show_finds_a_partner_by_lower_case_code(invoke: Invoke) -> None:
    invoke("init")
    add_partner(invoke)
    result = invoke("partner", "show", "sup-1")
    assert result.exit_code == 0
    assert "Nile Dairy" in result.stdout


def test_showing_a_customer_says_what_they_owe(invoke: Invoke) -> None:
    """The point of looking at a partner is often the money, so it is on the same page."""
    invoke("init")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")
    shown = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert shown["code"] == "CUS-1"
    assert shown["account"] is None


def test_showing_a_supplier_has_no_account(invoke: Invoke) -> None:
    invoke("init")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
    shown = json.loads(invoke("--json", "partner", "show", "SUP-1").stdout)
    assert shown["account"] is None
    assert "invoiced" not in invoke("partner", "show", "SUP-1").stdout


def test_showing_a_customer_with_a_bill_says_what_is_open(invoke: Invoke) -> None:
    """The account on the partner page is the same one the balances report prints."""
    price_a_period(invoke)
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
    shown = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert shown["account"]["invoices"] == 1
    assert shown["account"]["invoiced"] == issued["total"]
    assert shown["account"]["open"] == issued["total"]
    assert "invoiced" in invoke("partner", "show", "CUS-1").stdout
