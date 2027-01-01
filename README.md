# Baywright

Baywright is a warehouse operations engine for small and mid-sized distribution
centres. It runs as a single command-line program over a local SQLite database:
receiving, putaway, inventory control, order allocation, wave planning, picking,
shipping and storage billing, with an append-only audit trail behind every write.

It is built for the operations lead who currently runs a warehouse from
spreadsheets: one machine, one database file, no server to operate, and a CLI
that scripts cleanly into cron jobs and existing tooling.

## Capabilities

- **Master data** — items with units of measure and handling rules, storage
  locations in aisle/bay/level coordinates with capacity and mixing rules,
  partners (suppliers, customers, carriers), and lots with expiry dates.
- **Receiving** — inbound receipts against a supplier, line-level quantity
  checks, discrepancy recording, and putaway suggestions that respect capacity,
  mixing rules and item storage requirements.
- **Inventory control** — a move ledger as the single source of truth, derived
  balances per item/lot/location, holds and releases, transfers between
  locations, adjustments with a required reason, and cycle counts that reconcile
  counted quantities against expected ones.
- **Outbound** — customer orders with line-level allocation using configurable
  strategies (FIFO, FEFO by expiry, or largest-lot-first), wave planning across
  orders that share a pick area, pick sequences ordered by aisle and bay, pack
  and ship confirmation, and short-pick handling that reports a partial answer
  instead of silently shipping less.
- **Billing** — storage rent accrued per occupied location-day with tiered
  tariffs, handling charges per receipt and per shipment, and invoices that can
  be reproduced from the ledger.
- **Reporting** — occupancy, stock on hand by item and location, expiry
  exposure, order fill rate, and a metrics snapshot in Prometheus text format.
- **Operations** — JSON and table output for every command, CSV import and
  export, backup and restore of the whole database, and an audit log with a
  required actor on every mutation.

Money is stored as integer cents and quantities as integer milli-units. Any
input that would require a fractional cent or a fractional milli-unit is
rejected with a typed error rather than rounded, so a report never disagrees
with the ledger.

## What ships today

The capability list above is the product this codebase is being built towards.
This section says which parts are in the tree now, so a reader can tell a
shipped feature from a planned one.

Shipping now:

- master data: items, locations, partners, lots, and their status changes
- receiving: receipts with lots and expiry, posting to the ledger, putaway with
  capacity and mixing rules, and the ranked suggestion that explains a choice
- inventory: the move ledger, on-hand by item/lot/location, transfers, cycle
  counts that post their differences as corrections, and an expiry report of the
  stock going off inside a window
- outbound: customer orders, FEFO/FIFO allocation with a printed shortage,
  picking into staging, and shipping out of it
- billing: a dated storage tariff per location kind and a run that prices a
  period from the ledger, in quantity-days
- data: CSV export and import for master data, and whole-database backup,
  verify and restore
- money: the charge mix of every bill, rent against handling work, so a customer's
  total can be read as what the warehouse sold them rather than only what they owe
- money: every priced charge no bill has picked up, so work the warehouse paid for
  is named before it is forgotten
- money: every bill re-checked against its own lines, tax and total, so a bill that
  cannot be reconciled from its own page is found here and not by the customer
- money: the documents behind each handling charge, counted and averaged, so the
  work behind the bill is visible and not only its total
- money: the largest single charge on each bill and the share of the bill it is, so
  the line the customer will argue about is known before the bill is sent
- money: how long the unpriced work has waited, banded, so a charge that is months
  old is told apart from one that is a bill still to be written
- money: how long each customer takes to pay, measured from the bill going out, so a
  slow payer is told apart from one late bill
- money: the credit notes added up by reason, so what the warehouse keeps giving back
  is a figure and not a pile of notes
- money: every change made to a bill after it went out, added up per customer, so a
  bill that does not survive contact with the work is a figure and not a surprise
- money: the fees added after issue, added up by reason, so what the rate card does
  not cover is a list a rate review can start from
- money: the rate each month's charges were actually priced at, so a month priced at
  two rates is visible instead of buried in a total
