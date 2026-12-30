# Architecture

Baywright is a command-line program over one SQLite database. This document says
how the code is arranged, why the arrangement is that way, and where a new piece
of logic belongs.

## Layers

```
cli/      parse the command line, call a store, format the answer
  commands/   one module per command family
  render/     one module per kind of record, plus the table and JSON writers
store/    one module per aggregate, and the rules that read the ledger
spec/     declarations: enums, value objects, validation of input shapes
db/       the connection, the transaction boundary, the migrations and their schema
```

There is no separate rule layer. A warehouse rule here is almost always a query
over the ledger - which stock can this pick take, what did this location hold over
the period, what does this order still owe - so the rule and its SQL live in the
same `store` module, and splitting them would put the query in one file and the
condition it enforces in another. `store/allocation.py` is the shape: the
availability rule, the location kinds it needs, and the query that reads them.

The top level of `src/baywright/` holds what more than one layer needs: `scaled.py`
with the shared exact-integer arithmetic, `money.py` and `quantity.py` on top of
it, `errors.py` with the typed failures and exit statuses, `clock.py`, `ids.py`,
`config.py`, `transfer.py` for CSV, `backup.py`, and the telemetry and logging
setup.

Dependencies point one way: `cli` calls `store` and `spec`; `store` calls `spec`
and `db`; `spec` calls only `errors` and the value objects. A store never imports
a renderer and never prints, which is what lets a rule be exercised against a real
database with no terminal, and a renderer be exercised with no database.

## The transaction boundary

`Database.transaction()` is the only place that opens a write. It issues
`BEGIN IMMEDIATE`, so a check-then-write rule holds the write lock while it
re-reads the rows it validated. A nested call joins the outer transaction instead
of starting a second one, which means a store method behaves the same whether it
is called alone or as one step of a larger command.

Every multi-row write — a receipt with lines, a shipment with allocations, an
import — runs inside one of these scopes. A failure rolls the whole scope back,
including its audit rows, so the audit trail never describes work that did not
happen.

## The ledger

Quantities are never stored as a single editable number. Each change is a row in
the move ledger, and a balance is a projection over those rows. This makes the
answer to "why is there 40 units here" a query rather than an investigation, and
it makes a correction a new row instead of a silent overwrite.

## Money and quantities

Both are exact integers: cents and milli-units. The shared arithmetic lives in
`scaled.py`, so a rounding rule or a remainder distribution is written once.
Anything that would need a fraction of the smallest unit is refused unless the
caller names a rounding rule; nothing is silently rounded.

## Identifiers and time

Records are addressed by prefixed ULIDs, which sort by creation time. The clock is
injected into every rule that needs it, so a test pins the instant and a replay of
a past day is reproducible.

## Errors and exit statuses

Every user-provokable failure is a `BaywrightError` subclass with a stable code.
The command line turns that into a JSON object (when `--json` is set), a message
on stderr, and an exit status: `0` answered, `1` negative or partial, `2` the
input or environment could not be used.

## Configuration

Configuration is layered: defaults, then an optional TOML file, then `BAY_*`
environment variables, then flags. `Config.load` takes the environment as an
argument, so no module reads `os.environ` behind a caller's back.
