"""Moving records in and out of a file: the columns, the export, the import.

Each record kind names its columns once. Export reads the warehouse and renders
those columns; import validates a whole file before writing any of it, because a
half-imported catalogue is worse than a refused one - the operator would have to
work out which rows landed. Every row that fails is reported with its line
number, so one pass over the file fixes all of them.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock
from baywright.csvio import read_csv, write_csv
from baywright.db.connection import Transaction
from baywright.errors import BaywrightError, InputError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import PartnerRole
from baywright.spec.item import ItemSpec
from baywright.spec.location import LocationSpec
from baywright.spec.partner import PartnerSpec
from baywright.store import items as item_store
from baywright.store import locations as location_store
from baywright.store import partners as partner_store

ITEM_COLUMNS: Final[tuple[str, ...]] = (
    "sku",
    "name",
    "uom",
    "handling_class",
    "storage_requirement",
    "weight_grams",
    "units_per_case",
    "shelf_life_days",
    "status",
)
LOCATION_COLUMNS: Final[tuple[str, ...]] = (
    "code",
    "kind",
    "aisle",
    "bay",
    "level",
    "capacity",
    "max_lots",
    "allow_mixed_items",
    "allow_mixed_lots",
    "storage_requirement",
    "status",
)
PARTNER_COLUMNS: Final[tuple[str, ...]] = ("code", "name", "roles", "email", "status")
LOT_COLUMNS: Final[tuple[str, ...]] = (
    "code",
    "item_sku",
    "supplier_code",
    "received_at",
    "expires_at",
    "status",
)
STOCK_COLUMNS: Final[tuple[str, ...]] = ("item_sku", "lot_code", "location_code", "quantity")
RECEIPT_COLUMNS: Final[tuple[str, ...]] = (
    "number",
    "supplier_code",
    "status",
    "expected_at",
    "posted_at",
    "lines",
)
ORDER_COLUMNS: Final[tuple[str, ...]] = (
    "number",
    "customer_code",
    "status",
    "requested_at",
    "created_at",
    "lines",
)
INVOICE_COLUMNS: Final[tuple[str, ...]] = (
    "number",
    "customer_code",
    "period_start",
    "period_end",
    "issued_at",
    "total",
    "currency",
)
PAYMENT_COLUMNS: Final[tuple[str, ...]] = (
    "invoice_number",
    "amount",
    "currency",
    "reference",
    "paid_at",
)
COUNT_COLUMNS: Final[tuple[str, ...]] = (
    "number",
    "location_code",
    "status",
    "posted_at",
    "lines",
    "variance",
)
MOVE_COLUMNS: Final[tuple[str, ...]] = (
    "occurred_at",
    "kind",
    "item_sku",
    "lot_code",
    "location_code",
    "quantity",
    "reference",
)
CREDIT_COLUMNS: Final[tuple[str, ...]] = (
    "invoice_number",
    "amount",
    "currency",
    "reason",
    "credited_at",
)

EXPORT_COLUMNS: Final[dict[str, tuple[str, ...]]] = {
    "items": ITEM_COLUMNS,
    "locations": LOCATION_COLUMNS,
    "partners": PARTNER_COLUMNS,
    "lots": LOT_COLUMNS,
    "stock": STOCK_COLUMNS,
    "receipts": RECEIPT_COLUMNS,
    "orders": ORDER_COLUMNS,
    "invoices": INVOICE_COLUMNS,
    "credits": CREDIT_COLUMNS,
    "payments": PAYMENT_COLUMNS,
    "movements": MOVE_COLUMNS,
    "counts": COUNT_COLUMNS,
}

IMPORT_KINDS: Final[tuple[str, ...]] = ("items", "locations", "partners")

TRUE_WORDS: Final[frozenset[str]] = frozenset({"1", "true", "yes", "y"})
FALSE_WORDS: Final[frozenset[str]] = frozenset({"0", "false", "no", "n", ""})
ROLE_SEPARATOR: Final[str] = "|"
ROLE_VALUES: Final[frozenset[str]] = frozenset(role.value for role in PartnerRole)


@dataclass(frozen=True, slots=True)
class RowProblem:
    """One thing wrong with one row of an imported file."""

    line: int
    field: str
    problem: str


@dataclass(frozen=True, slots=True)
class ImportResult:
    """What an import did, or why it did nothing.

    ``validated`` counts the rows that passed every check, so a dry run can say
    how much it would have imported without claiming it imported anything.
    """

    kind: str
    validated: int
    imported: int
    problems: tuple[RowProblem, ...]

    @property
    def accepted(self) -> bool:
        """Whether the file was applied."""
        return not self.problems


def _blank(value: str | None) -> str | None:
    """A CSV cell that means "no value" is an absent value, not an empty string."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _integer(value: str, *, field: str) -> int:
    try:
        return int(value.strip())
    except ValueError as exc:
        raise InputError("value is not a whole number", field=field, value=value) from exc