- money: how few customers the billed money comes from, so a book that depends on one
  contract is a figure and not a feeling
- money: the unit-days behind the storage money, with the yield per thousand, so a
  fuller warehouse is told apart from a dearer one
- money: the late fee the policy earned against the fee the bill carries, so money the
  warehouse is owed and never asked for is a figure
- money: posted receipts no handling charge covers, so work the warehouse did and never
  billed is named with how long it has waited
- money: what each customer's payment terms are worth in money still owed, so a long
  term reads as financing and not as a field on a record
- money: the billed money spread over bands of bill size, so a book of many small bills
  reads differently from a book of a few large ones
- money: how long a bill stood before it had to be corrected, so getting a bill right
  the first time is a figure and not a hope
- money: each customer's credit limit against what they owe, so the account one delivery
  away from being held is visible before the delivery arrives
- money: how long after a bill the extra charge was discovered, so a rate card missing a
  line shows up as days and not as a surprise
- money: what each shelf earned in storage money, per thousand unit-days, so a fuller
  aisle is told apart from a dearer one
- money: the days between each customer's bills, so a cycle that has slipped shows up as
  a gap and not as a quiet quarter
- money: how long a bill was chased before it was given up, so a write-off reads as a
  decision made late or early and not only as a loss
- money: the lines behind each customer's bills and what a line is worth, so a book of
  tiny charges reads as the cost it is
- money: how many payments each bill took and what each one was worth, so a customer
  paying in dribbles is a figure and not a feeling
- money: which items the storage money comes from, so a slow pallet reads as the earner
  it is instead of hiding in a total
- money: what each supplier's deliveries cost to receive, so a packing habit shows up as a
  price and not as a busy dock
- money: how long the stock behind each month's storage money sat, so a full warehouse and
  a slow one are told apart
- money: what each customer's average bill is worth, so forty small bills and one large one
  are not the same customer
- money: how the handling money divides between arrivals and departures, so the work the
  warehouse is really paid for is visible
- money: what the open arguments hold back, by customer, so a book that is only healthy
  on the pages that ignore disputes is visible
- money: which weekday the money arrives on, so a book that pays on Fridays is financing
  the weekend and it is visible
- money: what each month of billing still owes and how much of it came in, so the months
  worth chasing are named
- money: every rate ever set and whether anything was priced at it, so a change that
  never reached a bill is visible
- money: when each customer was first billed and what they have been worth since, so a
  book growing from new names is told apart from one growing from old ones
- money: what the fees added after issue came to each month, so a rate card that stopped
  describing the work shows up as a trend
- money: how big each customer's corrections are, so a rare large one is told apart from
  a stream of small ones
- money: how many bills each customer has open and what an average one owes, so the work
  behind a balance is visible
- money: how late the money is against the day it was due, so paying on terms and paying
  late are told apart
- money: the tax collected each month, kept apart from what the warehouse earned, so
  cash that is not its own is visible
- money: how many bills were cancelled against how many were issued, so a billing run
  that has to be redone shows up as a rate
- money: how much of each month's billing was written off, so giving up reads as a rate
  and not as a list
- money: the payments that arrived with nothing to match them by, so the cost of tracing
  them is a figure
- money: what is due in the next week and what is already late, so the week's cash is a
  plan and not a hope
- money: how much of each month's billing was given back, so billing quality is a rate and
  not a list of notes
- money: which customers the collected tax comes from, so a return can be explained and
  not only paid
- money: how many of each month's bills were disputed, so billing quality is a rate and not
  a list of open arguments
- money: the weighted age of the open book in one number, so a book getting older is a trend
  and not a table
- money: the bills and the tax at each rate, so a rate change is not mistaken for a change
  in trade
- money: how long since each customer owing money last paid, so a stopped relationship is
  told apart from a slow one
- money: which customers pay before the day they were asked for, so the ones financing the
  warehouse are known
- money: how many bills each month issued and what an average one carried, so billing work
  is a volume and not a total
- money: how the rent divides between kinds of place, so the kind of space a book needs is
  visible and not only its total
