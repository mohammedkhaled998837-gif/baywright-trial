"""Monthly pricing, corrections and the balances the customer sees."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.db.migrations import apply_migrations
from baywright.db.schema import MIGRATIONS
from baywright.money import MAX_CENTS, Money
from baywright.store import (
    ar,
    balance,
    credit_mix,
    dispute_rate,
    handling_kind_month,
    handling_share,
    invoicing,
    void_rate,
)
from tests.conftest import Invoke, seed_open_order
from tests.test_every_command_smoke import leaf_commands

PERIOD = ("--from", "2026-11-01", "--to", "2026-12-01")


def result(invoke: Invoke, *args: str) -> dict[str, Any]:
    found = invoke("--json", *args)
    assert found.exit_code == 0, (args, found.stderr, found.stdout)
    return dict(json.loads(found.stdout))


def rates(invoke: Invoke, desk_clock: FixedClock) -> None:
    desk_clock.set(datetime(2026, 10, 31, 12, tzinfo=timezone.utc))
    seed_open_order(invoke)
    for day, price in (("2026-10-01", "0.11"), ("2026-11-15", "0.20")):
        result(invoke, "billing", "rate", "set", "--kind", "pick", "--rate", price, "--from", day)


def november(invoke: Invoke, desk_clock: FixedClock) -> dict[str, Any]:
    rates(invoke, desk_clock)
    desk_clock.advance(days=31)
    return result(invoke, "billing", "run", *PERIOD)


def issue(invoke: Invoke, number: str, *args: str) -> dict[str, Any]:
    return result(
        invoke, "invoice", "issue", "--number", number, "--customer", "CUS-1", *PERIOD, *args
    )


def test_rate_list_distinguishes_the_future(invoke: Invoke, desk_clock: FixedClock) -> None:
    rates(invoke, desk_clock)
    for day, price in (("2026-10-01", "0.11"), ("2026-11-15", "0.20")):
        assert (
            invoke(
                "handling", "rate", "set", "--kind", "receipt", "--rate", price, "--from", day
            ).exit_code
            == 0
        )
    handling_rows = result(invoke, "handling", "rate", "list")["rates"]
    assert [r["effect"] for r in handling_rows] == ["not yet in force", "in force"]
    rows = result(invoke, "billing", "rate", "list")["rates"]
    assert [(r["effective_from"], r["in_force"]) for r in rows] == [
        ("2026-11-15", False),
        ("2026-10-01", True),
    ]


def test_each_rate_prices_its_days(invoke: Invoke, desk_clock: FixedClock) -> None:
    priced = november(invoke, desk_clock)
    assert [(r["quantity_days"], r["amount"]) for r in priced["charges"]] == [
        ("140", "15.40"),
        ("160", "32.00"),
    ]
    assert priced["total"] == "47.40"
    assert issue(invoke, "I")["total"] == "47.40"


def test_service_month_survives_correction(invoke: Invoke, desk_clock: FixedClock) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    result(invoke, "invoice", "credit", "I", "--amount", "1", "--reason", "short")
    for page in ("storage-days", "bill-month-open", "revenue", "tax-month"):
        months = result(invoke, "report", page)["months"]
        assert [r["month"] for r in months] == ["2026-11"], page
    for page in ("bill-line-share", "line-value"):
        assert [r["month"] for r in result(invoke, "report", page)["sources"]] == ["2026-11"]


def test_service_across_month_end_stays_together(invoke: Invoke, desk_clock: FixedClock) -> None:
    rates(invoke, desk_clock)
    desk_clock.advance(days=32)
    window = ("--from", "2026-11-30", "--to", "2026-12-02")
    run = result(invoke, "billing", "run", *window)
    assert run["total"] == "4.00"
    result(invoke, "invoice", "issue", "--number", "I", "--customer", "CUS-1", *window)
    desk_clock.advance(days=1)
    result(invoke, "invoice", "pay", "I", "--amount", "4")
    desk_clock.advance(days=1)
    result(
        invoke,
        "billing",
        "correct",
        run["charges"][0]["id"],
        "--quantity",
        "9",
        "--reason",
        "count",
    )
    for page in ("storage-days", "revenue", "billing-volume", "tax-month", "dso"):
        months = result(invoke, "report", page)["months"]
        assert [row["month"] for row in months] == ["2026-11"], page
    assert result(invoke, "report", "dso")["months"][0]["days"] == 1
    assert result(invoke, "report", "cash")["months"][0]["month"] == "2026-12"
    assert result(invoke, "report", "revenue")["months"][0]["held_money"] == "0.40"


def test_reissue_after_void(invoke: Invoke, desk_clock: FixedClock) -> None:
    priced = november(invoke, desk_clock)
    issue(invoke, "I")
    result(invoke, "invoice", "void", "I", "--reason", "wrong")
    assert result(invoke, "report", "unbilled")["total"] == priced["total"]
    assert issue(invoke, "IB")["total"] == priced["total"]
    assert result(invoke, "report", "unbilled")["count"] == 0
    assert "wrong" in invoke("invoice", "show", "I").stdout
    assert (
        "already invoiced"
        in invoke("invoice", "issue", "--customer", "CUS-1", "--number", "IC", *PERIOD).stderr
    )


def test_paid_credit_agrees_across_books(invoke: Invoke, desk_clock: FixedClock) -> None:
    november(invoke, desk_clock)
    total = issue(invoke, "I")["total"]
    result(invoke, "invoice", "pay", "I", "--amount", total)
    for value in ("12", "1"):
        result(invoke, "invoice", "credit", "I", "--amount", value, "--reason", "short")
    for command, field in (
        (("invoice", "show", "I"), "held_money"),
        (("invoice", "statement", "I"), "held_money"),
        (("report", "aging"), "held_money"),
        (("report", "ar"), "held_money"),
        (("partner", "credit-file", "CUS-1"), "held_money"),
    ):
        assert result(invoke, *command)[field] == "13.00"


def test_cancel_payment_and_refund_preserves_earlier_balances(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    payment = ("invoice", "pay", "I", "--amount", "47.40", "--reference", "T1")
    first = result(invoke, *payment)
    cancel = ("invoice", "cancel", first["id"], "--reason", "wrong amount")
    assert "before the entry" in invoke(*cancel, "--on", "2026-11-30").stderr
    desk_clock.advance(days=1)
    result(invoke, *cancel)
    assert "already cancelled" in invoke(*cancel).stderr
    assert result(invoke, "report", "ar", "--as-of", "2026-12-01")["open_money"] == "0.00"
    assert result(invoke, "invoice", "show", "I")["outstanding"] == "47.40"
    assert "wrong amount" in invoke("invoice", "payments", "I").stdout
    result(invoke, *payment)
    result(invoke, "invoice", "credit", "I", "--amount", "12", "--reason", "short")
    refund = result(invoke, "invoice", "refund", "I", "--amount", "10")
    assert refund["held_money"] == "2.00"
    desk_clock.advance(days=1)
    result(invoke, "invoice", "cancel", refund["id"], "--reason", "wrong refund")
    assert result(invoke, "report", "aging", "--as-of", "2026-12-02")["held_money"] == "2.00"
    assert result(invoke, "invoice", "statement", "I")["held_money"] == "12.00"
    assert result(invoke, "invoice", "refund", "I", "--amount", "12")["outstanding"] == "0.00"
    assert "only 0.00" in invoke("invoice", "refund", "I", "--amount", "1").stderr


def test_tax_is_reversed_to_the_last_cent(invoke: Invoke, desk_clock: FixedClock) -> None:
    november(invoke, desk_clock)
    issued = issue(invoke, "I", "--tax-percent", "14")
    assert issued["total"] == "54.04"
    command = ("invoice", "credit", "I", "--reason", "difference", "--amount")
    note = result(invoke, *command, "10", "--excludes-tax")
    assert (note["net"], note["tax"], note["amount"], note["includes_tax"]) == (
        "10.00",
        "1.40",
        "11.40",
        False,
    )
    result(invoke, *command, "42.64", "--includes-tax")
    shown = result(invoke, "invoice", "show", "I")
    assert shown["net"] == shown["net_tax"] == shown["outstanding"] == "0.00"
    assert result(invoke, "report", "tax-month")["months"][0]["tax"] == "0.00"


def test_references_are_per_customer_and_explicit(
    invoke: Invoke, desk_clock: FixedClock, tmp_path: Path
) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    pay = ("invoice", "pay", "I", "--amount", "1", "--reference", "T1")
    result(invoke, *pay)
    csv = tmp_path / "payments.csv"
    csv.write_text("paid_on,amount,invoice,reference\n2026-12-01,2,I,T1\n", encoding="utf-8-sig")
    for cmd in (
        pay,
        ("invoice", "settle", "--customer", "CUS-1", "--amount", "1", "--reference", "T1"),
        ("invoice", "import", "--record", "--file", str(csv)),
    ):
        problem = invoke(*cmd)
        assert problem.exit_code != 0
        assert "already recorded on 2026-12-01 for I" in problem.stdout + problem.stderr
        result(invoke, *cmd, "--separate")
    assert result(invoke, "invoice", "show", "I")["paid"] == "5.00"
    csv.write_text(
        "paid_on,amount,invoice,reference\n2026-12-01,1,I,T2\n2026-12-01,3,I,T2\n",
        encoding="utf-8-sig",
    )
    problem = invoke("invoice", "import", "--record", "--file", str(csv))
    assert "already recorded on 2026-12-01 for I" in problem.stdout + problem.stderr
    assert result(invoke, "invoice", "show", "I")["paid"] == "6.00"


@pytest.mark.parametrize(
    ("page", "columns", "value"),
    [("limits", "limit", "500"), ("terms", "days", "30"), ("policies", "rate,grace", "1.2,7")],
)
def test_excel_partner_sheet(
    invoke: Invoke, tmp_path: Path, page: str, columns: str, value: str
) -> None:
    seed_open_order(invoke)
    sheet = tmp_path / "sheet.csv"
    cmd = ("partner", "import-" + page, "--file", str(sheet), "--record")
    sheet.write_text(f"code,{columns}\nCUS-1,{value}\n", encoding="utf-8-sig")
    assert invoke(*cmd).exit_code == 0
    sheet.write_text("code,wrong\n", encoding="utf-8-sig")
    assert "missing " + columns.split(",", 1)[0] in invoke(*cmd).stderr


def test_excel_payment_sheet(invoke: Invoke, desk_clock: FixedClock, tmp_path: Path) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    sheet = tmp_path / "sheet.csv"
    cmd = ("invoice", "import", "--file", str(sheet), "--record")
    sheet.write_text(
        "paid_on,amount,invoice,reference\n2026-12-01,1,I,caf\u00e9\n", encoding="utf-8-sig"
    )
    assert result(invoke, *cmd)["recorded"] == 1
    assert result(invoke, "invoice", "payments", "I")["payments"][0]["reference"] == "caf\u00e9"
    sheet.write_text("paid_on,invoice,reference\n", encoding="utf-8-sig")
    assert "missing amount" in invoke(*cmd).stderr


def test_only_calendar_dates(invoke: Invoke, desk_clock: FixedClock) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    for day in ("20261201", "2026-W48-2", "2026-02-29"):
        assert (
            "YYYY-MM-DD" in invoke("invoice", "pay", "I", "--amount", "1", "--paid-on", day).stderr
        )
    assert (
        "YYYY-MM-DD"
        in invoke(
            "invoice",
            "settle",
            "--customer",
            "CUS-1",
            "--amount",
            "1",
            "--paid-on",
            "20261201",
            "--dry-run",
        ).stderr
    )


def test_completed_events_cannot_be_in_the_future(invoke: Invoke, desk_clock: FixedClock) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    next_day = "2026-12-02"
    result(invoke, "invoice", "fee", "I", "--amount", "2", "--reason", "storage")
    for args in (
        ("fee", "I", "--amount", "1", "--reason", "fee", "--charged-on"),
        ("uncharge", "I", "--amount", "1", "--reason", "fee", "--reversed-on"),
        ("credit", "I", "--amount", "1", "--reason", "short", "--credited-on"),
        ("pay", "I", "--amount", "1", "--paid-on"),
        ("write-off", "I", "--reason", "closed", "--written-off-on"),
    ):
        assert "cannot be in the future" in invoke("invoice", *args, next_day).stderr
    assert "cannot be in the future" in invoke("lot", "received", "L-1", "--on", next_day).stderr
    assert (
        "cannot be in the future"
        in invoke("lot", "add", "--item", "MILK-1", "--code", "L-2", "--received", next_day).stderr
    )
    result(invoke, "invoice", "promise", "I", "--on", next_day)


def reports(invoke: Invoke, day: str) -> dict[str, str]:
    extra = {
        "partner credit-file": ["CUS-1"],
        "lot show": ["L-1"],
        "stock expiry": ["MILK-1", "--days", "120"],
        "invoice letter": ["I"],
        "invoice late-fees": ["--rate", "1"],
        "invoice write-off-candidates": ["--older-than", "5", "--reason", "old"],
    }
    pages = {}
    for name, command in leaf_commands():
        if not any(param.name == "as_of" for param in command.params):
            continue
        page = invoke("--json", *name.split(), *extra.get(name, []), "--as-of", day)
        assert page.exit_code == 0, (name, page.stderr, page.stdout)
        pages[name] = page.stdout
    assert len(pages) >= 55
    return pages


def test_every_dated_reader_keeps_the_closed_day(invoke: Invoke, desk_clock: FixedClock) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    before = reports(invoke, "2026-12-01")
    desk_clock.advance(days=1)
    result(invoke, "invoice", "pay", "I", "--amount", "3")
    result(invoke, "invoice", "credit", "I", "--amount", "2", "--reason", "short")
    result(invoke, "invoice", "fee", "I", "--amount", "1", "--reason", "extra")
    result(invoke, "invoice", "promise", "I", "--on", "2026-12-10")
    result(invoke, "invoice", "dispute", "I", "--reason", "check")
    result(invoke, "partner", "terms", "CUS-1", "--days", "30")
    result(invoke, "lot", "extend", "L-1", "--expires", "2027-02-15")
    result(invoke, "pick", "SO-1")
    result(invoke, "pack", "SO-1")
    result(invoke, "ship", "SO-1")
    desk_clock.advance(days=1)
    result(invoke, "invoice", "resolve", "I")
    result(invoke, "invoice", "write-off", "I", "--reason", "closed")
    after = reports(invoke, "2026-12-01")
    assert [page for page in before if before[page] != after[page]] == []
    argued = result(invoke, "report", "ar", "--as-of", "2026-12-02")
    assert argued["disputed_money"] == argued["open_money"] == "43.40"
    assert result(invoke, "report", "ar")["open_money"] == "0.00"


@pytest.mark.parametrize("paid", [False, True])
def test_quantity_corrections_post_only_the_difference(
    invoke: Invoke, desk_clock: FixedClock, *, paid: bool
) -> None:
    charge = november(invoke, desk_clock)["charges"][0]["id"]
    issue(invoke, "I", "--tax-percent", "14")
    if paid:
        result(invoke, "invoice", "pay", "I", "--amount", "54.04")
    desk_clock.advance(days=1)
    cmd = ("billing", "correct", charge, "--reason", "count", "--quantity")
    for units, delta, net, tax, owed, held in (
        ("8", "-9.48", "37.92", "5.31", "43.23", "10.81"),
        ("9", "4.74", "42.66", "5.97", "48.63", "5.41"),
        ("9", "0.00", "42.66", "5.97", "48.63", "5.41"),
        ("10", "4.74", "47.40", "6.64", "54.04", "0.00"),
    ):
        assert result(invoke, *cmd, units)["difference"] == delta
        show = result(invoke, "invoice", "show", "I")
        assert (show["net"], show["net_tax"]) == (net, tax)
        assert show["held_money"] == (held if paid else "0.00")
        if not paid:
            assert show["outstanding"] == owed
        assert result(invoke, "report", "aging")["open"] == show["outstanding"]
        assert result(invoke, "invoice", "statement", "I")["outstanding"] == show["outstanding"]
        assert result(invoke, "report", "ar", "--as-of", "2026-12-01")["open_money"] == (
            "0.00" if paid else "54.04"
        )


def test_storage_terms_reprice_immediately(invoke: Invoke, desk_clock: FixedClock) -> None:
    charge = november(invoke, desk_clock)["charges"][1]["id"]
    desk_clock.advance(days=1)
    for field, value, expected in (
        ("--free-days", "2", "45.20"),
        ("--discount", "10", "40.68"),
        ("--minimum", "42", "42.00"),
        ("--minimum", "0", "40.68"),
        ("--free-days", "0", "42.66"),
        ("--free-days", "2", "40.68"),
    ):
        result(invoke, "billing", "correct", charge, field, value, "--reason", "agreed terms")
        assert result(invoke, "report", "unbilled")["total"] == expected
    assert issue(invoke, "I")["total"] == "40.68"
    earlier = result(invoke, "report", "unbilled-age", "--as-of", "2026-12-01")
    assert sorted(row["amount"] for row in earlier["charges"]) == ["15.40", "32.00"]


def test_corrected_start_across_tariff(invoke: Invoke, desk_clock: FixedClock) -> None:
    charge = november(invoke, desk_clock)["charges"][0]["id"]
    cmd = ("billing", "correct", charge, "--reason", "placement", "--start")
    assert result(invoke, *cmd, "2026-11-16")["after"] == "30.00"
    assert result(invoke, *cmd, "2026-11-14")["after"] == "33.10"
    assert issue(invoke, "I")["total"] == "33.10"


def test_real_receipt_day_prices_handling_and_storage(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    desk_clock.set(datetime(2026, 11, 16, 12, tzinfo=timezone.utc))
    seed_open_order(invoke)
    for family, kind in (("handling", "receipt"), ("billing", "pick")):
        for start_day, price in (("2026-11-01", "0.11"), ("2026-11-15", "0.20")):
            assert (
                invoke(
                    family, "rate", "set", "--kind", kind, "--from", start_day, "--rate", price
                ).exit_code
                == 0
            )
    desk_clock.advance(days=15)
    assert result(invoke, "handling", "run", *PERIOD)["total"] == "2.00"
    result(invoke, "billing", "run", *PERIOD)
    result(invoke, "lot", "received", "L-1", "--on", "2026-11-14")
    assert result(invoke, "report", "unbilled")["total"] == "34.20"
    assert issue(invoke, "I")["total"] == "34.20"
    result(invoke, "lot", "received", "L-1", "--on", "2026-11-16")
    assert result(invoke, "invoice", "show", "I")["outstanding"] == "32.00"


def test_held_money_moves_without_a_second_cash_receipt(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    result(invoke, "invoice", "pay", "I", "--amount", "47.40")
    result(invoke, "invoice", "credit", "I", "--amount", "12", "--reason", "short")
    desk_clock.advance(days=31)
    december = ("--from", "2026-12-01", "--to", "2027-01-01")
    assert result(invoke, "billing", "run", *december)["total"] == "62.00"
    result(invoke, "invoice", "issue", "--number", "II", "--customer", "CUS-1", *december)
    assert result(invoke, "report", "ar")["open_money"] == "62.00"
    assert result(invoke, "report", "ar")["held_money"] == "12.00"
    result(invoke, "invoice", "apply", "I", "--to", "II", "--amount", "12")
    assert result(invoke, "invoice", "show", "II")["outstanding"] == "50.00"
    assert result(invoke, "invoice", "show", "I")["held_money"] == "0.00"
    assert result(invoke, "statement", "CUS-1")["outstanding"] == "50.00"
    assert result(invoke, "invoice", "payments")["count"] == 1


def test_before_and_after_void_are_distinct(invoke: Invoke, desk_clock: FixedClock) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    desk_clock.advance(days=1)
    result(invoke, "invoice", "void", "I", "--reason", "error")
    desk_clock.advance(days=1)
    issue(invoke, "IB")
    for day, expected in (("01", ["I"]), ("02", []), ("03", ["IB"])):
        rows = result(invoke, "report", "aging", "--as-of", "2026-12-" + day)["invoices"]
        assert [row["number"] for row in rows] == expected


def test_upgrade_of_an_existing_paid_and_disputed_book(tmp_path: Path, clock: FixedClock) -> None:
    stamp = "2026-03-02T09:00:00.000000+00:00"
    with Database.open(tmp_path / "book.db", create=True) as db:
        apply_migrations(db, clock=clock, migrations=MIGRATIONS[:29])
        with db.transaction() as tx:
            tx.execute(
                """INSERT INTO invoice (id,number,period_start,period_end,currency,total_cents,
              issued_at,created_at,updated_at,subtotal_cents,tax_basis_points,tax_cents)
              VALUES ('old','I','2026-02-01','2026-03-01','USD',11400,?,?,?,10000,1400,1400)""",
                (stamp, stamp, stamp),
            )
            tx.execute(
                """INSERT INTO invoice_payment
                (id,invoice_id,amount_cents,currency,paid_at,created_at,updated_at)
                VALUES ('p','old',5000,'USD',?,?,?)""",
                (stamp, stamp, stamp),
            )
            tx.execute(
                """INSERT INTO invoice_credit VALUES
                ('c','old',1140,'USD','damage',?,?,?)""",
                (stamp, stamp, stamp),
            )
            for day, action in [("03", "dispute"), ("04", "resolve")]:
                tx.execute(
                    """INSERT INTO audit_log (id,occurred_at,actor,action,entity,entity_id)
                  VALUES (?,?, 'desk',?, 'invoice','old')""",
                    (action, f"2026-03-{day}T09:00:00.000000+00:00", action),
                )
        assert apply_migrations(db, clock=clock, migrations=MIGRATIONS) == [30, 31, 32]
        tx = db.read()
        assert tx.query_all("PRAGMA foreign_key_check") == []
        bill = invoicing.require_by_number(tx, "I")
        assert balance.outstanding_of(tx, bill.id) == Money(5260)
        assert balance.taxable(tx, bill) == balance.Taxable(Money(9000), Money(1260))
        assert ar.open_bills(tx, as_of=date(2026, 3, 3))[0].disputed
        assert not ar.open_bills(tx, as_of=date(2026, 3, 4))[0].disputed


def test_dispute_share_rounds_halves_up() -> None:
    assert dispute_rate.DisputeMonth("2026-11", 32, 1, Money(1)).share == 313


def test_void_share_rounds_halves_up() -> None:
    assert void_rate.VoidMonth("2026-11", 32, 1, Money(1)).share == 313


def test_kind_share_keeps_its_denominator(
    invoke: Invoke, desk_clock: FixedClock, database: Database
) -> None:
    rates(invoke, desk_clock)
    assert (
        invoke(
            "handling", "rate", "set", "--kind", "receipt", "--rate", "1", "--from", "2026-10-01"
        ).exit_code
        == 0
    )
    result(invoke, "handling", "run", "--from", "2026-10-31", "--to", "2026-11-01")
    [(row, share)] = handling_share.shares(database.read())
    assert row.share == share == 10000


def test_rate_filter_rounds_the_decimal_half_point_up(invoke: Invoke) -> None:
    assert invoke("init").exit_code == 0
    page = result(invoke, "report", "tax-rate-bills", "--percent", "14.005")
    assert page["basis_points"] == 1401


def test_tax_and_credit_reports_agree(invoke: Invoke, desk_clock: FixedClock) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I", "--tax-percent", "14")
    result(invoke, "invoice", "credit", "I", "--amount", "11.40", "--reason", "damage")
    assert result(invoke, "report", "credit-mix")["credited"] == "11.40"
    assert result(invoke, "report", "allowances")["total"] == "11.40"
    assert (
        result(invoke, "report", "tax-rate-bills", "--percent", "13.995")["bills"][0]["tax"]
        == "5.24"
    )


def test_credit_mix_leaves_out_a_void_with_credit_history(
    invoke: Invoke, desk_clock: FixedClock, database: Database
) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    result(invoke, "invoice", "credit", "I", "--amount", "11.40", "--reason", "damage")
    # Older books can contain a void that still has a credit record.
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET voided_at=issued_at, void_reason='wrong'")
    assert credit_mix.by_reason(database.read()) == []
    issue(invoke, "II")
    assert result(invoke, "report", "credit-mix")["share_basis_points"] == 0
    assert result(invoke, "report", "allowances")["total"] == "0.00"


@pytest.mark.parametrize("early", [True, False])
def test_a_receipt_correction_moves_only_its_own_units(
    invoke: Invoke, desk_clock: FixedClock, *, early: bool
) -> None:
    desk_clock.set(datetime(2026, 11, 16, 12, tzinfo=timezone.utc))
    seed_open_order(invoke)
    for day, price in (("2026-11-01", "0.11"), ("2026-11-15", "0.20")):
        assert (
            invoke(
                "handling", "rate", "set", "--kind", "receipt", "--rate", price, "--from", day
            ).exit_code
            == 0
        )
    assert (
        invoke(
            "receipt", "add", "--number", "DN-2", "--supplier", "SUP-1", "--customer", "CUS-1"
        ).exit_code
        == 0
    )
    for quantity, lot in [("1", "L-2"), ("3", "L-3")]:
        assert (
            invoke(
                "receipt",
                "add-line",
                "DN-2",
                "--item",
                "MILK-1",
                "--lot",
                lot,
                "--quantity",
                quantity,
                "--expires",
                "2027-01-15",
            ).exit_code
            == 0
        )
    assert invoke("receipt", "post", "DN-2").exit_code == 0
    desk_clock.advance(days=15)
    correction = ("lot", "received", "L-2", "--on", "2026-11-14")
    if early:
        result(invoke, *correction)
    result(invoke, "handling", "run", *PERIOD)
    if not early:
        result(invoke, *correction)
    amounts = sorted(row["amount"] for row in result(invoke, "handling", "show")["charges"])
    assert amounts == ["0.71", "2.00"]
    assert issue(invoke, "I")["total"] == "2.71"
    assert result(invoke, "report", "handling-month")["months"][0]["month"] == "2026-11"


def test_reports_and_csv_preserve_both_held_and_open_money(
    invoke: Invoke, desk_clock: FixedClock, tmp_path: Path
) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    result(invoke, "invoice", "pay", "I", "--amount", "47.40")
    result(invoke, "invoice", "credit", "I", "--amount", "12", "--reason", "wrong")
    assert result(invoke, "partner", "show", "CUS-1")["account"]["held_money"] == "12.00"
    assert result(invoke, "statement", "CUS-1")["outstanding"] == "0.00"
    for cmd, page in [
        (("aging", "--by-customer"), "customers"),
        (("balances",), "customers"),
        (("revenue",), "months"),
    ]:
        report = result(invoke, "report", *cmd)
        if cmd[0] == "aging":
            assert report[page] == []
            assert report["held_only"] == {"CUS-1": "12.00"}
        else:
            row = report[page][0]
            assert (row["open"], row["held_money"]) == ("0.00", "12.00")
        out = tmp_path / (cmd[0] + ".csv")
        assert invoke("report", *cmd, "--csv", str(out)).exit_code == 0
        assert out.read_text(encoding="utf-8-sig").splitlines()[1].endswith(",12.00")
    month = result(invoke, "report", "bill-unpaid-month")["months"][0]
    assert (month["unpaid"], month["held_money"]) == ("0.00", "12.00")


def test_two_months_reconcile_the_original_customer_example(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    rates(invoke, desk_clock)
    desk_clock.advance(days=5)
    days = ("--from", "2026-11-01", "--to", "2026-11-05")
    charge = result(invoke, "billing", "run", *days)["charges"][0]["id"]
    result(invoke, "billing", "correct", charge, "--minimum", "351.25", "--reason", "agreement")
    result(invoke, "partner", "terms", "CUS-1", "--days", "7")
    bill = result(
        invoke,
        "invoice",
        "issue",
        "--number",
        "I",
        "--customer",
        "CUS-1",
        "--tax-percent",
        "14",
        *days,
    )
    assert bill["total"] == "400.43"
    pages = [
        (("report", "aging"), "open"),
        (("report", "ar"), "open_money"),
        (("partner", "credit-file", "CUS-1"), "open"),
    ]
    desk_clock.advance(days=1)
    closed = ("--as-of", "2026-11-05")
    for page, field in pages:
        assert result(invoke, *page, *closed)[field] == "400.43"
    future = invoke(
        "invoice",
        "write-off-candidates",
        "--older-than",
        "5",
        "--reason",
        "late",
        "--as-of",
        "2027-02-01",
        "--record",
    )
    assert "cannot be in the future" in future.stderr
    desk_clock.advance(days=26)
    result(invoke, "invoice", "pay", "I", "--amount", "150", "--reference", "bank")
    result(invoke, "invoice", "credit", "I", "--amount", "10", "--reason", "short")
    for page, field in pages:
        assert result(invoke, *page, *closed)[field] == "400.43"
        assert result(invoke, *page, "--as-of", "2026-12-02")[field] == "240.43"
    result(invoke, "invoice", "pay", "I", "--amount", "240.43")
    result(invoke, "invoice", "credit", "I", "--amount", "12", "--reason", "damaged")
    assert result(invoke, "invoice", "show", "I")["held_money"] == "12.00"
    assert result(invoke, "invoice", "refund", "I", "--amount", "12")["outstanding"] == "0.00"


def test_warehouse_midnight_closes_the_cash_and_the_bill_together(
    invoke: Invoke, desk_clock: FixedClock, database: Database
) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours=3")
    desk_clock.set(datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc))
    payment = result(invoke, "invoice", "pay", "I", "--amount", "2", "--reference", "T")
    assert result(invoke, "report", "ar", "--as-of", "2026-12-31")["open_money"] == "47.40"
    assert result(invoke, "report", "ar")["open_money"] == "45.40"
    assert "2027-01-01" in invoke("invoice", "pay", "I", "--amount", "1", "--reference", "T").stderr
    assert result(invoke, "report", "paid-month")["months"][0]["month"] == "2027-01"
    assert result(invoke, "report", "cash")["months"][0]["month"] == "2027-01"
    cash = ("report", "cash", "--since", "2027-01")
    assert result(invoke, *cash, "--by-customer")["customers"][0]["received"] == "2.00"
    assert result(invoke, *cash, "--customer", "CUS-1")["received"] == "2.00"
    desk_clock.advance(days=2)
    result(invoke, "invoice", "cancel", payment["id"], "--reason", "wrong", "--on", "2027-01-02")
    assert result(invoke, "report", "ar", "--as-of", "2027-01-01")["open_money"] == "45.40"
    assert result(invoke, "report", "ar", "--as-of", "2027-01-02")["open_money"] == "47.40"
    assert result(invoke, *cash, "--by-customer")["customers"][0]["received"] == "0.00"


def test_the_handling_total_retains_every_cent_across_large_months(
    invoke: Invoke, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed_open_order(invoke)
    months = [
        handling_kind_month.KindMonth(f"2026-{m:02d}", "receipt", 1, 1000, Money(MAX_CENTS - 1))
        for m in range(1, 11)
    ]
    monkeypatch.setattr(handling_kind_month, "by_month", lambda _tx: months)
    page = invoke("report", "handling-month")
    assert page.exit_code == 0
    assert "99999999999999.90 charged" in page.stdout


def test_a_reference_follows_the_customer_between_bills(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    november(invoke, desk_clock)
    issue(invoke, "I")
    result(invoke, "invoice", "pay", "I", "--amount", "1", "--reference", "T1")
    assert (
        invoke(
            "partner", "add", "--code", "CUS-2", "--name", "Cafe", "--role", "customer"
        ).exit_code
        == 0
    )
    assert (
        invoke(
            "receipt", "add", "--number", "DN-2", "--supplier", "SUP-1", "--customer", "CUS-2"
        ).exit_code
        == 0
    )
    assert (
        invoke(
            "receipt",
            "add-line",
            "DN-2",
            "--item",
            "MILK-1",
            "--quantity",
            "10",
            "--lot",
            "L-2",
            "--expires",
            "2027-01-15",
        ).exit_code
        == 0
    )
    assert invoke("receipt", "post", "DN-2").exit_code == 0
    assert (
        invoke(
            "handling", "rate", "set", "--kind", "receipt", "--rate", "1", "--from", "2026-12-01"
        ).exit_code
        == 0
    )
    desk_clock.advance(days=31)
    december = ("--from", "2026-12-01", "--to", "2027-01-01")
    result(invoke, "billing", "run", *december)
    assert result(invoke, "handling", "run", *december)["total"] == "10.00"
    for code, number in [("CUS-1", "II"), ("CUS-2", "III")]:
        result(invoke, "invoice", "issue", "--customer", code, "--number", number, *december)
    args = ("--amount", "2", "--reference", "T1")
    assert "already recorded on 2026-12-01 for I" in invoke("invoice", "pay", "II", *args).stderr
    assert result(invoke, "invoice", "pay", "III", *args)["amount"] == "2.00"


def test_free_days_start_when_the_stock_is_there(invoke: Invoke, desk_clock: FixedClock) -> None:
    desk_clock.set(datetime(2026, 11, 16, 12, tzinfo=timezone.utc))
    seed_open_order(invoke)
    result(
        invoke, "billing", "rate", "set", "--kind", "pick", "--rate", "0.20", "--from", "2026-11-01"
    )
    desk_clock.advance(days=15)
    priced = result(invoke, "billing", "run", *PERIOD)
    assert priced["total"] == "29.00"
    cmd = ("billing", "correct", priced["charges"][0]["id"], "--reason", "count")
    assert result(invoke, *cmd, "--quantity", "8")["after"] == "23.20"
    assert result(invoke, *cmd, "--free-days", "2")["after"] == "20.80"
    assert issue(invoke, "I")["total"] == "20.80"


def test_a_late_tariff_discount_reprices_only_unbilled_charges(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    priced = november(invoke, desk_clock)
    desk_clock.advance(days=1)
    tier = ("billing", "rate", "tier", "--kind", "pick", "--from")
    changed = result(invoke, *tier, "2026-11-15", "--rate", "0.15")
    assert changed["repriced"] == [priced["charges"][1]["id"]]
    assert result(invoke, "report", "unbilled")["total"] == "39.40"
    assert issue(invoke, "I")["total"] == "39.40"
    assert result(invoke, *tier, "2026-10-01", "--rate", "0.05")["repriced"] == []
    assert result(invoke, "invoice", "show", "I")["outstanding"] == "39.40"


def test_an_arrival_correction_keeps_the_later_transfer_day(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    desk_clock.set(datetime(2026, 11, 16, 12, tzinfo=timezone.utc))
    seed_open_order(invoke)
    for day, price in (("2026-11-01", "0.11"), ("2026-11-15", "0.20")):
        result(invoke, "billing", "rate", "set", "--kind", "pick", "--rate", price, "--from", day)
    assert (
        invoke(
            "location",
            "add",
            "--code",
            "B-01-01",
            "--aisle",
            "2",
            "--bay",
            "1",
            "--level",
            "1",
            "--capacity",
            "100",
        ).exit_code
        == 0
    )
    desk_clock.advance(days=4)
    result(
        invoke,
        "stock",
        "move",
        "--item",
        "MILK-1",
        "--lot",
        "L-1",
        "--quantity",
        "4",
        "--from",
        "A-01-01",
        "--to",
        "B-01-01",
    )
    desk_clock.advance(days=11)
    assert result(invoke, "billing", "run", *PERIOD)["total"] == "29.00"
    result(invoke, "lot", "received", "L-1", "--on", "2026-11-14")
    assert result(invoke, "report", "unbilled")["total"] == "33.10"
    assert issue(invoke, "I")["total"] == "33.10"


def test_limit_and_late_fees_follow_the_corrected_bill(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    charge = november(invoke, desk_clock)["charges"][0]["id"]
    result(invoke, "partner", "terms", "CUS-1", "--days", "7")
    result(invoke, "partner", "credit-limit", "CUS-1", "--amount", "50")
    issue(invoke, "I", "--tax-percent", "14")
    desk_clock.advance(days=37)
    quote = ("invoice", "late-fees", "--rate", "1")
    account = ("partner", "show", "CUS-1")
    file = ("partner", "credit-file", "CUS-1")
    assert result(invoke, *account)["account"]["over_limit"] is True
    result(invoke, "billing", "correct", charge, "--quantity", "8", "--reason", "count")
    assert result(invoke, *quote)["total"] == "0.43"
    assert (
        result(invoke, *account)["account"]["headroom"]
        == result(invoke, *file)["headroom"]
        == "6.77"
    )
    result(invoke, "invoice", "pay", "I", "--amount", "43.23")
    assert (
        result(invoke, *account)["account"]["headroom"]
        == result(invoke, *file)["headroom"]
        == "50.00"
    )
    result(invoke, "invoice", "credit", "I", "--amount", "12", "--reason", "short")
    assert (
        result(invoke, *account)["account"]["headroom"]
        == result(invoke, *file)["headroom"]
        == "50.00"
    )
    assert (
        result(invoke, *account)["account"]["held_money"]
        == result(invoke, *file)["held_money"]
        == "12.00"
    )
    assert result(invoke, *quote)["quotes"] == []