def _optional_integer(row: dict[str, str], field: str) -> int | None:
    value = _blank(row.get(field))
    return None if value is None else _integer(value, field=field)


def _flag(value: str, *, field: str) -> bool:
    cleaned = value.strip().lower()
    if cleaned in TRUE_WORDS:
        return True
    if cleaned in FALSE_WORDS:
        return False
    raise InputError("value is not yes or no", field=field, value=value)


def export_rows(tx: Transaction, kind: str) -> str:
    """Render one kind of record as a CSV document."""
    if kind not in EXPORT_COLUMNS:
        raise InputError("there is nothing to export under that name", kind=kind)
    columns = EXPORT_COLUMNS[kind]
    rows = _EXPORTERS[kind](tx)
    return write_csv(columns, rows)


Cell = Callable[[sqlite3.Row], str]


def _text(column: str) -> Cell:
    """One column as text, empty when the value is null."""
    return lambda row: "" if row[column] is None else str(row[column])


def _yes_no(column: str) -> Cell:
    """A stored boolean as the yes/no an operator reads in a spreadsheet."""
    return lambda row: "yes" if int(row[column]) else "no"


def _quantity(column: str) -> Cell:
    """A milli-unit column as the decimal an operator writes back."""
    return lambda row: Quantity(int(row[column])).format()


def _roles(column: str) -> Cell:
    """A stored role list as the separator-joined cell the import expects."""
    return lambda row: ROLE_SEPARATOR.join(json.loads(str(row[column])))


def _table(
    tx: Transaction, statement: str, columns: tuple[tuple[str, Cell], ...]
) -> list[list[str]]:
    """Read one statement and render each row as the cells its columns expect."""
    return [[cell(row) for _, cell in columns] for row in tx.query_all(statement)]


def _export_items(tx: Transaction) -> list[list[str]]:
    return _table(
        tx,
        "SELECT sku, name, uom, handling_class, storage_requirement, weight_grams, "
        "units_per_case, shelf_life_days, status FROM item ORDER BY sku",
        tuple((column, _text(column)) for column in ITEM_COLUMNS),
    )


def _export_locations(tx: Transaction) -> list[list[str]]:
    cells = {column: _text(column) for column in LOCATION_COLUMNS}
    cells.update(
        {
            "capacity": _quantity("capacity_milli"),
            "allow_mixed_items": _yes_no("allow_mixed_items"),
            "allow_mixed_lots": _yes_no("allow_mixed_lots"),
        }
    )
    return _table(
        tx,
        "SELECT code, kind, aisle, bay, level, capacity_milli, max_lots, allow_mixed_items, "
        "allow_mixed_lots, storage_requirement, status FROM location "
        "ORDER BY aisle, bay, level, code",
        tuple((column, cells[column]) for column in LOCATION_COLUMNS),
    )


def _export_partners(tx: Transaction) -> list[list[str]]:
    cells = {column: _text(column) for column in PARTNER_COLUMNS}
    cells["roles"] = _roles("roles")
    return _table(
        tx,
        "SELECT code, name, roles, email, status FROM partner ORDER BY code",
        tuple((column, cells[column]) for column in PARTNER_COLUMNS),
    )