- money: what handling actually realised per thousand units, so a book priced off an old rate
  card is visible next to the card it should have used
- money: the handling money and the units moved by month and kind, so a month that changed
  shape without changing its total is visible
- money: how many bills each customer got each month and what an average one carried, so a
  shrinking customer is visible before the year ends
- money: what each customer paid month by month, so a customer paying in one lump after a
  fight is visible next to one paying steadily
- money: which reasons bills are voided for, so a rate becomes a list of things to fix rather
  than a number nobody can act on
- money: which reasons customers dispute bills for, so an argument becomes a list of things to
  fix rather than one number
- money: how many days each customer's bills cover, so a customer billed every eleven days is
  visible next to one billed every thirty-one
- money: voids month by month, so a bad week is not averaged away by four good months
- money: which customers stopped being billed, which is the earlier warning than a customer
  who stopped paying
- money: how the money arrived month by month, in one transfer or in forty cheques, so a month
  that depended on one customer is visible
- money: credits month by month, so a weekly trickle of small notes is not read as one bad month
- money: pairs of bills that charge the same days to one customer, so a double bill is found
  before the customer pays it
- money: disputes month by month, so a month whose work was wrong is visible as itself and not
  as part of an average
- money: the tax rate each month was billed at, so a rate that came into use on the wrong day is
  visible in the month it was used
- money: credits by reason, so each cost gets the owner who can reduce it
- operations: how much order work arrived each month and whether it moved, so a backlog is
  visible in the month that created it
- operations: how much stock arrived each month and how much of it was booked in, so the trucks
  still on the floor are counted against the month they arrived
- money: the bills that carried no tax, which is both the exempt list and the way a wrong tax
  setting is found
- money: the part of each customer's billing that was given back, so a customer whose rate is
  wrong is visible next to one whose rate is right
- money: the part of each customer's bills that was voided, so one account set up wrongly every
  month is not hidden inside a healthy rate
- money: who the arguments are with, so a customer disputing every third bill is visible next to
  one who never disputes
- money: what part of the cash each customer brings, so a book that depends on one customer is
  visible before that customer leaves
- operations: how concentrated the stock is, so a warehouse of three items is not read as a
  warehouse of a hundred
- money: how many bills each customer has had, so a customer costing ten times the paperwork is
  visible next to one billed once
- money: whose sales the tax came from, so a customer whose goods carry a different rate is
  visible against the billing
- operations: how much notice the orders give, so the days the warehouse is short-staffed are
  visible before they happen
- operations: how long stock sat before it was booked in, so a month of stock on the floor is
  visible as itself
- money: how many days each month actually billed, so a short period is not read as a weak month
- money: what each customer is worth once the credits are off, so revenue bought with credits is
  not read as growth
- operations: how the stock is spread over the places, so a warehouse that depends on one aisle
  is visible
- operations: whether the hands were mostly spent putting stock away or picking it, which is a
  different morning to staff
- operations: what the order book is made of, so a pile in one state is not read as a busy month
- money: which customers keep needing a credit, read as the opposite of the customers who stopped
  being billed
- operations: what part of the trucks one supplier is, so a warehouse that depends on a single
  supplier is visible before that supplier stops
- money: the work list of bills being argued about, with the reason as it was recorded rather than
  grouped into a category
- money: how many bills needed a credit, so a rate that is wrong everywhere is not read as an
  occasional mistake
- money: how many lines each source of charge needs, so the month that was mostly paperwork is
  visible next to the month that was mostly rent
- operations: how many places each item is spread over, so the item that turns one pick into six
  is visible
- operations: how many kinds sit in each place, so a shelf where every pick is a search is visible
- money: the payments nobody can match to a bank line, which is the list a reconciliation starts
  from
- money: the terms the bills were actually issued on, so a customer chased on the wrong terms is
  visible
- money: the bills credited again and again, which are the bills worth looking at before the next
  one is issued
- operations: how much of the order book one customer is, so a week that depends on one account is
  visible
- money: the bills behind one tax rate, so a figure on a return can be checked bill by bill
- operations: how often a promised delivery was late, so a supplier whose promises are not worth
  planning around is visible
