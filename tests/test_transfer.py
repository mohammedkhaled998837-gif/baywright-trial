"""Exporting and importing records as CSV, including the rows that stop an import."""

from __future__ import annotations

import pytest

from baywright.clock import FixedClock
from baywright.csvio import read_csv, write_csv
from baywright.db.connection import Database
from baywright.errors import InputError
from baywright.ids import CounterIdFactory
from baywright.quantity import Quantity
from baywright.scaled import decimals_for
from baywright.spec.base import validate_spec
from baywright.spec.item import ItemSpec
from baywright.spec.location import LocationSpec
from baywright.spec.partner import PartnerSpec
from baywright.store import items as item_store
from baywright.store import locations as location_store
from baywright.store import partners as partner_store
from baywright.transfer import (
    ITEM_COLUMNS,
    LOCATION_COLUMNS,
    PARTNER_COLUMNS,
    ImportResult,
    export_rows,
    import_text,
)

ITEM_HEADER = ",".join(ITEM_COLUMNS)
MILK_ROW = ["MILK-1", "Milk 1L", "each", "standard", "ambient", "", "", "30", "active"]


def add_item(
    database: Database, clock: FixedClock, ids: CounterIdFactory, *, sku: str, name: str
) -> None:
    spec = validate_spec(ItemSpec, sku=sku, name=name, shelf_life_days=30)
    with database.transaction() as tx:
        item_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def run_import(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    kind: str,
    text: str,
    apply: bool = True,
) -> ImportResult:
    with database.transaction() as tx:
        return import_text(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            kind=kind,
            text=text,
            source="test.csv",
            apply=apply,
        )


def test_items_export_as_a_header_and_one_row_per_item(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    add_item(database, clock, ids, sku="MILK-1", name="Milk 1L")
    add_item(database, clock, ids, sku="BREAD-1", name="Bread")
    document = export_rows(database.read(), "items")
    lines = document.splitlines()
    assert lines[0] == ITEM_HEADER
    assert len(lines) == 3
    assert lines[1].startswith("BREAD-1,Bread,")
    assert "30" in lines[1]


def test_a_clean_file_is_imported(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    text = write_csv(ITEM_COLUMNS, [MILK_ROW])
    result = run_import(database, clock, ids, kind="items", text=text)
    assert result.accepted
    assert result.imported == 1
    with database.transaction() as tx:
        assert item_store.require_by_sku(tx, "MILK-1").name == "Milk 1L"


def test_a_bad_row_is_reported_with_its_line_and_nothing_is_written(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    text = write_csv(
        ITEM_COLUMNS,
        [MILK_ROW, ["BAD SKU", "Bread", "each", "standard", "ambient", "", "", "5", "active"]],
    )
    result = run_import(database, clock, ids, kind="items", text=text)
    assert not result.accepted
    assert result.imported == 0
    assert [problem.line for problem in result.problems] == [3]
    with database.transaction() as tx:
        assert item_store.find_by_sku(tx, "MILK-1") is None


def test_a_dry_run_reports_without_writing(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    text = write_csv(ITEM_COLUMNS, [MILK_ROW])
    result = run_import(database, clock, ids, kind="items", text=text, apply=False)
    assert result.accepted
    assert result.imported == 0
    with database.transaction() as tx:
        assert item_store.find_by_sku(tx, "MILK-1") is None


def test_a_header_that_does_not_match_is_refused() -> None:
    with pytest.raises(InputError) as caught:
        read_csv("sku,nome\nMILK-1,Milk\n", ITEM_COLUMNS, source="test.csv")
    assert caught.value.details["found"] == ["sku", "nome"]


def test_a_row_with_the_wrong_number_of_values_is_refused() -> None:
    with pytest.raises(InputError) as caught:
        read_csv(f"{ITEM_HEADER}\nMILK-1,Milk\n", ITEM_COLUMNS, source="test.csv")
    assert caught.value.details["line"] == 2


def test_locations_and_partners_round_trip(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with database.transaction() as tx:
        partner_store.create(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            spec=validate_spec(PartnerSpec, code="SUP-1", name="Nile Dairy", roles=("supplier",)),
        )
        location_store.create(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            spec=validate_spec(
                LocationSpec,
                code="A-01-01",
                aisle=1,
                bay=1,
                level=1,
                capacity=Quantity.parse("100"),
            ),
        )
    partners = export_rows(database.read(), "partners")
    locations = export_rows(database.read(), "locations")
    assert "SUP-1,Nile Dairy,supplier,,active" in partners
    assert "A-01-01,pick,1,1,1,100,1,no,yes,,active" in locations


def test_an_unknown_kind_is_refused_at_both_ends(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """Export and import name their kinds, and neither guesses at a new one."""
    with database.transaction() as tx:
        with pytest.raises(InputError, match="nothing to export"):
            export_rows(tx, "widgets")
        with pytest.raises(InputError, match="cannot be imported"):
            import_text(
                tx, ids=ids, clock=clock, actor="tester", kind="widgets", text="", source="f.csv"
            )


def test_a_location_row_with_a_bad_number_is_reported(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """`aisle` is a whole number, and a file that says otherwise is refused by line."""
    text = write_csv(
        LOCATION_COLUMNS,
        [["A-01-01", "pick", "one", "1", "1", "100", "1", "no", "no", "", "active"]],
    )
    result = run_import(database, clock, ids, kind="locations", text=text)
    assert [problem.field for problem in result.problems] == ["aisle"]
    assert "whole number" in result.problems[0].problem


def test_a_location_row_with_a_bad_flag_is_reported(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """Mixing is yes or no; "maybe" is not a rule the warehouse can apply."""
    text = write_csv(
        LOCATION_COLUMNS,
        [["A-01-01", "pick", "1", "1", "1", "100", "1", "maybe", "no", "", "active"]],
    )
    result = run_import(database, clock, ids, kind="locations", text=text)
    assert [problem.field for problem in result.problems] == ["allow_mixed_items"]
    assert "yes or no" in result.problems[0].problem


def test_a_partner_row_with_an_unknown_role_is_reported(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """A role the program does not know is a row to fix, not a role to invent."""
    text = write_csv(
        PARTNER_COLUMNS, [["SUP-1", "Nile Dairy", "supplier|wholesaler", "", "active"]]
    )
    result = run_import(database, clock, ids, kind="partners", text=text)
    assert [problem.field for problem in result.problems] == ["roles"]
    assert "not a partner role" in result.problems[0].problem


def test_a_code_that_appears_twice_in_the_file_is_reported(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """The second row would fail on the first one's record, so it is caught first."""
    text = write_csv(ITEM_COLUMNS, [MILK_ROW, MILK_ROW])
    result = run_import(database, clock, ids, kind="items", text=text)
    assert [problem.line for problem in result.problems] == [3]
    assert "appears twice" in result.problems[0].problem


def test_a_record_the_warehouse_already_holds_is_reported(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """Importing the same catalogue twice says so instead of failing on a constraint."""
    add_item(database, clock, ids, sku="MILK-1", name="Milk 1L")
    result = run_import(
        database, clock, ids, kind="items", text=write_csv(ITEM_COLUMNS, [MILK_ROW])
    )
    assert [problem.line for problem in result.problems] == [2]
    assert "already" in result.problems[0].problem


def test_a_scale_below_ten_has_no_decimal_places() -> None:
    """A scale is 10, 100 or 1000; anything smaller cannot show a decimal."""
    assert decimals_for(1000) == 3
    with pytest.raises(InputError, match="at least ten"):
        decimals_for(1)