def _export_lots(tx: Transaction) -> list[list[str]]:
    cells = {column: _text(column) for column in LOT_COLUMNS}
    cells["supplier_code"] = _text("supplier_code")
    return _table(
        tx,
        "SELECT lot.code AS code, item.sku AS sku, partner.code AS supplier_code, "
        "lot.received_at AS received_at, lot.expires_at AS expires_at, lot.status AS status "
        "FROM lot JOIN item ON item.id = lot.item_id "
        "LEFT JOIN partner ON partner.id = lot.supplier_id ORDER BY item.sku, lot.code",
        tuple((column, cells[column]) for column in LOT_COLUMNS),
    )


def _export_stock(tx: Transaction) -> list[list[str]]:
    return _table(
        tx,
        "SELECT item.sku AS sku, lot.code AS lot_code, location.code AS location_code, "
        "held.quantity_milli AS quantity_milli "
        "FROM stock_on_hand held JOIN item ON item.id = held.item_id "
        "LEFT JOIN lot ON lot.id = held.lot_id "
        "LEFT JOIN location ON location.id = held.location_id "
        "ORDER BY item.sku, lot.code, location.code",
        (
            ("item_sku", _text("sku")),
            ("lot_code", _text("lot_code")),
            ("location_code", _text("location_code")),
            ("quantity", _quantity("quantity_milli")),
        ),
    )


def _export_receipts(tx: Transaction) -> list[list[str]]:
    cells = {column: _text(column) for column in RECEIPT_COLUMNS}
    cells["lines"] = _text("lines")
    return _table(
        tx,
        "SELECT receipt.number AS number, COALESCE(partner.code, '') AS supplier_code, "
        "receipt.status AS status, receipt.expected_at AS expected_at, "
        "receipt.posted_at AS posted_at, "
        "(SELECT COUNT(*) FROM receipt_line line WHERE line.receipt_id = receipt.id) AS lines "
        "FROM receipt LEFT JOIN partner ON partner.id = receipt.supplier_id "
        "ORDER BY receipt.created_at, receipt.number",
        tuple((column, cells[column]) for column in RECEIPT_COLUMNS),
    )


def _export_orders(tx: Transaction) -> list[list[str]]:
    cells = {column: _text(column) for column in ORDER_COLUMNS}
    return _table(
        tx,
        "SELECT outbound_order.number AS number, COALESCE(partner.code, '') AS customer_code, "
        "outbound_order.status AS status, outbound_order.requested_at AS requested_at, "
        "outbound_order.created_at AS created_at, "
        "(SELECT COUNT(*) FROM order_line line WHERE line.order_id = outbound_order.id) AS lines "
        "FROM outbound_order LEFT JOIN partner ON partner.id = outbound_order.customer_id "
        "ORDER BY outbound_order.created_at, outbound_order.number",
        tuple((column, cells[column]) for column in ORDER_COLUMNS),
    )


def _export_invoices(tx: Transaction) -> list[list[str]]:
    cells = {column: _text(column) for column in INVOICE_COLUMNS}
    cells["total"] = _money("total_cents")
    return _table(
        tx,
        "SELECT invoice.number AS number, COALESCE(partner.code, '') AS customer_code, "
        "invoice.period_start AS period_start, invoice.period_end AS period_end, "
        "invoice.issued_at AS issued_at, invoice.total_cents AS total_cents, "
        "invoice.currency AS currency "
        "FROM invoice LEFT JOIN partner ON partner.id = invoice.customer_id "
        "ORDER BY invoice.issued_at, invoice.number",
        tuple((column, cells[column]) for column in INVOICE_COLUMNS),
    )


def _export_credits(tx: Transaction) -> list[list[str]]:
    cells = {column: _text(column) for column in CREDIT_COLUMNS}
    cells["amount"] = _money("amount_cents")
    return _table(
        tx,
        "SELECT invoice.number AS invoice_number, credit.amount_cents AS amount_cents, "
        "credit.currency AS currency, credit.reason AS reason, credit.credited_at AS credited_at "
        "FROM invoice_credit credit JOIN invoice ON invoice.id = credit.invoice_id "
        "ORDER BY credit.credited_at, credit.id",
        tuple((column, cells[column]) for column in CREDIT_COLUMNS),
    )