- money: the part of each month's billing given back, so revenue bought with credits is not read
  as growth
- operations: how much work each arrival was, so a month of forty-line trucks is not read as a
  month of forty receipts
- operations: how much picking each order was, so forty one-line orders are not read as one
  forty-line order
- operations: what the warehouse actually did in a month, by kind of movement
- operations: the items the warehouse actually handles, so the one worth putting by the door is
  visible
- operations: what an average arrival from a supplier costs to book in, so four small trucks are
  not read as one delivery
- operations: which places are actually walked to, so dead space near the door is visible
- operations: how much of the warehouse is actually in use, so space paid for and never used is
  visible
- money: how much of each month's billing is still owed, so a month sold on credit that is not
  working is visible
- operations: what the partner book is made of, so a warehouse that depends on one supplier is
  visible
- money: what an average line is worth, so a month of small handling lines is not read as a month
  of one big rent line
- operations: the items the ledger says are negative, which is where a count that disagrees with
  the shelves starts
- operations: how many kinds an arrival brings, so a truck of forty labels is not read as forty
  cases of one item
- operations: how many kinds an order asks for, so forty walks are not read as forty cases
- operations: which month the write-off lands in, so a fortnight to sell a whole shelf is visible
  before it happens
- money: the bills paid in instalments, which is a credit risk nobody wrote down as one
- money: the live bills that came to nothing, which are a run that priced nothing rather than a
  customer who owes nothing
- money: credits written against voided bills, which is money given back twice and nets out in
  every total
- operations: the stock that has never moved, which is space and counting work nobody is being
  paid for
- money: where the bills disagree with the terms on the record, so a customer chased on the wrong
  terms is found before the call
- money: the bills paid beyond their total, which is cash that looks like a good month and is
  really owed back
- money: the payments entered twice, which is a customer in credit nobody meant to create
- money: bills credited beyond what they charged, which is money given back that was never taken
- operations: stock that cannot be traced to a lot, so it cannot be picked by expiry or recalled
- operations: the stocked items nothing is watching, which are the shortages nobody sees coming
- money: bills nobody can be asked to pay, which is money on the book with no partner behind it
- operations: posted receipts that carry nothing, which is stock that arrived on paper only
- operations: orders that carry nothing, which is work the book counts and nobody can do
- money: customers nobody agreed terms with, whose bills can never be late
- operations: items with no shelf life, which is stock nothing holds to a date
- money: customers nothing caps, whose orders pass the exposure check whatever they owe
- operations: items a carrier cannot price, because nobody recorded what one weighs
- money: bills carrying a total and no lines, which nothing on the book can explain
- catalogue: names two items answer to, which is how the wrong one gets picked
- money: one company on two partner records, which halves its limit and splits its balance
- operations: lots of dated items with no expiry, which arrive by import and never by the gate
- operations: open orders with no date, which nothing plans and nothing counts as late
- operations: items with no case size, whose orders open a case to take one unit
- money: partners on both sides of the book, whose two balances are never netted
- money: customers nobody can write to, whose bills and reminders have to be phoned
- operations: rejected lots still on the shelf, which are units nothing will ever pick
- money: holds with no review date, which stop a customer ordering and never come back
- operations: orders picked and never shipped, whose stock is set aside and going nowhere
- catalogue: items nobody ever ordered, which is a buying mistake rather than a change in demand
- buying: suppliers nothing was ever received from, which may be duplicates
- operations: stock left in staging, which no pick can find and no shelf count sees
- money: one inbox answering for two partners, which is usually a duplicate record
- catalogue: SKUs that read the same, which a scanner and a pick list cannot tell apart
- operations: draft receipts with no expected date, which arrive with nobody planned for them
- operations: blocked items still on live orders, which fail where nobody is looking
- operations: stock frozen in quarantine, which no pick sees and no total explains
- buying: deliveries that were due and never arrived, which is the only proof a supplier is late
- money: customers on zero days, who are late the morning after every bill
- operations: lots with no supplier, which a recall cannot trace to a delivery
- money: addresses that bounce, which no partner list shows as empty
- catalogue: items with a shelf life of zero days, whose lots are expired on arrival
- money: customers limited to zero, whose every order fails the exposure check
- catalogue: items nothing ever arrived for, whose orders can never be filled
- operations: lots on hold, which is sellable stock waiting for a decision nobody made
- money: held customers with orders in the book, which ship or fail where nobody looks
- operations: items spread over many lots, which cost a walk on every pick
- operations: expired lots still marked available, which cannot be picked or shipped
- operations: open orders due this week, which is the last chance to move stock for them
- buying: suppliers that ever brought one item, whose whole relationship hangs on one line
- selling: customers who only ever bought one item, which is where the second sale is cheapest
- money: bills with a single line, which are corrections or periods nothing priced
- buying: deliveries of one product, which cost a full receipt to take in
- operations: items down to one unit, which fill a slot and fill no order
- money: customers capped at zero with orders waiting, which fail where nobody expects
- operations: blocked items whose lots are still available, which is stock nothing can sell
- operations: shelves with more than one item, where a pick has to read twice
- operations: days with more deliveries than the dock can take, which is a backlog nobody counted
- operations: lot codes shared by two items, which a recall has to pull both of
- operations: customers with several orders waiting, which is several walks for one delivery
- buying: suppliers delivering in dribs, which is a receiving cost nobody ordered
- money: partners that both bring and carry, whose two accounts never meet
- catalogue: items whose case size is one, which is a case in name only
- money: customers on unusual terms, whose bills fall on a day nobody chases
- operations: today's deliveries, which is the dock plan somebody built by hand
- operations: locations over capacity, where the next putaway fills a full shelf
- lots: one lot in full, from the supplier that sent it to what is left on the shelf
- lots: every move of one lot with the document behind it, which is what a recall follows
- operations: one location's whole history, which is how a count variance gets explained
- catalogue: every document naming one item, which is what an audit asks for
- operations: every write-off with the reason on it, which is the only record of why stock went
- operations: write-offs added up by reason, which is where a pattern shows
- operations: every transfer between two places, which is why stock ends up where it is
- operations: pairs of places stock keeps moving between, which is a layout problem written down
- operations: places where stock keeps being written off, which is a shelf with a problem
- catalogue: items that keep being written off, which is a product the warehouse cannot hold
- operations: table and JSON output on every command, health and metrics
  endpoints, migrations, and an audit row behind every write

Not built yet: a customer-facing web interface, carrier rate shopping, and
automated replenishment. The capability list above describes them because they
are the plan, not because they run today.

## Install

Baywright needs Python 3.10 or newer.

```bash
python -m pip install baywright
```

For a development checkout:

```bash
git clone <repository-url> baywright
cd baywright
uv sync --extra dev
```

The container image is the supported deployment shape for a warehouse machine:

```bash
docker build -t baywright .
docker run --rm -v "$PWD/var:/data" baywright bay --help
```

### Run it in a container

`docker-compose.yml` builds the image and keeps the database on a named volume, which
is the quickest way to try the tool on a machine without Python:

```sh
docker compose run --rm bay init
docker compose run --rm bay item add --sku MILK-1 --name "Milk 1L"
docker compose run --rm bay health
```

Use it for a trial. For real work install the package: a CLI in a container
cannot read the host's paths, and each `run` is a fresh process against the same
volume.

## Quick start

These commands use `./var` as the data directory, which is the default; pass
`--data-dir PATH` before the command to keep it somewhere else. Every line below
is run by `tests/test_readme.py`, so the block cannot drift from the program.

```bash
# Create the database and the warehouse record it belongs to.
bay init --code MAIN --name "Main Warehouse"

# Register a supplier, an item and a putaway location.
bay partner add --code SUP-1 --name "Northwind Supply" --role supplier
bay partner add --code C1 --name "Harbour Traders" --role customer
bay item add --sku BOLT-M8 --name "Hex bolt M8" --uom each --weight-g 12
bay location add --code A-01-01 --aisle 1 --bay 1 --level 1 --capacity 500

# Receive stock, put it away, and look at the balance.
bay receipt add --number DN-1001 --supplier SUP-1 --customer C1
bay receipt add-line DN-1001 --item BOLT-M8 --quantity 240
bay receipt post DN-1001
bay putaway suggest --item BOLT-M8 --quantity 240
bay putaway place --item BOLT-M8 --quantity 240
bay stock on-hand --item BOLT-M8
```