def _export_payments(tx: Transaction) -> list[list[str]]:
    cells = {column: _text(column) for column in PAYMENT_COLUMNS}
    cells["amount"] = _money("amount_cents")
    return _table(
        tx,
        "SELECT invoice.number AS invoice_number, payment.amount_cents AS amount_cents, "
        "payment.currency AS currency, COALESCE(payment.reference, '') AS reference, "
        "payment.paid_at AS paid_at "
        "FROM invoice_payment payment JOIN invoice ON invoice.id = payment.invoice_id "
        "ORDER BY payment.paid_at, payment.id",
        tuple((column, cells[column]) for column in PAYMENT_COLUMNS),
    )


def _export_counts(tx: Transaction) -> list[list[str]]:
    cells = {column: _text(column) for column in COUNT_COLUMNS}
    cells["variance"] = _quantity("variance_milli")
    return _table(
        tx,
        "SELECT count_doc.number AS number, COALESCE(location.code, '') AS location_code, "
        "count_doc.status AS status, count_doc.posted_at AS posted_at, "
        "(SELECT COUNT(*) FROM cycle_count_line line WHERE line.count_id = count_doc.id) AS lines, "
        "COALESCE((SELECT SUM(COALESCE(line.counted_milli, line.expected_milli) "
        "- line.expected_milli) FROM cycle_count_line line "
        "WHERE line.count_id = count_doc.id), 0) AS variance_milli "
        "FROM cycle_count count_doc LEFT JOIN location ON location.id = count_doc.location_id "
        "ORDER BY count_doc.created_at, count_doc.number",
        tuple((column, cells[column]) for column in COUNT_COLUMNS),
    )


def _export_movements(tx: Transaction) -> list[list[str]]:
    cells = {column: _text(column) for column in MOVE_COLUMNS}
    cells["quantity"] = _quantity("quantity_milli")
    cells["reference"] = _text("reference")
    return _table(
        tx,
        "SELECT move.occurred_at AS occurred_at, move.kind AS kind, item.sku AS item_sku, "
        "COALESCE(lot.code, '') AS lot_code, COALESCE(location.code, '') AS location_code, "
        "move.quantity_milli AS quantity_milli, "
        "move.reference_type || ':' || move.reference_id AS reference "
        "FROM stock_move move "
        "JOIN item ON item.id = move.item_id "
        "LEFT JOIN lot ON lot.id = move.lot_id "
        "LEFT JOIN location ON location.id = move.location_id "
        "ORDER BY move.occurred_at, move.id",
        tuple((column, cells[column]) for column in MOVE_COLUMNS),
    )


def _money(column: str) -> Cell:
    """A cent column as the decimal an operator reads in a spreadsheet."""
    return lambda row: Money(int(row[column])).format()


_EXPORTERS = {
    "items": _export_items,
    "locations": _export_locations,
    "partners": _export_partners,
    "lots": _export_lots,
    "stock": _export_stock,
    "receipts": _export_receipts,
    "orders": _export_orders,
    "invoices": _export_invoices,
    "credits": _export_credits,
    "payments": _export_payments,
    "movements": _export_movements,
    "counts": _export_counts,
}


def _item_spec(row: dict[str, str]) -> ItemSpec:
    return validate_spec(
        ItemSpec,
        sku=row["sku"],
        name=row["name"],
        uom=row["uom"] or "each",
        handling_class=row["handling_class"] or "standard",
        storage_requirement=row["storage_requirement"] or "ambient",
        weight_grams=_optional_integer(row, "weight_grams"),
        units_per_case=_optional_integer(row, "units_per_case"),
        shelf_life_days=_optional_integer(row, "shelf_life_days"),
        status=row["status"] or "active",
    )


def _location_spec(row: dict[str, str]) -> LocationSpec:
    return validate_spec(
        LocationSpec,
        code=row["code"],
        kind=row["kind"] or "pick",
        aisle=_integer(row["aisle"], field="aisle"),
        bay=_integer(row["bay"], field="bay"),
        level=_integer(row["level"], field="level"),
        capacity=Quantity.parse(row["capacity"]),
        max_lots=_integer(row["max_lots"], field="max_lots") if _blank(row["max_lots"]) else 1,
        allow_mixed_items=_flag(row["allow_mixed_items"], field="allow_mixed_items"),
        allow_mixed_lots=_flag(row["allow_mixed_lots"], field="allow_mixed_lots"),
        storage_requirement=_blank(row["storage_requirement"]),
        status=row["status"] or "active",
    )