For an existing warehouse, run `bay migrate` before using these commands.
A receipt's `--customer` names the stock owner. When the same lot has several
owners, use `--customer` on putaway, moves and write-offs to select the balance.
Stock with no known owner appears as `unassigned`. It cannot fill an order
or be billed to a customer. If the receipt missed its owner, run
`bay receipt assign DN-1001 --customer C1`. This traces putaway and transfers,
assigns earlier unbilled storage and receipt handling, and names units already
lost or removed. When identical unassigned units mix, the oldest receipt
at that place supplies the next move first.

A count keeps each owner and lot on its own line. On a shared line use
`bay count record K1 --item BOLT-M8 --counted 12 --customer C1`.
Use `--customer unassigned` for stock awaiting an owner. Putaway, stock
moves, returned picks and count surpluses respect the same capacity,
storage conditions and mixing rules.

`bay allocate` reserves a fully covered order. Cancelling releases the hold.
Picking moves the reserved stock to staging for that order to ship.
Use `bay order cancel SO --put-back A-01-01` to return the remaining picks.
After a manual return, use `bay order cancel SO`. Other picked orders must
still be covered. A short shipment closes the order and `bay order show SO`
gives the shipped quantity. The expiry date is the last day a lot can ship.
Only `bay partner release C1` lifts a manual hold. `--allow-over-limit`
applies to the numerical credit limit.
Shortened lists show a truncation notice or `"truncated": true` in JSON.

Every command accepts `--json` for machine-readable output and returns a
documented exit status: `0` when the question was answered, `1` for a negative
or partial answer, `2` when the input or environment could not be used.

## Correcting a paid storage bill

Suppose customer C1 stored ten units in a pick location throughout November.
The period includes 1 November and ends just before 1 December. At 0.11 per
unit-day for fourteen days and 0.20 for sixteen, the bill is 47.40 USD before
tax and 54.04 with 14% tax.

```bash
bay billing rate set --kind pick --rate 0.11 --from 2026-11-01
bay billing rate set --kind pick --rate 0.20 --from 2026-11-15
bay billing run --from 2026-11-01 --to 2026-12-01
bay invoice issue --number I1 --customer C1 --from 2026-11-01 --to 2026-12-01 --tax-percent 14
bay invoice pay I1 --amount 54.04 --reference T1
bay invoice credit I1 --amount 12 --includes-tax --reason "Service overcharge"
bay invoice show I1
bay invoice refund I1 --amount 12 --reason "Returned to customer"
bay invoice statement I1
```

The credit leaves 12.00 held for C1. The refund returns the balance to 0.00.
To use that money on a later bill instead, run
`bay invoice apply I1 --to I2 --amount 12` before refunding it.
To reverse a receipt or refund, use its ID with
`bay invoice cancel ENTRY_ID --reason "Wrong amount"`. A cancellation
keeps the original entry and takes effect on its own day.

For a count error, use the charge ID printed by the run. For example,
`bay billing correct CHARGE_ID --quantity 8 --reason "Count checked"`
changes ten units to eight across both rates. This reduces the bill by
9.48 plus 1.33 tax. Use this command on its own for that correction.
It already posts the difference on a live invoice. Before issue it
changes the unbilled price directly.

When stock changed, the refusal lists the quantity of each stretch. Take
the stretch that was counted, subtract its quantity from the count and run
`bay billing correct CHARGE_ID --by -1 --reason "Count checked"`.
The difference replaces the previous difference. It affects only occupied
stretches and stops at zero units. Use `--by 0` to restore ledger quantities.

Both runs list missing rates by customer and kind. Check `bay report unbilled`,
add the missing rate, then rerun the same dates. A bill warns about a run
that has yet to happen. To bill newly priced or newly assigned work after I1,
use `bay invoice issue --number I1B --customer C1 --from 2026-11-01 --to 2026-12-01 --tax-percent 14 --supplement`.
Only charges without a live bill are eligible. `bay invoice show I1B` gives
the details of the service and its current price after corrections.

For a second intentional credit, batch credit or refund with the same bill,
day, amount and reason, repeat the command with `--separate`. A cancelled
refund can be entered again. Bank imports flag future dates by line number
both in preview and with `--record`.

Service reports group a period by its first day. Cash movements use the
warehouse day they happened. Reports show open and held money separately.
An unapplied credit on one bill leaves the other bills open. Use `bay report aging --as-of 2026-12-01` for the closing
position on that day. An event entered with an earlier effective date
counts from that date.

## Data model

The ledger is the core. Every quantity that enters, moves inside, or leaves the
warehouse is one row in `stock_move`, and every balance Baywright reports
is a projection of those rows rather than a number stored somewhere and edited
in place. A receipt, a transfer, an adjustment, a shipment and a count
correction all write moves; nothing else does.

Locations form a three-level coordinate (aisle, bay, level) with a capacity in
milli-units and a set of mixing rules that say whether an item or a lot may
share the location with another. Items carry a unit of measure, a handling
class, and storage requirements (ambient, chilled, frozen, hazardous).

Lots carry the supplier, the received date and an optional expiry date, which is
what makes first-expired-first-out allocation possible.

## Configuration

Baywright reads configuration from environment variables prefixed with `BAY_`,
then from an optional TOML file at `--config PATH`. Command-line flags win over
both. See `.env.example` for the full list.

| Variable | Default | Meaning |
| --- | --- | --- |
| `BAY_DATA_DIR` | `./var` | Directory holding the database and backups |
| `BAY_DB_PATH` | `<data_dir>/baywright.sqlite3` | Database file |
| `BAY_LOG_LEVEL` | `info` | `debug`, `info`, `warning`, `error` |
| `BAY_LOG_FORMAT` | `text` | `text` for a terminal, `json` for a log pipeline |
| `BAY_ACTOR` | none | Default actor recorded on mutations |
| `BAY_CURRENCY` | `USD` | Currency code used for billing |

## Architecture

```
src/baywright/
  spec/         Immutable declarations: enums, value objects, pydantic models
  store/        Persistence and the rules over it: one module per aggregate
  db/           Connection, transactions, schema modules and migrations
  cli/          Argument parsing, command wiring, renderers
  backup.py     Whole-database copy, manifest and restore
  transfer.py   CSV import and export of master data
  telemetry.py  Failure recording and the optional error-tracking hook
  io_metrics.py Prometheus counters for a monitoring agent
```

Dependencies point one way: `cli` calls `store` and `spec`, `store` calls `db`
and `spec`, and `spec` imports nothing from the rest. Rules never live in a
renderer, and SQL never lives in a command. Every mutation runs inside a single
transaction boundary opened by the command, with `BEGIN IMMEDIATE` so that
check-then-write rules re-read their inputs under the lock.

## Testing

```bash
uv run pytest                 # full suite
uv run ruff check .           # lint
uv run ruff format --check .  # formatting
uv run mypy                   # strict type check
python scripts/duplication_report.py  # duplication measurement
```

The CLI tests use temporary SQLite databases. On pull requests and pushes to
`main`, CI checks lint, formatting, types, commit subjects, tests with 96%
coverage, runtime dependencies, security rules, a fresh install and a
container smoke test. The duplication measurement is informational.
See CONTRIBUTING for the separate local checks and the workflow for tags.

## Contributing

See `CONTRIBUTING.md` for the branch, commit and review conventions.

## Licence

Proprietary. All rights reserved.

## Operations

`docs/operations.md` covers first setup, backups, the health check, log formats
and the counters `bay metrics export` publishes for a monitoring agent. The short
version:

```bash
bay init --code MAIN --name "Main Warehouse"
bay health                       # exit 0 when the installation is usable
bay metrics export --path /var/lib/node_exporter/textfile/baywright.prom
```