def _partner_spec(row: dict[str, str]) -> PartnerSpec:
    roles: list[PartnerRole] = []
    for part in row["roles"].split(ROLE_SEPARATOR):
        cleaned = part.strip().lower()
        if not cleaned:
            continue
        if cleaned not in ROLE_VALUES:
            raise InputError("value is not a partner role", field="roles", value=part.strip())
        roles.append(PartnerRole(cleaned))
    return validate_spec(
        PartnerSpec,
        code=row["code"],
        name=row["name"],
        roles=roles,
        email=_blank(row["email"]),
        status=row["status"] or "active",
    )


Spec = ItemSpec | LocationSpec | PartnerSpec
_SPECS: Final[dict[str, Callable[[dict[str, str]], Spec]]] = {
    "items": _item_spec,
    "locations": _location_spec,
    "partners": _partner_spec,
}


def _duplicate(tx: Transaction, *, spec: Spec, seen: set[str]) -> tuple[str, str] | None:
    """The field and message for a record the warehouse already holds, or ``None``."""
    if isinstance(spec, ItemSpec):
        code, exists = spec.sku, item_store.find_by_sku(tx, spec.sku) is not None
    elif isinstance(spec, LocationSpec):
        code, exists = spec.code, location_store.find_by_code(tx, spec.code) is not None
    else:
        code, exists = spec.code, partner_store.find_by_code(tx, spec.code) is not None
    if code in seen:
        return ("code", "this code appears twice in the file")
    seen.add(code)
    if exists:
        return ("code", "a record with this code already exists")
    return None


def _prepare(
    spec_for: Callable[[dict[str, str]], Spec], row: dict[str, str], *, line: int
) -> tuple[Spec | None, list[RowProblem]]:
    """Build one row's record, or the problems that stopped it."""
    try:
        return spec_for(row), []
    except BaywrightError as error:
        return None, _problems_for(line=line, error=error)


def _problems_for(*, line: int, error: BaywrightError) -> list[RowProblem]:
    """Every field problem one bad row reported, or the row's own message."""
    reported = error.details.get("problems")
    if not isinstance(reported, list) or not reported:
        named = error.details.get("field")
        field = named if isinstance(named, str) else "row"
        return [RowProblem(line=line, field=field, problem=error.message)]
    return [
        RowProblem(
            line=line,
            field=str(entry.get("field", "row")),
            problem=str(entry.get("problem", error.message)),
        )
        for entry in reported
        if isinstance(entry, dict)
    ]


def import_text(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    kind: str,
    text: str,
    source: str,
    apply: bool = True,
) -> ImportResult:
    """Validate a whole file, then create every record in it if nothing failed."""
    if kind not in IMPORT_KINDS:
        raise InputError("that kind of record cannot be imported", kind=kind)
    spec_for = _SPECS[kind]
    rows = read_csv(text, EXPORT_COLUMNS[kind], source=source)
    problems: list[RowProblem] = []
    prepared: list[Spec] = []
    seen: set[str] = set()
    for line, row in rows:
        spec, row_problems = _prepare(spec_for, row, line=line)
        if spec is not None:
            duplicate = _duplicate(tx, spec=spec, seen=seen)
            if duplicate is None:
                prepared.append(spec)
            else:
                row_problems.append(RowProblem(line=line, field=duplicate[0], problem=duplicate[1]))
        problems.extend(row_problems)
    if problems or not apply:
        return ImportResult(
            kind=kind,
            validated=0 if problems else len(prepared),
            imported=0,
            problems=tuple(problems),
        )
    for spec in prepared:
        if isinstance(spec, ItemSpec):
            item_store.create(tx, ids=ids, clock=clock, actor=actor, spec=spec)
        elif isinstance(spec, LocationSpec):
            location_store.create(tx, ids=ids, clock=clock, actor=actor, spec=spec)
        else:
            partner_store.create(tx, ids=ids, clock=clock, actor=actor, spec=spec)
    return ImportResult(kind=kind, validated=len(prepared), imported=len(prepared), problems=())
