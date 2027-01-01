# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.105.0] - 2027-01-01

- Correct changing stock by the difference from the stretch that was counted,
  assign posted receipts, count by owner and return picked orders to shelves
  under the usual placement rules.
- Find missing rates, price skipped work and issue supplemental bills.
- Show held money separately, check repeat credits and refunds, and require
  release of manual credit holds. Expired lots cannot ship.
- `report double-billed`, `period-length` and `bill-days-month` no longer count
  the end day of a period, which belongs to the next bill.
- A shelf that is refused says why: room, storage conditions or what it holds.

## [0.104.0] - 2027-01-01

### Added

- Applications can be cancelled on both bills together. A later refund or
  application identifies which entry to undo first.
- Manual invoice fees can include tax at the bill's rate. Reversals return
  the corresponding tax. Late fees remain untaxed.
- `invoice pay --recover` records recovered debt. `invoice write-off --reverse`
  reopens a mistaken loss without recording a receipt.
- Schema 31 preserves existing charges as untaxed and keeps dated reversals.
- `billing correct` revises the quantity, start day or storage terms and posts
  the difference to a live bill. Paid credits can be refunded or applied to
  another invoice. Payments and refunds can be cancelled with a dated reason.
- Schema 30 keeps earlier row versions, credit tax splits and cash corrections.
  Run `bay migrate` on an existing warehouse.

### Fixed

- Voiding a bill lists the entries that need clearing. `invoice void --replace`
  permits reissue after service corrections once those entries are clear.
- A downward quantity correction or a credit reduces a write-off before
  turning any excess into customer credit.
- Every command on a warehouse from an older version names `bay backup` and
  `bay migrate` instead of failing with a database error.
- Voiding a bill frees its period. Dated reports read the warehouse at the
  close of the requested day. Rates follow service dates across tariff changes.
- Repeated customer references need explicit confirmation. Event dates reject
  future days and all day inputs require YYYY-MM-DD. Imports accept UTF-8 CSV
  files with a byte order mark and identify missing headers.
- Monthly service reports use the period start. Credits reverse tax and
  reporting shares round halves up.

### Changed

- Reports share one writer for CSV, JSON and terminal tables.

## [0.103.0] - 2026-12-30

### Fixed

- The unreferenced-payments, book-age, expiring-soon, place-age, quarantine, one-line-receipts and dock
  pages read their days on the warehouse calendar, so evening cash, bills, expiries and arrivals belong
  to the day the building worked.

### Added

- `bay report payment-reference --older-than` and `bay report open-days --customer`.

Nothing yet.

## [0.102.0] - 2026-12-30

### Fixed

- The stock ledger, the customer statement, the stock-age and lot-age pages count on the warehouse
  calendar, so an evening move, payment or lot belongs to the day the building worked.

- The stock-age page gives the warehouse day a lot expires on, and the statement carries the balance
  it stood at when its window ended.

### Added

- `bay stock ledger --csv`, `bay report stock-age --expiring-within` and `bay report lot-age --sku`.

Nothing yet.

## [0.101.0] - 2026-12-30

### Fixed

- The undated-orders, receipt-wait, late-arrivals and `bay lot show` pages read their days on the
  warehouse calendar, so an evening order, delivery or lot belongs to the day the building worked.

- The undated-orders page names its customer by code and says how long each order has waited, and
  `bay lot show` gives the age and the shelf life left.

### Added

- `bay report receipt-wait --months`, `bay report receipt-late --supplier` and `bay lot show --as-of`.

Nothing yet.

## [0.100.0] - 2026-12-30

### Fixed

- The putaway worklist, unpriced-receipts, draft-receipts and stuck-picked pages read their days on the
  warehouse calendar, so an evening delivery, draft or pick belongs to the day the building worked.

- Those pages name the partner by its code instead of the stored identifier, and the worklist can be
  narrowed to one item with `--sku`.

Nothing yet.

## [0.99.0] - 2026-12-30

### Fixed

- The late-delivery, due-today, expired-lot, lot-hold, fee, credit and supplier-gap pages read their days
  on the warehouse calendar, so an evening document or expiry belongs to the day the building worked.

Nothing yet.

## [0.98.0] - 2026-12-30

### Fixed

- The lead-time, payment-pace, write-off-lag, idle-partner and orders-due pages read their days on the
  warehouse calendar, so an evening receipt, payment or order belongs to the day the building worked.

Nothing yet.

## [0.97.0] - 2026-12-30

### Fixed

- A payment and a write-off are dated against the warehouse day the bill was issued, and the days-to-pay
  pages count on the same calendar, so an evening bill no longer reads a day older than it is.

Nothing yet.

## [0.96.0] - 2026-12-30

### Fixed

- The rule that a delivery cannot be expected, or an order wanted, before the document was written now
  compares the two days on the warehouse calendar, so a document written late in the evening cannot name
  a day the building has already left behind.

Nothing yet.

## [0.95.0] - 2026-12-30

### Fixed

- The movement-by-month page and the correction-churn page read days on the warehouse calendar, and a
  promise is judged against the warehouse day the money arrived, so a document written and corrected in
  one evening is one day's work and an evening payment keeps the promise it was given.

Nothing yet.

## [0.94.0] - 2026-12-30

### Fixed

- The throughput page buckets moves by the warehouse day and cuts its window on warehouse midnights, and
  the cash page buckets money by the warehouse month, so a day's or a month's figures no longer lose the
  evening's rows at both ends.

Nothing yet.

## [0.93.0] - 2026-12-30

### Fixed

- The basket window, the late list, the cycle page and the customer-base page now measure days on the
  warehouse calendar, so an order placed or shipped late in the evening belongs to the day the building
  worked.

Nothing yet.

## [0.92.0] - 2026-12-30

### Fixed

- The chase list, the collections page, the credit-hold page, the credit-lag page, the last-credit page
  and the allowances window now measure days on the warehouse calendar, so money and letters recorded
  late in the evening stop landing on the day before.

Nothing yet.

## [0.91.0] - 2026-12-30

### Fixed

- A command that writes a file refuses to replace one that is already there unless the run passes
  `--force`, so `report --csv`, `export --out`, a reminder letter or a saved list can no longer destroy a
  file somebody had.

## [0.90.0] - 2026-12-30

### Fixed

- Days are the warehouse's days. `day_of` turns an instant into the calendar date the facility was
  working, and the cash page, the ageing page and the disputes page now read it, so money and arguments
  recorded late in the evening stop landing on the day before.

Nothing yet.

## [0.89.0] - 2026-12-30

Nothing yet.

## [0.88.0] - 2026-12-30

Nothing yet.

## [0.87.0] - 2026-12-30

Nothing yet.

## [0.86.0] - 2026-12-30

Nothing yet.

## [0.85.0] - 2026-12-30

Nothing yet.

## [0.84.0] - 2026-12-29

Nothing yet.

## [0.83.0] - 2026-12-29

### Added

- `bay report place-supplier-share` says whose pallet each place is holding, so a shelf that needs four
  suppliers' agreement before it can be cleared reads as mixed.
- `bay report item-suppliers` counts the suppliers behind each item, so an item that has only ever
  arrived from one company reads as the single point of failure it is.
- `bay report supplier-share` shows what part of the stock each supplier sent, so a building that leans on
  one delivery is visible before that delivery stops.
- `bay report receipt-cancel-share` ranks suppliers by the share of their deliveries that were closed
  instead of posted, so a supplier whose dates cannot be planned on is named rather than felt.
- `bay report cancel-share` ranks customers by the share of their orders they take back, and
  `bay report hold-share` does the same for the lots each supplier sends that end up stopped.
- `bay report draft-orders` lists the orders still in draft with their age and lines, so a half-typed
  order stops reading as work in hand.
- `bay report receipt-post-lag` and `bay report count-post-lag` measure how long a receipt and a count
  waited between being written and being posted, the two documents whose delay leaves the book wrong.
- `bay report place-age` and `bay report lot-age` date the stock that has stopped moving, by the place it
  stands in and by the pallet it came on, so fresh stock cannot hide behind an old lot.
- `bay report reject-share` ranks suppliers by the share of their lots that were rejected, which is the
  only way a supplier problem shows up before somebody reads every lot.
- `bay report draft-counts` lists the counts still in draft with how long each has been open and how
  many lines are left, so work that was started and dropped stops looking like work in hand.
- `bay report pick-lag` measures the wait between an order opening and its pick, the first half of the
  wait that `pack-lag` and `ship-lag` finish.
- `bay report pack-lag` measures the wait between a pick and a pack from the audit trail, so a staging
  bay that fills with finished-but-unpacked orders is visible.
- `bay report ship-lag` measures the last wait in an order's life, from the pack to the departure.
- `bay report hold-by-item` says which items cannot be sold, so the buyer knows what to stop ordering.
- `bay report hold-by-place` says where the held stock is standing, so a quarantine spread over six
  shelves is six known walks rather than a search.
- `bay report expiry-by-item` names the items about to go off with their soonest date, so the buyer knows
  what to stop ordering and the picker knows what to move first.
- `bay report chase-by-place` says where the waiting stock is standing, counting stock with no place
  recorded under the dock, so the walk to fetch it is planned rather than discovered.
- `bay report lot-hold-reasons` adds the held lots up by the reason written on them, matching the same
  sentence in another case as one reason, so the fault that keeps stopping stock is one row.
- `bay report expiry-by-place` turns the expiring stock into a round of the warehouse: which shelves hold
  what goes off, how much and the soonest date, with the count of places to walk.

### Fixed

- The "that location does not hold this much" rule was written twice, once for a transfer and once for a
  write-off. It now lives in `stock.require_held`, beside the ledger it reads, so both paths and any future
  one that takes stock out of a place refuse alike.

## [0.82.0] - 2026-12-29

### Fixed

- The partner-role rule now lives in one place (`partners.require_role`) and every writer that names a
  partner in a role asks it: a receipt, an order, a bill, a lot and both correction paths. A receipt could
  be opened for a customer, which the order path had always refused, and the four copies of the rule that
  did exist are gone.

## [0.81.0] - 2026-12-29

### Added

- `bay stock replenish` answers the same question for one item, at the shelf: what the open orders
  want, what the face holds, how much to carry forward and whether the bulk can cover it.
- `bay report receipt-gaps-by-supplier` adds the receipt gaps up per supplier, so a company whose
  deliveries keep disagreeing with the paperwork is a conversation rather than fifty corrections.
- `bay report replenish` compares each item's pick face with the open order demand and says how much to
  carry forward, counting apart the items whose bulk cannot cover it.
- `bay report expiry-soon` lists the lots that expire inside a window, soonest first, with the place holding
  each and how many days are left, so the stock is sold or moved while somebody can still act on it.

## [0.80.2] - 2026-12-29

### Fixed

- A receipt's expected day and an order's requested day now refuse a date before the document was
  written, the rule a payment, a credit note, a fee and a write-off already applied to their own day.
  Both accepted 2020 on a document written today.
- A receipt line now refuses an expiry on or before the receipt day, which is the rule the lot itself
  enforces when the receipt is posted. The line was accepted and the posting failed later, after the
  delivery note was already on file, with the pallet and the paperwork disagreeing about the date.

## [0.80.1] - 2026-12-29

### Fixed

- A stock write-off now refuses a blank reason, the way the money write-off, a credit note, a fee, a
  void and a dispute already did. It recorded a movement with no answer to where the stock went, which is
  the one thing the record exists for.
- A void invoice now refuses a payment, a credit note and a write-off with the same sentence a fee already
  gave. The three money paths only checked the open balance, which a void bill reports as zero, so they
  answered "more than this invoice still owes" about a bill that was cancelled rather than owed nothing.

## [0.80.0] - 2026-12-29

### Added

- `bay report pick-short` checks every open order at once and lists the ones that cannot be picked in
  full, with how much is missing, so a shortage is a morning's list rather than a surprise.
- `bay order pickable` checks an order's lines against the stock on pick faces, so a shortage is found
  before the van is booked rather than at the shelf.
- `bay report credit-calls` narrows the exposure book to the customers past their limit, with the number to
  ring and how far over they are, so the Monday call list is one page.
- `bay report item-pickable` splits each item's held stock into what a picker can reach and what is
  stuck in receiving, so stock that is there and unpickable stops reading as available.
- `bay report supplier-gaps` lists the suppliers we have taken deliveries from and cannot ring, busiest
  first, so the number worth chasing is at the top.
- `bay stock places` lists the places one item's stock sits in, with the quantity and lot count in
  each and how much of it is pickable, so six walks are visible before the pick list is printed.
- `bay report chase-list` turns the putaway worklist into calls: one row per receipt with stock waiting, the
  supplier, the number to ring and how long it has waited, with the suppliers nobody can ring counted too.

## [0.79.0] - 2026-12-29

### Added

- `bay report receipt-line-gaps` checks each posted line against its own lot's movement, so two lines
  that move each other's quantity no longer cancel out and hide a shortage.
- `bay report gate-list` prints the live suppliers with a number, by name, as the sheet the door keeps:
  a driver at the wrong entrance becomes a call.
- `bay report phone-coverage` counts how many live partners on each side carry a telephone number,
  so a half-filled contact list reads as one instead of looking finished.
- `bay lot placement` shows where one lot's stock sits, place by place, and how much of what was
  received never reached a shelf, so a pallet in the wrong bay is answerable without a walk round.
- `bay report putaway-worklist` lists the posted receipt lines still waiting for a shelf, oldest first,
  with what each claims, what has arrived and what is left, and exports as CSV.

## [0.78.0] - 2026-12-29

### Added

- `bay report change-volume` adds the audit log up by the kind of record it touched, with how many
  records and actors that writing spread across, so a clean-up reads differently from a backlog.
- `bay report putaway-lag` measures the wait between posting a receipt and the first placement of its
  stock, counts the receipts whose stock was never placed, and prints waits over an hour in hours.
- `bay location history` closes the change-log family: a location's resizes and renames are readable with
  the actor and the detail, the way receipts, orders, items, lots and invoices already are.

## [0.77.0] - 2026-12-29

### Added

- `bay report receipt-gaps` checks every posted receipt's ledger against its lines and lists the ones that
  do not add up, worst gap first, saying whether each is short or over.
- `bay receipt trace` puts a receipt's lines next to the stock movements recorded under it, adds the putaway
  moves for its lots, and says whether the ledger moved exactly what the lines claim.

## [0.76.0] - 2026-12-29

### Added

- `bay report correction-churn` splits corrections into same-day slips and later ones, so a detail put right
  a week after the paperwork travelled reads differently from a typo fixed at the desk.
- `bay item history`, `bay lot history` and `bay invoice history` read the change log of a record the same
  way receipts and orders do: every action, the actor and the detail, newest first.

## [0.75.0] - 2026-12-29

Nothing yet.

### Added

- `bay report corrected-drafts` lists the receipts and orders that had a detail corrected after they were
  written, how many corrections each took and whether it had already been posted or shipped.
- `bay receipt history` and `bay order history` show every change recorded against a document,
  newest first, with the action, the actor and the detail. The rows were already written; nothing read
  them back for one document.
- `bay receipt supplier` and `bay order customer` correct which partner a draft document belongs to.
  A receipt written against the wrong supplier and an order taken for the wrong customer had to be
  cancelled and rewritten, which loses the lines and the note with them.

### Added

- `bay lot recode` and `bay lot received` correct a lot's code and the day it arrived. Both are read off
  a label at the door and both are wrong sometimes, and the only fix used to be rejecting the lot and
  receiving it again, which throws away the movements of a pallet that did exist.

## [0.74.0] - 2026-12-29

Nothing yet.

### Added

- `bay location mixing` and `bay location max-lots` change what a place may hold: whether it takes more
  than one item, and how many lots of one. Both were fixed when the location was created, so a shelf that
  became a pick face for one fast mover could not be told to stop sharing.

### Added

- `bay receipt note` records what happened at the door on a draft receipt, or clears it. The note is
  where a short delivery or a broken seal goes, and it could only be written when the receipt was created.
- `bay lot supplier` records which supplier a lot came from, or clears it. A lot with no supplier cannot
  be traced back, and the only fix used to be rejecting the lot and receiving it again, which throws away
  its movements.

### Added

- `bay item shelf-life` records how long an item keeps, or clears it. A supplier who changes a recipe or
  a pack changes how long the product keeps, and the book kept the old number: every lot was dated against
  a life nobody claimed any more.
- `bay order note` records what the next person needs to know about an order, or clears it. The note is
  where the promise made on the phone goes, and it could only be written when the order was entered.

## [0.73.0] - 2026-12-29

Nothing yet.

### Added

- `bay order requested` records the day a customer asked for, or clears it. That date is the promise the
  warehouse works to, and a customer who moved a delivery had no way to say so short of cancelling the
  order and rewriting it, which loses its lines and its note.

### Added

- `bay receipt expected` records the day a draft delivery is expected, or clears it. A supplier who moves
  a delivery, or a note that arrived without a date, used to mean cancelling the receipt and writing it
  again, which loses its lines and its note.

### Added

- `bay item case-size` records how many units a case holds, or clears it. A supplier who changes the
  packing left the old number on the item, so picks were counted in a case that no longer exists and the
  price agreed per case stopped matching what arrived.

### Added

- `bay item weight` records what one unit weighs, or clears it. The weight was set when the item was
  created and never again, so a changed pack or a gram figure typed into a kilogram field left the carrier
  pricing the wrong number with no way to correct it short of recreating the item.

### Added

- `bay partner email` records where a partner is written, or clears it. The address could only be set when
  the record was created, so a customer that changed bookkeeper, a supplier that moved to a shared inbox or
  a typo found weeks later kept the wrong address and the bills kept going to it.

## [0.72.0] - 2026-12-29

### Added

- `bay report write-off-items` adds the write-offs up by item. An item written off once is a pallet that
  was dropped; an item written off every month is a product the warehouse cannot hold, whether it expires
  before it sells or is too fragile for the handling class it carries.

### Added

- `bay report write-off-places` adds the write-offs up by location. One write-off at a shelf is an
  accident; write-offs that keep landing at the same shelf are a place - a corner where pallets get
  knocked, a bay nobody can reach - and the place is what somebody can fix.

### Added

- `bay report transfer-pairs` adds the transfers up by the pair of places they went between. Stock that
  keeps going from a bulk shelf to a pick face and back was stored in the wrong place, and a pair that
  keeps appearing is the cheapest evidence of a layout problem.

### Added

- `bay report transfer-log` lists every transfer between two locations, newest first, with the item, the
  units, both places and the note. Transfers were only readable by opening two locations' ledgers side by
  side, which is not how the question "why is this stock here" gets asked.

### Added

- `bay report write-off-reasons` adds the write-offs up by reason. One write-off is a decision about one
  pallet; fifty in a month are a pattern - damage at one location, expiry on one item - and the pattern is
  what somebody can act on.

### Added

- `bay report write-off-log` lists every write-off with the item, the place, the units and the reason
  somebody gave. The ledger keeps them but nothing listed them: the movement pages are per item and per
  location, so a month of write-offs had to be assembled by hand.

Nothing yet.

### Added

- `bay receipt copy` takes one receipt's supplier and lines into a new draft, lot codes and dates
  included. A supplier's delivery note repeats week after week, and writing it again by hand is where a
  lot code gets mistyped, which is a pallet nobody can trace later.

### Added

- `bay order copy` takes one order's customer and lines into a new draft with a number of its own. Half
  of what a warehouse ships is the same order as last time, and repeating it meant reading the old one and
  typing every line again, which is where a quantity gets transposed. It copies what was ordered, not what
  happened: no allocation, no pick and none of the original's dates.

### Added

- `bay stock move` moves stock from one location to another, writing both legs under one reference so the
  item's total does not change and the ledger shows one movement rather than two unrelated ones. Until now
  nothing moved stock between two shelves: putaway only fills one from the dock.
- `bay stock write-off` takes stock off a location on purpose, with the reason on the ledger row. Damaged,
  expired and sampled stock used to be written as a count correction, which says the shelf disagreed with
  the book when in fact somebody made a decision.

## [0.71.0] - 2026-12-29

### Added

- `bay item trace` lists every document that names one item - the deliveries that brought it, the orders
  that asked for it and the lots that carry it - newest first. Those are the records an audit asks for
  when a batch is questioned, and finding them meant searching three lists by hand.

### Added

- `bay location ledger` lists every movement in and out of one location with the quantity after each. A
  count variance has to be walked back to a movement to be explained, and none of the pages did that for
  one place: the item ledger is per item and the stock page is a snapshot.

### Added

- `bay lot trace` lists every movement of one lot, newest first, with the document that caused it. The
  item ledger follows an item as a whole and says nothing about which pallet, so a recall could not
  follow one delivery from the door to the customer without reading the whole ledger.

### Added

- `bay lot show` puts one lot in full on one page: the item it holds, the supplier that sent it, both
  dates, its status and the reason for a hold, and how much of it is still on a shelf. Reading that used
  to mean holding the lot list, the supplier list and the stock list side by side, which is exactly when
  nobody has time for it.

Nothing yet.

## [0.70.0] - 2026-12-29

### Added

- `bay report locations-overfilled` lists the locations holding more units than their capacity, with the
  overflow. Capacity is what the putaway rule reads, so a location over it means the rule worked from a
  number the shelf does not have and the next putaway aimed there fills a shelf that is already full.

### Added

- `bay report receipts-expected-today` lists the deliveries expected today with the supplier bringing
  each. Today's dock plan is the one page a receiver can act on - which doors are taken, which suppliers
  to expect, what has to be clear before they arrive - and it was being built by hand every morning from
  a list sorted by number.

### Added

- `bay report partners-odd-terms` lists the live customers whose payment terms fall outside the shapes
  businesses work in. Eleven days or thirty-seven is a number somebody typed rather than a term somebody
  agreed, and it lands the bill on a day no chase list looks at because the ageing buckets are built on
  the usual shapes.

### Added

- `bay report items-case-of-one` lists the active items whose units per case is exactly one. A case of
  one says every unit is its own box: the pick is never consolidated, the case count on a label means
  nothing, and a supplier quoting per case is quoting per unit without saying so.

### Added

- `bay report partners-carrier-supplier` lists the live partners that are both a carrier and a supplier.
  Freight paid to them is invoiced against one code and stock received from them against another, so the
  two never meet and a claim for a damaged delivery is argued with a record that shows one side.

### Added

- `bay report supplier-drip` lists the suppliers with three or more receipts posted in the last week.
  Each delivery needs a door, a signature, a putaway and an invoice to match, and the stock arrives in
  pieces too small for the shelf it was meant for: that is a receiving cost nobody ordered.

### Added

- `bay report orders-same-customer-open` lists the customers with two or more orders that have not
  shipped, with the order numbers. Two open orders for one customer is two picks, two walks and two
  deliveries where one would do, and it is often what happens when the second order is taken without
  looking up the first.

### Added

- `bay report lot-code-collisions` lists the lot codes two or more items answer to. A lot code is how a
  delivery is named after it leaves the dock, so when the same code covers two items a recall gets two
  answers and has to pull both or guess which one is meant.

### Added

- `bay report expected-load` lists the days with three or more deliveries expected, the busiest first,
  with the suppliers due. The dock plan works one day at a time, so the day it breaks is the day nobody
  added up: each receipt looks ordinary on its own and the backlog is only visible across them.

### Added

- `bay report mixed-locations` lists the locations holding stock of two or more items, and says whether
  the location allows mixing at all. A shelf with two items on it is where a pick goes wrong: the label
  names a code and a place, and the picker in front of it has to read twice.

Nothing yet.

## [0.69.0] - 2026-12-29

### Added

- `bay report items-blocked-with-lots` lists the blocked items whose lots still hold units. Blocking an
  item stops it being ordered and the lots behind it stay available, so the stock is allocated to
  nothing, counted at every count and held in every total while the catalogue says it may not be sold.

### Added

- `bay report partners-zero-limit-ordered` lists the customers whose credit limit is zero and who still
  have an order that has not shipped. A limit of zero is a wall in front of new orders and does nothing
  to the ones already written, so the order fails at the next step and the refusal reads like a limit
  being reached rather than a decision somebody made.

### Added

- `bay report stock-single-unit` lists the items whose stock comes to exactly one unit: the last of a
  case, the survivor of a broken pack, a sample. It fills a location, it is counted at every count, and
  it will never fill an order on its own.

### Added

- `bay report receipts-one-line` lists the posted receipts with exactly one line. Such a delivery cost
  as much to take in as any other - a door, a signature, a putaway and an invoice to match - for one
  product, which is sometimes exactly what was ordered and often what a split delivery looks like.

### Added

- `bay report bills-one-line` lists the live bills with exactly one line. That is usually a correction
  posted by hand rather than a period priced by the book, which is legitimate, and it is also what a bill
  looks like when the period it claims to cover was never priced, so the single line is worth reading.

### Added

- `bay report customers-one-item` lists the live customers whose orders name exactly one item. The
  second sale is always cheaper than the first, and a buyer with one product on their account has no
  reason to stay when that product runs out, so the list is the cheapest growth the book has.

### Added

- `bay report suppliers-one-item` lists the live suppliers whose receipts name exactly one item. Such a
  relationship hangs on a single line: there is no second product to fall back on when that one runs out,
  nothing to negotiate over, and no way to spread a late delivery across a range.

### Added

- `bay report orders-due-week` lists the open orders whose requested date falls in the next seven days,
  the soonest first. The week ahead is the last horizon a warehouse can still do something about: stock
  can be moved, a supplier called, a customer told, and an order due inside it that nobody allocated is a
  promise already running out.

### Added

- `bay report lots-available-expired` lists the available lots whose expiry date has passed. The
  allocator skips a lot on hold and a lot rejected and has nothing to say about a date, so those units go
  on a pick and reach a customer already out of date: nobody chose that, it is what happens when the date
  passes and nothing changes the lot's status.

### Added

- `bay report lot-fragmentation` lists the items whose stock sits in four or more lots. Every lot is a
  separate decision at pick time: the picker walks to each one, the allocator sorts them by date, and a
  count reconciles each separately, so an item spread that wide costs a walk on every order for it.

Nothing yet.

## [0.68.0] - 2026-12-29

### Added

- `bay report held-partners-ordered` lists the customers on credit hold that still have an order which
  has not shipped. A hold stops new orders and does nothing to the ones already written, so the order
  fails at allocation or ships anyway: the stock leaves for a customer somebody decided to stop selling
  to, and nothing on the order page says the account is held.

### Added

- `bay report lots-held-with-stock` lists the lots on hold that still have units on the shelf. A hold
  is the softer stop and it is meant to end, so a hold nobody lifted is stock the warehouse paid for and
  cannot sell, and it does not appear in a shortage because the ledger still counts it.

### Added

- `bay report items-never-received` lists the active items no lot names. The catalogue promises stock
  nobody has ever held: an order for one opens, allocation finds nothing, and the shortage it creates is
  blamed on a supplier who was never asked.

### Added

- `bay report partners-credit-zero` lists the live customers whose credit limit is exactly zero. That is
  not no limit but a wall: every order fails the exposure check, so the customer cannot buy at all, and
  the refusal reads like a limit being reached rather than a number somebody typed.

### Added

- `bay report items-zero-shelf-life` lists the active items whose shelf life is zero days. A zero says
  the item expires the day it arrives, which is never what anybody means: it is what a blank looks like
  once somebody typed a number, and its effect is real because every lot of that item is expired from the
  moment it is received.

### Added

- `bay report partners-email-invalid` lists the live partners whose address cannot be sent to: no at
  sign, two of them, a space in the middle or nothing after it. Each is a bill that bounces hours later
  and a reminder nobody sees, and none of it is visible on a partner list that shows the field as
  filled.

### Added

- `bay report lots-no-supplier` lists the live lots with no supplier recorded. A lot is the unit a
  recall works on, so a lot with no supplier cannot be traced back at all: a recall has to guess, and the
  cost of guessing wrong is every unit of the item rather than one delivery of it.

### Added

- `bay report partners-zero-terms` lists the live customers whose payment terms are exactly zero days.
  Zero is a decision rather than a blank, because the bill falls due the day it is issued, and it is
  often what somebody typed when they meant thirty: the customer is late the next morning and the ageing
  page chases a bill they thought they had a month to pay.

### Added

- `bay report receipts-expected-past` lists the draft receipts whose expected date has passed. Either
  the delivery came and nobody posted it, or it never came and nobody chased the supplier, and both are
  invisible in a list of drafts: a draft is a draft whether it is due tomorrow or was due last month,
  and the second is the only evidence a supplier is late.

### Added

- `bay report stock-in-quarantine` lists the items with units in a quarantine location. Quarantine is
  where stock goes when nobody trusts it yet, and the point of the place is that the stock leaves it one
  way or the other: stock that stays is money frozen in a corner of the building, absent from every pick
  and held in every total without anybody saying why.

Nothing yet.

## [0.67.0] - 2026-12-29

### Added

- `bay report blocked-items-ordered` lists the blocked items a live order still names. Blocking an item
  stops new orders from naming it but does not touch the orders that already do, so the blocked item
  sits on a live order that fails at allocation or, worse, gets picked from the stock the block was
  meant to protect.

### Added

- `bay report receipts-no-expected` lists the draft receipts with no expected date. That date is what
  puts a delivery on the dock plan: it decides which hours are busy, who is called in and whether a
  supplier is late, so a receipt without one arrives unannounced and is received in whatever gap it
  finds.

### Added

- `bay report items-sku-lookalikes` lists the SKUs two active items spell differently but read the
  same: a scan of one does not find the other, an order for one leaves the stock of the other on the
  shelf, and a count reconciles neither. The book refuses a SKU that reads like one already stored, so a
  pair like this arrives through an import, a restore or a hand edit.

### Added

- `bay report partners-email-duplicate` lists the addresses two or more live partners answer at.
  One inbox on two records is a bill that cannot be traced to the right account and a reply from a
  person who may be answering for either, and it is the quickest signal that a duplicate record exists,
  because an address is harder to mistype than a name.

### Added

- `bay report stock-in-staging` lists the items with units sitting in a staging location. Staging is a
  place stock passes through, so stock that stays there is neither on the shelf nor gone: it is missing
  from every pick, it holds the space the next wave needs, and a count of the shelves cannot find it.

### Added

- `bay report suppliers-never-used` lists the live suppliers no receipt names. A supplier record with
  nothing received against it is either a company assessed and never used or a duplicate of one used
  under another code: the first is a relationship somebody thinks exists, and the second is why the same
  purchase cannot be compared with itself.

### Added

- `bay report items-never-sold` lists the active items that have never appeared on an order line, which
  is stock bought on a hope: it takes a place on a shelf, it is counted at every count, and it has never
  earned anything. It is not the same as an item that stopped moving, because it never started.

### Added

- `bay report orders-stuck-picked` lists the orders that were picked and never left. A picked order has
  stock set aside against it: the units are off the shelf, out of the total and promised to a customer,
  so until it ships that stock is neither sellable nor gone, and the order is never late because a
  picked order has no date it must meet.

### Added

- `bay report partners-hold-no-review` lists the customers on credit hold with no review date. A hold
  with no date outlives the problem it was made for: the customer stops being able to order, nobody is
  reminded, and the reason on the record grows older than the debt it was about.

### Added

- `bay report lots-rejected-with-stock` lists the rejected lots that still have units on the shelf.
  Rejecting a lot stops allocation taking it, which is the point, but it does not take the units off the
  shelf: they sit in a location, they are counted at every count, and they appear in no shortage because
  the allocator cannot see them.

Nothing yet.

## [0.66.0] - 2026-12-29

### Added

- `bay report partners-no-email` lists the live customers with no email address, which is a bill that
  can only be posted, a statement that can only be handed over and a reminder that has to be a phone
  call. Plenty of customers prefer the phone, so the list is the first thing to read when nobody answers
  rather than a fault to fix.

### Added

- `bay report partners-both-roles` lists the live partners that are both a supplier and a customer,
  which is a set-off nobody recorded: money owed to them and money owed by them sit on two balances that
  are never netted, and the credit limit that caps what they may owe also hangs over what they are owed.
  Being both is often right, so the list is for reading rather than for changing.

### Added

- `bay report items-no-case-size` lists the active items nobody gave a case size, so every order of
  them is picked as singles: a case gets opened to take one unit and the rest sits on a shelf as loose
  stock nobody counted. It is also the number a supplier's price is quoted in, so a buyer cannot compare
  two quotes without it.

### Added

- `bay report orders-no-requested` lists the open orders with no requested date, which is work with no
  deadline: it never appears on a plan, it never counts as late, and it is picked whenever somebody gets
  to it. It is not a late order, because nothing was promised, and it is not a draft, because a draft is
  not yet work.

### Added

- `bay report lots-no-expiry` lists the live lots of an item that has a shelf life and carry no expiry
  date, which is stock nothing can age: the expiry page cannot warn about it, a pick list sends it out
  whatever its age, and a count cannot say whether it is good. The receipt gate refuses such a line, so
  a lot like this arrives through an import, a restore or a hand edit, which is exactly when nobody
  looks.

### Added

- `bay report partners-duplicate-names` lists the names two or more live partners answer to, which
  is one company counted twice: their bills sit on two accounts, the credit limit covers half of what
  they owe, and the ageing page shows two small balances instead of one large one. Names are compared
  trimmed, with spaces collapsed and case folded.

### Added

- `bay report items-duplicate-names` lists the names two or more active items answer to, which is a
  pick waiting to go wrong: whoever reads an order, a shelf label or a count sheet has nothing to tell
  them apart, so the wrong one is picked and the difference shows up in a count weeks later. Names are
  compared trimmed, with spaces collapsed and case folded.

### Added

- `bay report bills-no-lines` lists the live bills with no lines on them, which is a number with
  nothing behind it: no line can be traced to a rate or a period, and a customer asking what they are
  paying for cannot be answered from the book. It happens when a period priced nothing, when a bill's
  lines were voided one by one, and when an import wrote the header and not the lines.

### Added

- `bay report items-no-weight` lists the active items nobody weighed. Weight is what a carrier
  charges by, so an item with none is a shipment priced by guesswork: the consignment note totals
  nothing for that line, and the carrier either bills the difference later or refuses the pallet at
  the door.

### Added

- `bay report partners-no-credit-limit` lists the live customers nobody gave a credit limit. A limit
  is the only place the book says how much a customer may owe before somebody looks again: without one
  every order passes the exposure check, the credit page cannot say how close they are to anything, and
  the first sign of trouble is a bill nobody wanted written.

Nothing yet.

## [0.65.0] - 2026-12-29

### Added

- `bay report items-no-shelf-life` lists the active items with no shelf life, which is stock that
  never expires on paper: a lot of it is never held to a date, the expiry page cannot warn about it,
  and a pick list sends out the oldest unit without knowing whether it is good. It is right for a can
  and wrong for a yoghurt, so the list is worth reading rather than fixing in bulk.

### Added

- `bay report partners-no-terms` lists the live customers nobody agreed payment terms with. Terms
  are the only thing that decides when a bill is late: without them the ageing page has no date to put
  a bill against, the late-fee rule has no day to start from, and the customer is chased whenever
  somebody remembers. Suppliers are left out, because a supplier paid on invoice is a decision.

### Added

- `bay report orders-no-lines` lists the orders that carry nothing. Such an order is work that does
  not exist: it will never be allocated, picked or billed, and it sits in every count of open orders
  until somebody closes it. It happens when an order is created before the customer decides, when the
  lines move to another order, or when an import wrote the header and not the lines.

### Added

- `bay report receipts-no-lines` lists the posted receipts with no lines on them, which is a truck
  somebody opened and closed: the stock either never arrived, arrived under another receipt, or sits
  on the floor with nothing recording it. It looks like every other receipt in a count, which is why
  it goes unnoticed, and it is obvious in a list of the receipts that carry nothing.

### Added

- `bay report bills-no-customer` lists the live bills that belong to no customer, which is money on the
  book with nobody to ask for it. It is not a zero bill and not a void one: it happens when a partner
  record was deleted, when a bill was imported without its customer, or when the customer was never
  added.

### Added

- `bay report items-no-reorder` lists the stocked items nobody set a reorder point for. An item with
  stock and no point is discovered empty on the day somebody wants it, because nothing was watching:
  the reorder page cannot list it, the cover page cannot count it, and the first sign is a shortage.
  Only items with units on hand are listed, because an item nobody stocks is a decision.

### Added

- `bay report stock-no-lot` lists the units on a shelf that belong to no lot. A lot is how the warehouse
  knows when stock expires, which receipt brought it in and which supplier to argue with, so lot-less
  stock cannot be picked by expiry, cannot be recalled, and has nothing to check a count against. Only
  rows with units are listed, because a lot-less row with nothing on it is not stock.

### Added

- `bay report credit-over-bill` lists the live bills credited back for more than their subtotal, with the
  excess. A credit larger than the bill gave back money the warehouse never took on that bill, and the
  difference lands on another bill or nowhere: it happens when a credit is entered with an extra
  digit, or against the wrong bill, or when a bill was corrected twice.

### Added

- `bay report duplicate-payments` finds the payments recorded twice against the same bill with the same
  reference and amount, which is the commonest way a customer ends up in credit without asking for it.
  A payment with no reference is not matched, because two payments with nothing to tell them apart may
  genuinely be two payments.

### Added

- `bay report overpaid-bills` lists the live bills that were paid more than their total, with the excess
  a refund would be. Money taken beyond a bill is money the warehouse owes back, and it is invisible in
  a cash total because it looks like a good month: it happens when a payment is entered twice, or when
  an old and a new bill were paid in one transfer and both recorded against the new one.

Nothing yet.

## [0.64.0] - 2026-12-29

### Added
- `bay report terms-gap` shows where the terms a customer was given disagree with the terms their bills
  were issued on. A partner record holds the days somebody agreed and every bill holds the day it falls
  due; where the two differ the customer is being chased early or given longer than the record says,
  and neither is visible in a page that reads only one of them.
### Added
- `bay report still-items` lists the items that are holding stock and have never moved. An item that
  arrived and has not moved since is stock somebody bought and cannot sell: it occupies a place, it is
  counted at every count, and it is invisible in a movement report because it has no movements. Only
  items with units on hand are listed, because an item with nothing on it and nothing moving is simply
  one nobody stocks.
### Added
- `bay report credit-on-void` lists the credit notes written against bills that were already voided.
  Money given back on a bill that no longer exists is money given back twice: the bill was unsaid, so
  nothing was owed on it, and the credit then took money off the book that was never on it. It nets
  out in a total and hides in a list of credits, and it is worth finding before a customer is told they
  are in credit.
### Added
- `bay report zero-bills` lists the live bills whose total is zero. A bill for zero is never meant to
  be sent: it happens when a period was priced before the work was booked, when the charges moved to
  another bill, or when a run found nothing to charge. It is invisible in a billing total because zero
  adds nothing, and obvious in a list of the bills that came to nothing.
### Added
- `bay report split-payments` lists the live bills that were paid in more than one payment, with how
  many parts and how long they took. A paid-bills page says a bill was settled and not whether it took
  one transfer or six: a bill paid in six parts is a customer paying what they can when they can, which
  is a credit risk nobody recorded as one. A voided bill is left out, because its payments belong to
  whatever happened next.
### Added
- `bay report expiry-month` shows how many units are due to expire in each month and what part of the
  stock that is. An expiry page lists what is about to go off and not which month will be the expensive
  one: stock that expires evenly is a steady write-off, and stock that all expires in the same
  fortnight is a fortnight to sell it in. Only stock on a shelf counts, because a lot that shipped is
  not going to expire here.
### Added
- `bay report order-kinds` shows how many kinds of item each order asked for, month by month. An order
  line count says how much picking an order was and not whether it was one item in forty cases or
  forty different items: the second is forty walks, forty label reads and forty chances to pick the
  wrong thing. The month is the month the order was created in, which is when the work arrived.
### Added
- `bay report receipt-kinds` shows how many kinds of item each receipt carried, month by month. A line
  count says how much was booked in and not whether one item arrived forty times or forty items arrived
  once each: the second is forty labels, forty putaway decisions and forty places to find, and the two
  are the same number of lines. The month is the month the receipt was created in.
### Added
- `bay report negative-stock` lists the items the shelf ledger says are holding less than nothing. A
  negative balance is never real: it means a movement was written against the wrong lot, a receipt was
  never posted, or a shipment went out before its stock arrived. It is the first thing to look at when
  a count disagrees with the ledger, and it is invisible in a stock total that nets it against the
  shelves that are right.
### Added
- `bay report line-value` shows what an average bill line is worth, by source and by month. A line
  count says how much paperwork a month was and not what a line carried: forty handling lines at a
  pound each and one storage line at forty pounds are the same money and a very different month. A
  voided bill contributes nothing, because its lines are not owed.
Nothing yet.

## [0.63.0] - 2026-12-29

### Added
- `bay report partner-roles` counts the partners the warehouse has in each role. A partner page lists
  the partners and not what the book is made of: forty customers and one supplier is a warehouse that
  stops when that supplier does, and forty suppliers and one customer is a warehouse with one buyer's
  problems. A partner counts once for each role it holds, because one that is both is work in both
  directions.
### Added
- `bay report bill-unpaid-month` shows what part of each month's billing has still not been paid. A
  revenue page says what was billed and an open-bills page says what is owed now, and neither says
  whether a month's bills were paid: a month that billed a thousand and collected two hundred was sold
  on credit that is not working. The share is of the total with tax, because the customer owes the tax
  as well as the work, and a voided bill is left out of both sides.
### Added
- `bay report place-occupancy` counts how many of the warehouse's places hold stock and what part of
  them that is. A capacity page says how full the places are and not how many are in use at all: a
  warehouse with forty places and six in use is paying for thirty-four shelves it does not need, and
  one with thirty-eight in use has no room for the next customer. A place holding only empty lots is
  not in use, because nothing can be picked from it.
### Added
- `bay report place-traffic` counts the movements each place saw and what part of the traffic that is.
  A capacity page says how much a place holds and not how often anybody walks to it: a place with a
  thousand units that never moves is dead space near the door, and one with forty units that moves
  daily is the busiest aisle. Only movements with a place count, because a movement without one is a
  stock correction and not a walk.
### Added
- `bay report supplier-lines` shows how many lines each supplier's receipts carried and what an average
  arrival costs to book in. A supplier page says what a supplier sent and not whether a delivery comes
  as one truck of forty lines or as four trucks of ten, which is four booking-in sessions and four
  sets of paperwork for the same stock. The average is over the receipts that arrived, not over the
  lines that happened to be recorded.
### Added
- `bay report item-moves` counts how many movements touched each item and what part of the handling
  that is. An item page says where an item is and not how often it has to be lifted: an item moved
  once a month is a pallet in a corner, and one moved forty times is the item every picker walks to,
  which is the one worth putting nearest the door. Every kind of movement counts, because every one of
  them is somebody lifting the item.
### Added
- `bay report move-month` counts the stock movements each month wrote, split by kind. A movement page
  says where stock went and not how much the warehouse was handled: a month of receipts and putaway is
  a month of trucks and floor space, and a month of picks and shipments is a month of aisles, and only
  the kind tells them apart. Nothing is excluded, because a reversal is a movement the warehouse
  really did.
### Added
- `bay report order-lines` shows how many lines each order carried, month by month, with the average.
  An order count says how many documents arrived and not how much picking they were: forty orders of
  one line each is forty walks for forty picks, and one order of forty lines is one walk for the same
  work. An order with no lines is still an order and still counted, because somebody opened it.
### Added
- `bay report receipt-lines` shows how many lines each receipt carried, month by month, with the
  average. A receipt page says how many arrivals there were and not how much work each one was: a
  truck of forty lines is a morning of booking in and a truck of one line is a minute, and the two are
  the same receipt in a count. A receipt with no lines is still a receipt and still counted, because
  somebody had to open it.
### Added
- `bay report credit-share-month` shows what part of each month's own billing was given back in credit
  notes. A credit page says what was given back and not what part of the month that was: a month that
  billed a thousand and gave back three hundred produced seven hundred, and a book whose billing grows
  while its credits grow faster is a book buying revenue. The share is of the subtotal, before tax.
### Changed
- `scripts/release.py --run-gate NAME` runs one named gate and records it, so a suite too slow for one
  call can be walked a gate at a time. The gates and their commands are unchanged and every result is
  written by the gate itself; `--tag` still refuses until every gate the tree needs is recorded green
  for the commit being tagged.

## [0.62.0] - 2026-12-29

### Added
- `bay report receipt-late` shows how many receipts a month were posted after the day they were
  expected, with the worst wait and the share that was late. A receipt page says what is waiting and
  not how often a supplier's promise was missed in the way the warehouse feels it, which is how long
  after the promised day the stock was booked in. A receipt with no expected day is unscheduled rather
  than late, and one never posted is still waiting, which is a different page.
### Added
- `bay report tax-rate-bills --percent RATE` lists the live bills charged at one rate, with the customer,
  the period, the subtotal and the tax. A rate page says how much tax each rate produced and does not
  hand anybody the bills behind one rate, which is what an accountant asks for: every bill at fourteen
  percent, so the figure can be checked against the return rather than trusted. A voided bill is never
  on the list, because it is not part of any return.
### Added
- `bay report order-customer-share` shows what part of the order book belongs to each customer. An
  order page says what is waiting and for whom and not that half the book belongs to one customer
  whose orders arrive in a single morning, which is the number that decides how much of a week can be
  planned around one account. The share is of the orders and not of the units, because an order is a
  document somebody has to pick and pack whatever is on it.
### Added
- `bay report credit-repeat-bills` lists the live bills that took more than one credit note, with how
  many and what they have cost so far. One credit on a bill is a correction; three on the same bill is
  a bill that was wrong in three ways or a customer being bought off one note at a time. The notes
  carry the bill they came off, so the list is a group-by over rows already on the record. A voided
  bill is left out, because the notes against it are part of the same withdrawal.
### Added
- `bay report bill-due-gap` shows how many days each customer actually gets between the end of a period
  and the day the bill falls due, with the shortest gap they have been given. A customer page records
  the terms somebody agreed and not the terms the bills were issued on: a customer on thirty days
  whose bills fall due three days after the period ends is being chased on terms nobody agreed. A bill
  with no due day is counted separately, because it is the one thing worth chasing first.
### Added
- `bay report payment-no-reference` lists the payments recorded with no reference on them, with the
  bill each one paid and what it came to. A payment with a reference can be found again in a bank
  statement and argued about with the customer; one without a reference is money that arrived and
  cannot be proved to have arrived from anybody. A reference of spaces counts as none, because a
  space is not something a statement will match.
### Added
- `bay report place-kinds` counts the kinds of item each place holds, with the units they come to. A
  place holding one kind can be picked without reading a label, and a place holding forty kinds makes
  every pick a search. The count is of kinds and not of units, because a place with a thousand units
  of one item is one kind and one pick, and a place with nothing in it holds no kinds.
### Added
- `bay report item-places` counts the places each item is sitting in, with the units it has there. An
  item on one shelf is a pick, and the same item on six shelves is six picks for one order line. The
  shelf ledger already says where every lot is, so the count is over rows that exist and nothing has
  to be recorded twice. An item with nothing on hand is not a row, because it occupies no places.
### Added
- `bay report bill-line-share` shows what part of a month's bill lines and of its money each source of
  charge is. A charge-mix page says how the shelf and the work divide for a customer and not how many
  lines each source needs: storage is one line per customer and handling is one line per document, so
  a month whose money is mostly storage can still be a month of hundreds of handling lines somebody
  had to price. A voided bill contributes nothing, because its lines are not owed.
### Added
- `bay report credit-bill-share` shows what part of the live bills were given a credit, how many notes
  that took and what they came to. A credit total says what was given back and not how many bills
  needed giving back: one bill in fifty is an occasional mistake, and one bill in three is a rate that
  is wrong everywhere and is being fixed one bill at a time. A voided bill is left out, because it was
  billed and unsaid and never became a bill anybody paid.
Nothing yet.

## [0.61.0] - 2026-12-29

### Added
- `bay report disputed-bills` lists the bills being argued about, one row each, with the customer, the
  period, the reason as it was recorded and what the bill comes to. A dispute page counts the money and
  the reasons and does not hand anybody the list to work through; the list is what a credit controller
  needs, and it is a read of rows already on the record. A voided bill leaves the list, because the
  argument was settled by unsaying it.
### Added
- `bay report receipt-supplier-share` shows what part of the receipts each supplier sends and how many
  of them were posted. A supplier page says what a supplier sent and not what part of the arrivals one
  supplier is: a book where a third of the trucks come from one dairy is a book that stops when that
  dairy does, and the dependency is invisible in a list of receipts that were all posted on time. The
  share is of the receipts, because this is a question about arrivals and the work each one costs.
### Added
- `bay report customer-last-credit` shows how long each customer has gone without a credit note,
  measured against the newest note in the book. A credit is a cost, so this page reads the other way
  round from the last-bill page: a customer not credited in months is one whose bills are right, and
  one credited every month is a rate or a process that keeps being wrong. A customer with no credit at
  all is shown as never, which for them is the whole book.
### Added
- `bay report order-status-share` shows what part of the order book is in each state. A count of open
  orders says how much work is waiting and not whether the waiting is spread or piled in one place: a
  book of a hundred orders with ninety still unallocated is a warehouse that has taken the orders and
  not started, and the same ninety allocated is a warehouse waiting for a picker. Every order counts,
  because the question is what the book is made of.
### Added
- `bay report handling-kind-share` shows what part of the units handled each kind of document is. A
  handling total says what the work cost and not what the work was: units that are mostly receipts are
  putaway, which needs floor space and a morning, and units that are mostly shipments are picking,
  which needs aisles and an afternoon. The share is of the units and not of the money, because the
  money follows the rate card.
### Added
- `bay report location-share` shows what part of the units on the shelves is sitting in each place. A
  capacity page says how full a place is and not what part of the stock is in it: one bulk location
  holding half the units is a warehouse whose picking depends on one aisle. Units are summed across
  the lots inside a location, and a place with nothing on it is not a row, because a share of nothing
  is not a share.
### Added
- `bay report customer-net-billing` shows what each customer was billed net of the credits written
  against them, and what part of the book that is. A billing total counts what went out and a credit
  total counts what came back, and neither answers what a customer is worth: a book whose billing is
  growing while its net is flat is a book buying revenue with credits. The net is the subtotal less
  the credits, before tax, and a voided bill is left out of both sides.
### Added
- `bay report bill-days-month` shows how many days each month's bills covered and what one day of them
  earned. A month of billing is read as a month of storage and it is not always: twenty-eight days in
  February and thirty-one in March earned different money for the same shelves, and a run that billed
  eleven days because the customer came on late is not a month at all. The money is the subtotal,
  before tax, because tax is not earned by the shelf.
### Added
- `bay report receipt-wait` shows how long stock waited between arriving and being posted, month by
  month, with the longest wait of each month. A receipt page says what is waiting now and not how long
  the warehouse has been leaving stock on the floor: a month whose receipts waited four days is a month
  of stock that could not be picked and could not be counted. A receipt that was never posted is
  counted in the month it arrived and left out of the average, because it has not waited a number of
  days, it is still waiting.
### Added
- `bay report order-lead` counts the orders by how much notice they gave, from same day to a week or
  more. A warehouse staffed for the average notice it gets is short-staffed on the days the notice is
  short: an order placed on Friday for Monday is a pick that has to happen before the weekend, and the
  same order placed a fortnight ahead fits wherever the day has room. An order with no day asked for
  is left out, because it has no notice to measure.
Nothing yet.

## [0.60.0] - 2026-12-29

### Added
- `bay report customer-tax-share` shows what part of the tax charged each customer's bills produced. A
  tax total says what the warehouse owes the tax authority and not whose sales it came from: a
  customer who is a tenth of the billing and a fifth of the tax is a customer whose goods carry a
  different rate, which is either a rule that applies to them or a setting that does not. The share is
  of the tax, so a customer billed a great deal at no tax does not read as a share of it.
### Added
- `bay report customer-bill-count` shows how many bills each customer has had and what an average one
  came to. An invoice-size page says how large a customer's bills are and not how many of them there
  were: a customer billed ten small bills a year costs ten times the paperwork of one billed a single
  large one, and the two can carry the same money. A voided bill is not counted, because it was
  billed and unsaid.
### Added
- `bay report stock-share` shows what part of the units on the shelves belongs to each item. A stock
  page says how many units are on hand and where and not whether the warehouse holds a hundred units
  of a hundred kinds or a hundred of three: the second is a warehouse whose space is decided by three
  suppliers and whose picking is three walks. Units are summed across locations and lots, because
  what an item occupies is the whole of it wherever it sits.
### Added
- `bay report customer-paid-share` shows what part of the money received came from each customer. A
  collections page lists what each customer has paid and not what part of the cash one customer is: a
  book where a third of the money comes from one customer depends on that customer, and the
  dependency is invisible in a list of payments that are all in order. The share is of the money
  received and not of the money billed, because a customer who was billed a great deal and paid none
  of it is not a third of the cash.
### Added
- `bay report customer-dispute-share` shows what part of each customer's billing ended up disputed and
  what money the arguments hold back. A dispute total says what is being argued about and not with
  whom: a customer who disputes every third bill is a customer whose rate nobody agreed with them,
  and one who has never disputed a bill is a customer whose terms are worth offering to others. A
  voided bill counts on neither side, because it was billed and unsaid.
### Added
- `bay report customer-void-share` shows what part of each customer's bills was voided and what money
  that took off the book. A void rate says how often the warehouse unsays a bill and not to whom: one
  bill in fifty looks healthy until the fifty belong to one customer whose account is set up wrongly
  every month. The share is of the bills issued to that customer, because a void is a mistake made
  per bill.
### Added
- `bay report customer-credit-share` shows what part of each customer's billing was given back to them
  in credit notes. A customer billed a thousand and credited three hundred is a customer whose rate
  is wrong; one billed the same and credited nothing is a customer whose rate is right, and the two
  look identical in a billing total and in a credit total taken on its own. The share is of the
  subtotal, before tax, because tax is not the warehouse's to give back.
### Added
- `bay report tax-zero-bills` lists the live bills that went out charged at no tax, with the money
  they carried. A rate of zero is a real rate: exports and exempt goods carry it, and a book that
  charges it needs the list of who it was charged to. The same list is how a wrong setting is found,
  because a bill that should have carried tax and did not is invisible in a tax total and obvious in
  a list of the bills that carried none. A voided bill is left out: it has been unsaid.
### Added
- `bay report receipt-month` shows how many receipts arrived each month and how many of them were
  posted. A count of open receipts says what is waiting and not how much stock arrived or how much of
  it was booked in: a month of forty receipts with thirty posted is ten trucks whose stock is on the
  floor and not on a shelf. The month is the month the receipt was created in, which is when the
  stock arrived, not the month somebody posted it.
### Added
- `bay report order-month` shows how many orders arrived each month and what state most of them are in.
  An order page says what is waiting now and not how much work arrived in a month or whether it is
  moving: a month whose orders mostly shipped was staffed rightly, and a month whose orders are
  mostly still open is a backlog that will be felt in the next month's picking. The month is the
  month the order was created in, which is when the work arrived.
Nothing yet.

## [0.59.0] - 2026-12-29

### Added
- `bay report credit-reason` groups the credit notes by the reason recorded on them, with what each
  reason gave back and its share of the money credited. A credit total says what the warehouse has
  given back and not what for: a counting error is a warehouse problem, a late delivery is a
  transport problem, and a note written as goodwill is a decision somebody made on the customer's
  account. The share is of the money, because one large note is a different cost from forty small
  ones.
### Added
- `bay report tax-rate-month` shows which tax rate each month was billed at, with the bills it applied
  to and the tax it produced. A tax page says what was charged and at which rates; it does not say
  when a rate came into use, and a month billed at a rate nobody meant to use looks exactly like a
  month that did not. Zero is a rate like any other here: a month at no tax where every other month
  charged one is a setting that was wrong, not an absence.
### Added
- `bay report dispute-month` shows how many bills each month ended up disputed, what money they held
  back and the share of that month's bills it was. A dispute total says what is being argued over now
  and not when the arguments started; a month that produced a fifth of its bills disputed is a month
  whose work was wrong in a way the customers noticed. The month is the month the billed period ended
  in, so a run that priced the wrong days shows up in the month it priced.
### Added
- `bay report double-billed` finds pairs of live bills for one customer whose periods share a day,
  which is money billed twice and paid twice unless somebody notices. The bill check page looks at one
  bill at a time and cannot see it. An overlap of one day counts, because two bills that both charge
  the first of March charge it twice, and a voided bill is left out so the duplicate still owed is not
  buried under one already unsaid.
### Added
- `bay report credit-month` shows how much was credited back each month, in how many notes, and what
  an average note came to. A credit total says what the warehouse has given back altogether and not
  whether it went back in one large note after a bad month or in a stream of small ones: one large
  note is a single thing that went wrong, and a stream of small ones is a rate that is wrong every
  week. The month is the month the credit was written in, not the month the bill it came off was
  issued.
### Added
- `bay report paid-month` shows what money arrived each month, in how many payments, and what an
  average payment of that month came to. A cash page says what came in and not whether it came in as
  one transfer or as forty cheques: a month of one large transfer depended on one customer paying, and
  a month of forty small ones is a month of collections work that will cost something to chase. The
  month is the month the money arrived in, so a payment against an old bill is cash this month.
### Added
- `bay report last-bill` shows how long each customer has gone without being billed, measured against
  the newest bill in the book. A customer who was billed every month and stopped is the one a
  warehouse loses quietly: nothing fails and no bill goes unpaid, the revenue simply does not arrive.
  A last-payment page shows the customers who stopped paying; this one shows the customers who
  stopped being billed, which is the earlier and cheaper warning. A voided bill does not count as
  being billed, so the silence starts before it.
### Added
- `bay report void-month` shows how many bills each month lost to a void, what money that took off
  the book and the share of that month's bills it was. A void rate over the whole book is an average
  that hides its own history: a bad week followed by four good months reads as a healthy book. The
  month is the month the billed period ended in, so a run that priced a period too early shows up in
  the month it was billed for rather than the month somebody noticed.
### Added
- `bay report period-length` shows how many days each customer's bills cover, with the average and
  the longest. A bill states a period and the money on it, and the two are read as if the period were
  always a month; a bill that covers eleven days because the customer came on late, or sixty because
  a run was missed, carries a month's rates over a different number of days. A customer billed every
  eleven days is billed more often than one billed every thirty-one, and this is the only page that
  shows it. Both ends of the period count, because a period of one day is one day of storage.
### Added
- `bay report dispute-reason` groups the disputed bills by the reason recorded on them, with what
  each reason holds back. A dispute total says how much money is being argued over and not what is
  being argued about: a wrong rate is a card nobody agreed, a wrong period is a run that covered the
  wrong days, and a customer who was never told is a delivery problem rather than a billing one. A
  bill that is both disputed and voided is left to the void page, so a problem is not counted twice.
Nothing yet.

## [0.58.0] - 2026-12-29

### Added
- `bay report paid-customer-month` shows what each customer paid in each month and what an average
  payment of that month came to. A collections page gives the money a customer has paid altogether
  and a cash page gives the month for the whole book; neither says whether a particular customer is
  paying steadily or in one lump after a fight. The month is the month the money arrived in, not the
  month it was billed for, because a payment against an old bill is money this month.
### Added
- `bay report bill-customer-month` shows how many bills each customer got in each month and what they
  came to, with the average bill of that month. A customer page gives one number for the whole
  relationship and cannot say whether the bills are getting smaller, whether the customer was billed
  in every month, or whether a quiet month was a quiet customer or a missed run. A voided bill is
  left out, and the money is the subtotal before tax.
### Added
- `bay report handling-month` splits the handling money and the units moved by month and by kind.
  A handling total is one number for a month of work and hides which part of the work grew: a month
  whose shipments doubled while its receipts halved can carry the same money and be a very different
  month to staff, because shipments leave the building and have to be picked while receipts arrive
  and have to be put away. The month is the month the priced period ended in.
### Added
- `bay report realised-rate` shows what each kind of handling document actually realised per thousand
  units, next to the units it moved. A rate card states cents per unit and a bill charges it, so the
  realised rate should be the card; where it is not, something else is going on, such as a mixture of
  old and new rates inside the period, a minimum charge, or a document priced twice. The rate is per
  thousand units because a handling rate is small enough that cents hide the difference.
### Added
- `bay report storage-kind` divides the storage money between the kinds of place it was charged for.
  A rent total says nothing about which kind of space a customer is really paying for: a book that is
  mostly pick-face rent is a book of fast-moving stock that has to stay reachable, and a book that is
  mostly bulk rent is a book of pallets in a shed. The share is of the storage money only, because
  handling is a different business and mixing it in would move the split whenever a delivery arrived.
### Added
- `bay report billing-volume` counts the bills each month issued with what they carried and what an
  average one came to. A revenue page says what was billed and not how much work the billing was: a
  month of two large bills and a month of forty small ones can bill the same money and cost very
  different amounts to produce, and a month whose bills got smaller while the count held is visible
  only in the average.
### Added
- `bay report early-payment` names the payments that arrived before the day they were due, by
  payment or by customer, with how early each one was. A lateness page measures the customers who
  are late and nothing measures the ones who are not: a customer paying a week early is financing
  the warehouse rather than the other way round, and a book with many of them can carry longer
  terms than one without. A bill with no due date is left out, because there is no day to be early
  for.
### Added
- `bay report last-payment` puts each customer's last payment next to what they still owe, with
  how long the silence has run. An aging page measures the bills; a customer's silence is a
  different signal - one who paid something last week is engaged even with an old bill open, and one
  who has paid nothing for four months is a relationship that has stopped. A customer who owes
  nothing is left out, because there is nothing to chase.
### Added
- `bay report tax-rate` splits the bills and the collected tax by the rate they were charged at, so
  a return can be built from the page. Without it a change of rate looks like a change in the
  business: the money moves and the reason is a percentage nobody wrote down in one place. A bill
  charged at no tax is its own row rather than left out, because zero is a rate the warehouse
  applied.

## [0.57.0] - 2026-12-29

### Added

- `bay report open-days` gives the open book one number: how old the money is, weighted by what is
  owed, with the oldest bill carried beside it. An aging report bands the bills and a board asks for
  a single figure a trend can be drawn from; a thousand pounds open for a year and one pound open
  for a day is not a book that averages six months. The weight is the money still owed, not the
  bill's total, because the part already paid is not still owed.

### Added

- `bay report dispute-rate` puts the disputed bills against the bills issued, month by month, with
  the money they held. A dispute list says what is being argued about now and not whether arguing is
  rare: a month where one bill in fifty was disputed mostly got it right, and one where one in five
  was a month whose bills arrived as a surprise.

### Added

- `bay report tax-customer` splits the collected tax by the customer whose bills produced it, with
  each one's share. A warehouse handing over a quarter's tax has no way of saying which customers
  produced it, which is the first question asked when a rate is queried or a return looks wrong. The
  share is of the tax rather than of the money billed, because a customer on a lower rate can be a
  large part of the revenue and a small part of the tax.

### Added

- `bay report credit-rate` puts the money credited back against what each month billed. A credit
  mix says why the notes were given and a credit size says how big they are; neither says whether
  the warehouse is getting better at billing, and a month that gave back two percent mostly got it
  right while a month that gave back fifteen had a rate card and a work that disagreed.

### Added

- `bay report due-week` bands the open money by the day it is due: already late, the next seven
  days, the eight to thirty after that, and everything later, with the week's total called out. An
  overdue page looks backwards at what should have arrived; a cash week needs the other direction,
  because money already late is a collection call and money due on Friday is a plan. A bill with no
  due date is left out rather than given a day it never had.

### Added

- `bay report payment-reference` names the payments that arrived with no reference at all, with
  what they were worth, how long ago they came and their share of the money received. A payment
  with a reference is matched in a second; one without has to be traced through the amount, the day
  and whoever remembers the customer calling, and the reference is optional on the command, so the
  warehouse's own reconciliation cost is set by how often an operator leaves it out.

### Added

- `bay report writeoff-rate` puts the money given up against what each month billed, so the
  question a credit controller is asked has an answer: a month that wrote off one percent had a bad
  debt, a month that wrote off a tenth never checked its customers. The month is the one the bill's
  period ended in, so the loss sits against the work it came from rather than the month somebody
  finally gave up.

### Added

- `bay report void-rate` counts the bills issued against the ones cancelled, month by month, with
  what the cancelled ones had charged. A voided bill is work done twice - priced, produced, maybe
  sent, then withdrawn - and no page counted the cancelled against the issued: one void a year is a
  typo, a tenth of the bills cancelled is a billing run that is not being checked.

### Added

- `bay report tax-month` separates the tax the warehouse collected from the rent it earned, month
  by month, with the rate read back from the money. Tax is collected on somebody else's behalf and
  sits in the same account until it is paid across; a revenue page shows the total billed and
  quietly counts it as income, and a month with a large tax bill is a month whose cash is not the
  warehouse's to spend. Voided bills are left out, because a cancelled bill's tax was never owed.

## [0.56.0] - 2026-12-29

### Added

- `bay report payment-late` measures each payment against the day it was due rather than the day
  the bill went out, by payment or by customer. The pace page answers how long a customer takes and
  says nothing about whether they broke their word, because the terms are the promise: the only
  number that separates a customer who pays on sixty-day terms in sixty days from one who pays on
  thirty-day terms in sixty is the distance from the due day. A bill with no due date is left out,
  because no terms recorded means nobody promised anything.

### Added

- `bay report open-bills` counts the bills each customer still has open, with what an average one
  owes. A customer owing a thousand pounds on one bill is not the same customer as one owing it on
  nine: the second is nine documents to chase, nine chances for a query and nine payments to match,
  and a collections week planned by money alone plans for the wrong amount of work. A bill paid
  down to nothing is not open.

### Added

- `bay report credit-size` shows what each customer's credit notes are worth and what an average
  one comes to. One customer corrected by two pounds a month and one corrected by two hundred once
  are both "one credit note" on a count, and the second is the one that says the bill was wrong in
  a way that mattered. A credit against a bill that is no longer live is left out.

### Added

- `bay report fee-month` shows what the fees added after issue came to in each month they were
  charged, with their share of the bills of that month. Fees are the part of the bill the rate card
  missed, and a month where they doubled is a month the card stopped describing the work - which is
  a decision about the card, not about the customer. The month is when the fee was charged, because
  the question is when the work was discovered.

### Added

- `bay report customer-first` dates each relationship by its first bill and carries the last bill
  and the money billed in between. A revenue page sums the book and does not say whether it is
  growing from new customers or from the same ones spending more: a customer taken on last month
  and one here since the first bill are told apart by a date that was already stored, and a
  customer whose last bill is old is one the warehouse may already have lost.

### Added

- `bay report rate-history` lists every rate the warehouse has set, with how many charges were
  priced at its value and `--unused` for the ones that priced nothing. A rate card is edited over
  time and the rows look equally important; a rate set from a date that no charge used is a
  decision that never reached a bill - a typo in the date, a change superseded before the next run
  - and it is invisible on a page that lists rates by their value. Two rates with the same value
  cannot be told apart from the charges, so they are reported together rather than inventing a
  distinction the data does not have.

### Added

- `bay report bill-month-open` shows what each month of billing still owes, with the part of it
  collected, oldest month first. An aging page answers how late the money is and a revenue page
  answers what was billed; neither says which months the warehouse is still waiting on, which is
  where a collections week starts. The month is the one the billed period ended in, so it is the
  month the work was done.

### Added

- `bay report payment-day` counts the money received on each weekday, Monday first, with each
  day's share of it. Cash timing is not only how many days a customer takes: a book whose payments
  arrive on Fridays leaves the warehouse financing the weekend, and one whose payments arrive on
  Mondays starts every week with the money already in. The share is of the money rather than the
  count, because one large transfer and forty small ones on the same day are the same day and not
  the same money.

### Added

- `bay report dispute-money` adds the disputed bills up by customer: how many arguments, what they
  hold and how old the oldest one is, with the part of the owed money sitting under them. A dispute
  list says which bills are being argued about; it does not say what leaving the argument open
  costs, because that money is neither written off nor collected and counts against the customer's
  credit the whole time. A bill paid down to nothing holds nothing and is not counted.

## [0.55.0] - 2026-12-29

### Added

- `bay report handling-share` divides the handling money between receiving and shipping, with each
  kind's part of it. A site that spends its day taking deliveries in and one that spends it loading
  lorries can bill the same handling money and need different people, doors and hours, and a
  handling total says nothing about which the warehouse is being paid for. The share is of the
  handling money only, because mixing storage rent in would make the split move whenever the
  warehouse filled up.

### Added

- `bay report customer-yield` sorts customers by what an average bill is worth rather than by what
  they bill in total. A customer billing the same money in one large bill a quarter and one billing
  it in forty small ones a month are the same income and forty times the paperwork, and a revenue
  list sorts them as equals. The average is per bill because the cycle is the cadence page's
  question; this one asks what a single document is worth.

### Added

- `bay report storage-hold` shows the dwell time behind each month of storage money: the units,
  the unit-days and how many days the stock sat, weighted by quantity. A month can earn the same
  money because a lot of stock sat for a few days or because a little stock sat for months, and
  the product hides which. The dwell is weighted rather than averaged over charges, because one
  pallet held for a year and a thousand held for a day are not two equal votes.

### Added

- `bay report supplier-yield` adds the receiving charges up by the supplier whose delivery caused
  them, with what one delivery cost to receive. That is the warehouse's price list read from the
  other side: a supplier whose deliveries arrive in many small lots costs more per unit to receive
  than one sending the same volume in a few, and the difference is the handling rate meeting a
  packing habit. Only receiving charges count - a shipment belongs to a customer, and folding the
  two together would price a supplier for somebody else's order.

### Added

- `bay report item-yield` puts the storage money against the item it was charged for, with each
  item's unit-days and what a thousand of them earned. Inside one storage total, a slow pallet of
  a bulky item can earn more than a shelf of fast movers, because storage is charged by the day the
  stock sits; the charge carries the item, so the money per item was on the record and nothing
  added it up. The yield is per thousand unit-days, so a cheap item held for months and a dear one
  held for days land on one scale.

### Added

- `bay report payment-size` counts the payments behind each customer's bills and what one payment
  is worth, with the payments per bill. A customer settling a bill with one transfer and one
  sending eleven small ones paid the same money and cost very different amounts to reconcile:
  every payment is a line to match, a query when it does not match, and a call when it lands
  without a reference. The measure is per bill rather than per customer, because a customer with
  many bills and many payments may be paying each one cleanly.

### Added

- `bay report line-density` counts the lines behind each customer's bills and what one line is
  worth on average. A bill of forty lines and a bill of two can charge the same money, and the
  first costs far more to produce, check and argue about: every line is a charge somebody can
  question. The value is money per line rather than lines per bill, because many tiny lines and
  many large ones are different problems and only the first is a detail problem.

### Added

- `bay report writeoff-lag` measures the days between a bill going out and the money being given
  up on it, by write-off or by customer. That gap is the days somebody spent chasing: a book that
  gives up in three months and a book that gives up in three weeks look the same on the write-off
  list, and a customer whose bills are written off within days was never really a customer. A
  write-off against a bill that is no longer live is left out.

### Added

- `bay report billing-cadence` measures the days between each customer's bills, shortest,
  average and longest, with the cycle read from the periods the bills cover rather than the days
  they were written. A customer on a monthly cycle whose bills arrive every seven weeks is being
  billed late four times a year and nothing said so: each bill looked fine on its own, and the
  gap is a fact about a pair that no page kept. A customer with one bill has no cadence yet and
  is left out.

### Added

- `bay report location-yield` puts the storage money against the place it was charged for, with
  each location's unit-days and what a thousand of them earned. A storage bill is one number for
  the period and hides the floor: a full aisle at a low rate and a few pallets in a premium bay
  bill the same. The yield is per thousand unit-days because shelves are not the same size, so a
  location that earns more only because it holds more does not read as a better location.

## [0.54.0] - 2026-12-28

### Added

- `bay report fee-lag` measures the days between a bill going out and the fee it turned out to
  need, by fee or by customer. That gap is the warehouse paying for something it had not charged
  for, and a rate card missing a line looks exactly like a rate card that is right until the days
  are counted. A fee on a bill that is no longer live is left out, because a voided bill never
  asked anybody for anything.

### Added

- `bay report credit-use` puts each customer's credit limit next to what they already owe, with
  the headroom left and how much of the limit is used, and `--over` for the customers past it. A
  limit is a number on a record and the money owed is on the bills; the two are only brought
  together when a new order is taken, which is too late to plan for. A customer with no limit
  recorded is not on the page, because no limit is not a limit of zero.

### Added

- `bay report credit-lag` measures the days between a bill going out and the credit note that
  corrected it, by credit or by customer. A credit note is the warehouse admitting a bill was
  wrong, and those days are the days the customer spent believing a wrong number; both days were
  on the record and nothing subtracted them. A credit against a bill that is no longer live is
  left out, because a bill voided for naming the wrong customer is a different failure.

### Added

- `bay report invoice-size` spreads the billed money over fixed bands of bill size, so a book of
  forty small bills and a book of four large ones that bill the same total are told apart. Every
  bill costs a document, a check and a phone call when it is wrong, and a small bill carries the
  same cost as a large one. The bands are fixed rather than fitted to the data, because a page
  whose buckets move is a page two people cannot compare.

### Added

- `bay report terms-money` puts each customer's payment terms next to the money they still owe,
  with the share of the open book sitting on terms longer than a stated number of days. Terms are
  recorded on a partner and nowhere else: the page that lists them says who has thirty days, and
  the page that lists what is owed says how much, and neither says what the terms cost. A
  customer with no term recorded is on the page as "none recorded", because an unwritten term is
  not a short one.

### Added

- `bay report unpriced-receipts` names the posted receipts no handling charge covers, with how
  long each has waited and `--as-of` to ask on another day. A receipt posted after the handling
  pass ran, or a period priced before its documents were posted, leaves work with no charge: the
  stock is on the shelf, the labour was spent, and nothing on either page looks wrong. Only
  posted receipts count, because a draft has not been received yet and billing for it would be
  billing a delivery still on the dock.

## [0.53.0] - 2026-12-28

### Added

- `bay report late-fee-gap` puts the late fee each overdue bill has earned next to the fee the
  bill carries, and names the difference. The quote is computed from the open money and the
  days late so it is always current, while the charge only exists if the pass was run: between
  them sits money the policy says is owed and no bill asks for. A fee counts as charged when the
  reason on it starts with "late fee", which is the string the pass writes, so a fee typed by
  hand for the same reason still counts.

### Added

- `bay report storage-days` puts the unit-days behind each month's storage charges next to the
  money they earned, with the money per thousand unit-days. A month that earns more because the
  warehouse filled up and a month that earns more because the rate went up are the same line on
  a revenue page and completely different news; both numbers were on every charge and nothing
  put them side by side. The yield is per thousand unit-days so months priced at different
  rates land on one scale.

## [0.52.0] - 2026-12-28

### Added

- `bay report concentration` shows each customer's part of the billed money, the largest first.
  A book billing the same total from forty customers and from three is the same number and a
  completely different business, and no total shows it. The share is of the billed money rather
  than the collected money, so a late payment cannot hide a concentration, and a voided bill is
  left out.

### Added

- `bay report rate-drift` reads the rate off every charge and gathers it by month and kind, with
  the lowest and highest rate on each month. A month priced at one rate followed the tariff; a
  month priced at two is a month where something else happened, and the charge carries the rate
  it used rather than the tariff's history. It does not recompute the charge: a tiered tariff is
  priced by blocks, and dividing the money by the quantity would disagree with the bill it is
  checking.

### Added

- `bay report fee-mix` adds the fees charged after issue up by the reason on them, with what
  each reason earned and the part of the billed money it is. The reasons are kept exactly as
  they were written, so two spellings are two rows: a page that guessed which words meant the
  same thing would be inventing a taxonomy nobody agreed to. A fee on a voided bill is left out,
  because the bill it argues with never counted.

## [0.51.0] - 2026-12-28

### Added

- `bay report adjustments` adds up, per customer, everything that moved after the bill went
  out - a fee added, a credit taken off, a write-off giving up on what was left - against the
  money the bill charged, with the net as a share of it. Each change has its own page and
  nothing added them together, so the figure that matters, what the customer was billed against
  what the warehouse ended up collecting, was nobody's page. A change against a voided bill is
  left out: the bill it argues with never counted.

### Added

- `bay report credit-mix` adds the credit notes up by the reason on them, with what each reason
  has cost and the part of the billed money it is. Listed one by one the notes are a pile of
  small amounts; added up by reason they are a bill for something - damage in one aisle, a rate
  quoted wrong. Reasons are kept exactly as the operator wrote them, so two spellings are two
  rows: a page that guessed which words meant the same thing would be inventing a taxonomy
  nobody agreed to. Credits against a voided bill are outside the share, because the bill they
  argue with never counted.

### Added

- `bay report payment-pace` measures the days between a bill going out and the money arriving,
  by customer or by payment. An overdue page says what is late now and not who is slow: a
  customer with one bill a month past its due day and a customer who pays everything sixty
  days after the bill arrives look the same on the day the list is printed. The measure is
  days from issue rather than days past due, because the due date is a term the warehouse set
  and the lag is what the customer actually does; a prepayment counts as no days, not a
  negative one.

## [0.50.0] - 2026-12-28

### Added

- `bay report unbilled-age` ages every charge that has no bill from the day its period ended,
  by charge or into fixed bands of waiting, with `--as-of` to ask the question on another day.
  The unbilled page says what is missing and not whether the gap opened last week or last
  quarter, and the difference decides what to do: a charge from a period that ended days ago
  is a bill still to be written, while one from three months ago is money the warehouse has
  already spent. The bands are fixed rather than fitted to the data, so two readings of the
  page can be compared.

### Added

- `bay report bill-lines` ranks the single charges across every live bill and says what part
  of its bill each one is, with `--dominating` for the lines that are half their bill or more.
  A bill of forty small lines and a bill of one large line and thirty-nine small ones look the
  same in a revenue report and are not the same bill: the second is one charge the customer
  will argue about. The lines were on the record already and nothing ranked them.

### Added

- `bay report handling-volume` counts the documents behind the handling money - receipts and
  shipments - with the quantity they moved and what each one earned, by kind or by month. A
  handling bill says what the work cost the customer and nothing about how much work there
  was: a month of small receipts and a month of a few large ones can bill the same money and
  cost very different hours. The average is per document rather than per unit, because a
  document is what the warehouse has to open, check in and put away once.

## [0.49.0] - 2026-12-28

### Added

- `bay report bill-check` reads every live bill back and checks the three sums it states -
  the subtotal against its own lines, the tax against the bill's own rate, the total against
  the two added up - and names the bills that are off, and which part. A bill is written once
  and never edited, so the arithmetic on it was done on the day it was issued and nothing has
  re-checked it since; a bill that cannot be reconciled from its own page is found by the
  customer first. Voided bills are left out.

- `bay report unbilled` names the charges that were priced and never made it onto a bill: a
  period priced after its bill went out, a bill voided because it named the wrong customer, a
  charge raised by a re-run. The work happened and the warehouse paid for it, and nothing
  asked whether the money ever left. A charge on a voided bill counts as unbilled again,
  because the money it would have collected never did.

- `bay report charge-mix` divides each customer's bill between storage rent and handling
  work, by customer or by billing month, with the share that is work. A total says what a
  customer pays and nothing about why; rent grows with how long the stock sits and carries
  almost none of the labour, while handling is charged per document. The split is read from
  the bill's own lines so the parts add up to a bill that still stands, and a voided bill is
  left out of both halves.

## [0.48.0] - 2026-12-28

### Added

- `bay report billing-lead` measures the days between a period ending and its bill being
  issued, by bill or by month. A bill for a period that ended three weeks ago is one the
  customer has already forgotten the work for, and the lag is the warehouse's rather than
  theirs; both days were on the record and nothing compared them. Voided bills are left out,
  because a bill that was cancelled says nothing about how quickly the books close.

### Added

- `bay report receipt-lead` measures the days between a delivery's receipt being opened and
  being posted, by receipt or by supplier. That gap is the warehouse's own delay and the one
  number that explains why stock which arrived on Monday cannot be picked on Tuesday; both
  days were on the record and nothing compared them. Receipts still in draft are left out -
  they have not finished, and counting them as slow would punish a delivery that arrived an
  hour ago.

### Added

- `bay report audit-summary` adds the audit log up by action and by actor: what kind of change
  happened, how often, and who made it. The log itself is a list of single writes, which is
  what an auditor needs and what nobody can read - two hundred rows saying a partner was
  updated is one fact about a busy afternoon. The rows stay the record; this is a reading of
  them, and it says how many it read so a page is never mistaken for the whole log.

### Added

- Records can be corrected without inventing a new code. `bay item rename SKU --name` and
  `bay partner rename CODE --name` fix a name and leave the SKU or code alone, because those
  are what other systems and every bill quote; the old name stays on the audit row, which is
  what lets somebody work out a month later why a report changed. `bay location resize CODE
  --capacity` changes what a location can hold and refuses a figure below what is already on
  the shelf, so the occupancy page never shows a place nobody can empty.

## [0.47.0] - 2026-12-28

### Added

- `bay report stock-turn` divides what shipped in a window by what is held, annualised, and
  lists the slowest first. The cover page says how long the shelf lasts at the rate it is
  leaving; this asks the question a warehouse manager is measured on - how many times the
  holding passed through - where one turn a year is a shed and twelve is a working warehouse.
  The window is on the page so nobody reads the figure as an audited average.

### Added

- `bay report location-mix` counts the distinct items each location holds, the most mixed
  first. A location holding two items is a pick face somebody designed; one holding forty is
  where things get put when nobody is looking, and every count of it takes four times as long.
- `bay report idle-partners` dates the last thing that happened to each partner - an order, a
  bill, a payment - and lists the records nothing has ever happened to. A partner record is
  cheap to create and never removed, and the person choosing a customer at the counter reads
  past the ones that were never used. Whether to remove one is a decision about the books, so
  the page states the fact and leaves it there.

### Added

- `bay report promise-slips` lists the bills whose payment day was given more than once, the
  most moved first, with every date in order. A customer who promises once and pays is telling
  the truth; one who promises four times about the same bill is telling the person on the phone
  what they want to hear, and the number of moves is the only measure of it - the rows are kept
  precisely because the trail is the fact.
- `bay report basket` counts the distinct items each customer's orders hold inside a window. An
  order of one item is a pick and a pallet; an order of twenty is a walk with twenty stops. The
  two can carry the same value and the warehouse feels them differently.

### Added

- `bay report order-frequency` counts the orders each customer placed inside a window, what
  they came to, and the average size. A customer who orders once a month in one big order and
  one who orders weekly in small ones are the same revenue and a different warehouse: one wants
  a delivery slot, the other wants a lot of picks, and the picking cost sits in the second.
  It reads the order book rather than the ledger, because the question is what was asked for.

### Added

- `bay report zero-stock` lists the active items with nothing on hand, the ones somebody has
  already ordered first. An active item is a promise that it can be sold; when nothing of it is
  in the building the promise is only as good as the next delivery, and the order that arrives
  first is the one that finds out. The page shows what is missing, which a page of quantities
  never does.

### Added

- `bay report capacity` lists the locations at or above a share of their capacity, the fullest
  first, so putaway knows where there is room before the lorry arrives. A location at its limit
  is not a problem until a pallet needs it, and by then the answer is a note on the door.
- `bay report item-spread` counts the shelves each item is held on, the most scattered first,
  with the quantity and the smallest holding. Stock in one place is a short walk; the same stock
  in six places is six walks, and every pick list pays for it. A quantity total hides the
  difference between a tidy item and one put away wherever there was room.

### Added

- `bay report slow-items` dates the last shipment of every active item and lists the ones that
  have gone quiet inside the window: the stock still on the shelf, the last day anything of it
  left, and how long ago that was. A catalogue grows by addition - an item listed for one
  customer stays listed long after that customer stops - and the cost is attention, because
  every report that lists items lists these too. Whether to clear a line is a decision about a
  customer, so the page states the facts and leaves the decision where it belongs.

## [0.46.0] - 2026-12-28

### Added

- `bay report aging --compare-days N` puts each ageing band beside the same band N days ago,
  with the movement. An ageing report is a photograph; the question it gets asked is whether
  the old money is growing, and the total can stay flat while the ninety-day column quietly
  doubles. Only bills that existed on the earlier day are counted then, so a bill issued since
  cannot appear in both photographs and make the old money look as if it never moved.

### Added

- `bay report cash-days` reads the payments one day at a time with a running total. The cash
  report answers a month at a time, which is the right grain for a board and the wrong one for
  a Friday: the question a person actually asks is whether this week brought in what it was
  supposed to. A day with no payment is left out rather than shown as zero, so a gap reads as
  a day nobody paid instead of being buried in a column of zeros.

### Added

- `bay report allowances` groups the write-offs and the credits by the reason somebody typed,
  the most costly first. Two records take money off a bill - the debt given up and the charge
  taken back - and both carry a reason, which is the only place the pattern lives: five
  write-offs for one reason is a customer, five for five different reasons is a process that
  is not working. The reasons are not tidied, because rewriting them would hide the very
  variation that says the paperwork is being made up as it goes.

### Added

- `bay report blocked-stock` names the blocked or archived items that still hold stock: the
  quantity and how many locations it is spread over. Blocking an item stops it being ordered
  and does not take it off the shelf, so that stock is money the warehouse cannot turn into a
  sale and nothing on the stock page says so.
- `bay report draft-receipts` lists the deliveries that were opened and never posted, the
  oldest first, with how long they have been waiting. A draft that stays a draft is stock
  somewhere in the building that the ledger does not know about: nothing allocates it, and the
  shortage it causes looks like a picking problem.

### Added

- `bay report settings-gaps` lists the customers nobody has assessed: no credit limit, no
  payment terms, no late-fee policy. A customer without them is not a customer with a zero -
  they are one the money reports cannot judge, and the pages quietly leave them out, so the
  gap never shows up anywhere.
- `bay report empty-locations` names the locations holding nothing, the biggest spare capacity
  first. A warehouse grows by adding shelves, and the ones that stay empty are the easiest cost
  to see and the hardest to notice: a shelf with nothing on it looks like one waiting for the
  next delivery, right up until the year ends.

### Added

- `bay report unplaced` names the stock that came through the door and has not been put away:
  what is on the dock or in staging, how long it has waited, and how much of it there is.
  Until somebody walks it to a shelf that stock is counted, available to allocate and
  impossible to pick - the picker is sent to an aisle and the goods are still by the door. The
  age is the useful part: a pallet that landed this morning is a task, one that has been there
  a week is a problem.

### Added

- `bay report invoice-gaps` lists the holes in each numbering run: the prefix, the first and
  last number used, and every whole number between them that no invoice carries. A gap in the
  numbers is the first thing an auditor asks about - a number used and destroyed, or one never
  used - and the page states the fact rather than guessing at the reason. The rule lives in a
  function of its own so it can be checked on the arithmetic instead of by issuing two bills.

## [0.45.0] - 2026-12-28

### Added

- `bay report promises --by-month` groups the promises by the month they were made for: how
  many were made, kept, broken and are still standing, and what the broken ones were worth.
  The customer view says who keeps their word; this says when the book is promised to arrive,
  which is the shape of the next few weeks of cash, and a month with three broken promises and
  no kept ones is a month somebody has to be told about now.

### Added

- `bay report customer-base` says who is new each month and who came back, or `--customers`
  for the day each relationship started and the day it last moved. A revenue page says how
  much was billed and not whether the book is growing or being replaced: ten orders from ten
  new customers and ten from the same customer are the same number and completely different
  businesses. A customer counts as new once, in the month of their first order, however often
  they order inside it.

### Added

- `bay report count-accuracy` reads the posted counts back per location: how many were taken,
  how many lines came up short or over, and the net variance. A cycle count finds the truth
  about one shelf on one day and then everybody goes back to work; the interesting fact is the
  pattern, the aisle that disagrees every time somebody walks it and the one that has not
  disagreed in a year. Without it the same locations get counted again and the same ones never
  do.

### Added

- `bay report cycle` measures the days between the day an order was taken and the day it
  shipped, by order or by customer. The fill rate says whether the customer got what they
  asked for; this says how long they waited for it, and a warehouse can fill every order in
  full and still lose a customer by shipping on the last day of the week every week. Orders
  that have not shipped are left out rather than counted as slow: an order still in the
  building is a decision nobody has made yet, not a measurement.

### Added

- `bay report scorecard` puts one customer's year in a row: what was billed, what came in,
  how many orders shipped and how well they were filled, how long they take to pay, what was
  charged after issue, and what is open now against their limit. Every page in the money
  reports answers one question about the whole book, and a customer who is quiet in one is
  loud in another; reading four pages to answer "what is this customer like?" is how a
  decision gets made on the loudest number. Nothing is recomputed here - if a figure is
  wrong, it is wrong in the report that owns it.

### Added

- `bay report fees` reads the charges added after issue back by customer: how many, how many
  were taken back, and what they came to. A charge after issue is the warehouse's own
  correction landing on a customer's bill, and a customer who collects them usually has
  paperwork that disagrees with the goods - worth seeing by name rather than invoice by
  invoice. Reversals are counted apart and netted off, so the total is what the customer
  actually kept.

### Added

- `bay report shrinkage` adds up the two ways stock leaves without a customer - the
  adjustment somebody wrote off and the correction a count posted - per item over a window,
  the biggest loss first, with the note left beside each one. Every other way out has a
  document behind it: a shipment has an order, a return has a customer, a transfer has a
  destination. These two do not, which is exactly why the figure belongs on a page somebody
  reads rather than in a ledger nobody opens.

### Added

- `bay report stock-age` dates every lot still holding stock from the day it arrived, the
  longest-held first, with how long it has been there and when it expires. A warehouse that
  only counts quantity cannot see the pallet that has not moved in a year: it holds a
  location, it may expire, and the money that bought it is asleep, while the stock page shows
  exactly what it showed the day it landed. `--older-than DAYS` narrows the list to the slow
  movers, and the age is counted from the arrival the ledger recorded rather than from the
  paperwork.

### Added

- `bay report fill-rate --by-customer` groups the same window by customer, the worst served
  first. One overall fill rate hides the customer who never gets a full order while everybody
  else does, and that customer is the one who leaves; the grouped list turns one number into a
  list of relationships, with `--csv` for the file.

### Added

- An item can carry the level it should be reordered at (`bay item reorder SKU --at 20`), and
  `bay report reorder` lists the items at or below it, the shortest first, with how much has
  to be bought. The level is a decision somebody recorded, not a threshold a report invented,
  so the page cannot change what the warehouse buys on its own. An item with no level is
  listed separately as undecided: nobody has said when to buy it, which is a different
  problem from a shelf that is nearly empty.

### Added

- `bay report cover` says how many days of each item are left, by dividing what is on the
  shelf by the rate it actually left at in the ledger over the last four weeks - not by a
  forecast somebody typed. Ten of something that ships fifty a week is a problem by Thursday;
  ten of something that ships one a month is a year of cover, and the quantity alone cannot
  tell them apart. An item with stock but no shipments is reported as having no measurable
  cover rather than an invented number, and an item with shipments and an empty shelf is
  named out, which is the row that matters most.

## [0.44.0] - 2026-12-28

### Added

- `bay partner credit-limit --suggest` works a limit out from the customer's own billing
  instead of somebody's guess: what they were billed over the last six months, spread across
  those months, carried for the terms they were given, and given half again as headroom,
  because a limit that fits an average month exactly is a limit that is breached every busy
  one. It prints the figures it used and writes nothing - the limit is still recorded with
  `--amount`, by a person who decided it. A customer with no bills in the window gets no
  advice rather than an invented number.

### Added

- `bay report dormant` names the customers who have stopped: no order and no payment inside
  the window, the ones worth the most first. A customer who stopped buying owes nothing, so
  every receivables page is blind to them, and they are the cheapest sale in the warehouse -
  they already know the place. Each row carries the last order, the last payment, and what
  they were billed in the last year, so the call has a size rather than a name. A customer
  who paid late is not dormant: the money is a sign of life.

### Added

- `bay report plans` reads the instalment plans back: how many parts a plan has, how many were
  paid and missed, what is still to come and the day the next part falls, with the money the
  bill still owes. A plan is a set of promises written when it was agreed, so the page reads
  those promises rather than keeping a second copy of the schedule that could drift from
  them. `--at-risk` narrows the list to the plans where a part was missed and the bill still
  owes money - the ones somebody has to ring about this week.

## [0.43.0] - 2026-12-28

### Added

- `bay partner credit-file CODE` puts one customer's standing on a single page: the limit and
  what is open against it, the hold and the reason it went on, the promises kept, broken and
  standing, the disputes and what they hold, the day money last arrived, and every open bill
  with its due date and how late it is. `--save` writes the same lines to a file, so what the
  terminal shows and what is kept on record are the same document. Every figure comes from
  the module that owns it, so the file cannot disagree with the report beside it.

### Added

- `bay report ar --invoices` writes the open book one row per bill: the customer, the
  currency, when it was issued and due, the total, what was paid, what is left, how late it
  is, whether it is disputed, and the day the customer said it would arrive. With `--csv` it
  is the export a bookkeeper asks for, and it adds up to the same figure the page shows
  because it reads the same invoices and the same balance.

### Added

- `bay lot hold CODE --reason "..."` takes a lot out of circulation with the story attached,
  and `bay lot release CODE` puts it back and clears the reason. Allocation already skipped a
  lot that was not available; what was missing was why, which is the thing the person holding
  the pallet needs. The hold commands accept the code read off the label or the identifier,
  and refuse an ambiguous code rather than guessing which pallet is meant.
- `bay report quarantine` reads that pile back: every held and rejected lot, the reason, how
  long it has sat, and how much stock is behind it. Rejected lots are counted separately,
  because a rejection is a judgement about the stock and does not expire on its own.

### Added

- A hold can carry the day somebody should look at it again (`bay partner hold --review-on`).
  A hold with no date on it is a hold nobody revisits: the customer stops ordering, the
  reason sits on the record, and six months later nobody can say whether it is still true.
  `bay report holds` marks the ones whose day has come, so the review is on the page instead
  of in somebody's memory, and releasing the hold clears the date with it.

### Added

- `bay report holds` reads the holds back: every customer somebody stopped, the reason they
  wrote, how long ago, and how much money is sitting behind the stop. The same page names
  the customers who are past their limit and have sent nothing for a month - the cases a
  hold exists for - as suggestions only, because stopping a customer is a decision a person
  makes, not one a report makes for them. The morning brief carries the count and the money.

## [0.42.0] - 2026-12-28

### Added

- `bay partner hold CODE --reason "..."` stops new orders from a customer, and
  `bay partner release CODE` lifts it. The limit and the hold are different controls: the
  limit is arithmetic on the open book and lifts itself when the money arrives, while a hold
  is a decision a person made and stays until somebody says otherwise. The reason is
  required and travels with the record, because a customer who is stopped with no reason
  written down leaves the next person with nothing to act on. Order intake names whichever
  stop applies, so the desk knows whether to collect money or to ask for the hold to be
  lifted.

## [0.41.0] - 2026-12-28

### Added

- Order intake reads the customer's credit limit before it opens the order. A customer whose
  open money is already past their limit is refused with the figures and the way out, so the
  question is answered at the desk instead of after the goods are picked. A customer with no
  limit on file is never held: nobody assessed them, which is not a limit of nothing.
  `bay order add --allow-over-limit` takes the order anyway, and is the only way past it.

### Added

- `bay report disputes --older-than DAYS` lists only the arguments that have run that long,
  the ones worth escalating instead of the ones raised this morning.
- `bay report ar --by-customer` carries an expected figure per customer: what that customer's
  due promises and dated bills come to, the same overlay the top of the page already shows.

### Added

- `bay invoice import --customer CODE` lets a statement line leave the invoice out: the money
  is settled across that customer's open bills, oldest first, the same walk a transfer takes.
  Without a customer a blank invoice stays a reported problem, and a customer who owes
  nothing is reported as such rather than silently paid.

### Added

- `bay invoice credit-batch` takes one credit off a customer's open bills, oldest first, the
  same walk a settlement takes: each bill takes what it can, a disputed bill is left alone,
  and a credit bigger than the open balance is refused rather than quietly dropped - that is
  a refund, which is a different record.

### Added

- A customer's page is now their whole file: the balance, the limit and the headroom left,
  promises kept and broken, open disputes with the money they hold, the calls that belong to
  them, what was charged after issue and the day money last arrived. It is the screen to
  open when that customer is on the phone, instead of four reports beside it.

### Added

- The chase batch can be narrowed to one customer (`--customer`), and a customer's page now
  carries their promise record beside their balance, so the whole conversation with one
  customer is on one screen.

### Added

- The receivables page and the call list can each be read for one customer (`--customer`),
  which is the view worth having open while that customer is on the phone: their balance,
  what is late, what they promised, and the calls that belong to them.

## [0.40.0] - 2026-12-28

### Added

- `bay report disputes --customer CODE` narrows the disputes list to one customer, which is
  the view to open while that customer is on the phone.

### Changed

- `bay invoice settle` names the bills it left alone because they are disputed, and says so
  plainly when every open bill for that customer is one - a transfer that quietly skips a
  bill reads as a bug to the person who sent it.

### Added

- The morning brief says what is expected to arrive in the next few weeks (`--weeks`, four by
  default) beside what is stuck, so the person doing the morning sees both halves of the
  book before deciding what to chase.

### Added

- `bay report promises --customer CODE` reads one customer's promise record on its own, which
  is the version of that page worth showing to the customer.

### Added

- `bay partner show` says where a customer stands against their credit limit as well as what
  they owe, so the person answering the phone has both numbers on one screen instead of
  opening the exposure report beside it.

### Added

- `bay report collections --since DAY` bounds the chase to the bills issued from that day on,
  so one period's letters can be compared with the one before it instead of reading an
  average over the whole book.

### Added

- The receivables page now says what is expected to arrive in the next few weeks
  (`--weeks`, four by default), taken from the same per-customer forecast as the forecast
  report, so the page answers "what is stuck" and "what is coming" on one screen.

## [0.39.0] - 2026-12-28

### Fixed

- `bay invoice write-off-candidates` has its line in the command reference again, so the
  parser walk and the reference agree about every command the program exposes.

### Added

- `bay invoice chase --save-dir DIR` writes the whole batch of drafted letters into a
  directory, so a morning's chase is a folder of files ready to send rather than lines on a
  screen to copy one at a time.

### Added

- `bay report brief --save-dir DIR` writes every letter the morning drafted into a directory,
  one file per bill, through the same writer `invoice letter --save` uses, so the person who
  signs them has the words ready instead of copying them off the screen.

### Added

- `bay invoice write-off-candidates` takes the decision the candidates report asks for: every
  late bill with nothing paid against it gets its own write-off row with the same reason,
  shown first and written only with `--record`. The row is dated the day the decision is
  taken, never a future day the run was asked to judge the book by.

### Added

- The receivables page counts the promises the money kept and the bills that need a decision
  - far past due with nothing paid against them - so the morning's page says what is working
  as well as what is stuck.

### Added

- `bay report aging --by-customer --promised` puts the promised money on the customer's line
  as well as the band, so the person ringing about a balance can see how much of it already
  has a date against it.

### Added

- The reminder letter's tone now follows the customer's record by default: a customer who
  gave a date and let it pass is asked firmly, and one who has kept their word gets the
  friendly letter. `--tone friendly` or `--tone firm` still says it explicitly, and the
  chase batch decides per customer rather than once for the whole run.

## [0.38.0] - 2026-12-28

### Added

- The morning brief now names the bills that are far past due with nothing paid against them,
  so the decision to chase or write off is in front of the person doing the morning instead
  of buried in a separate report.

### Added

- `bay report overdue --candidates DAYS` lists the bills that are that far past due with no
  payment at all against them: the ones a business either pursues deliberately or writes
  off, rather than leaving on the books to make the ageing look better than the money is.

### Added

- `bay report forecast --by-customer` says which customers the money in the window is coming
  from, biggest first, leaving out disputed bills and bills with no agreed date exactly as
  the week-by-week report does.

### Added

- `bay report dso --by-customer` reads days to payment one customer at a time, the slowest
  first, over the bills that closed by money - a credit or a write-off still does not count
  as a payment, so the two reports cannot disagree.

### Added

- `bay report aging --promised` adds the money a customer has given a date for to each aging
  band, so a band can say how much of its balance rests on a promise rather than on nothing.
  A bill split into a plan counts once, and a promise the money already missed does not
  count at all - it is back to being plain overdue.

## [0.37.0] - 2026-12-28

### Added

- `bay partner history` shows what was changed on one partner and who did it: the terms,
  the credit limit, the late-fee policy and the record itself, newest first, read from the
  audit trail every write already leaves behind.

### Added

- `bay report collections --by-customer` reads the chase one customer at a time: how many
  paid bills were chased, how many letters it took and how long the money took after the
  first one, the slowest customer first, with `--csv` for a file.

### Added

- `bay invoice letter --save FILE` writes the drafted letter, subject line and all, to a
  file, so the person who signs it can paste it into a mail without copying it off the
  screen.

### Added

- `bay invoice uncharge` takes a charge back off a bill as its own dated row with the
  reason kept, so the charge and the reversal both stay on the statement and the balance
  needs no special case. Taking back more than was charged is refused - that is a credit
  against the bill, which has its own command.

### Added

- `bay invoice statement --csv` and `bay statement --csv` write a statement's lines to a
  spreadsheet, which is how a statement gets sent to a customer who asks for it.

### Changed

- The invoice statement and the customer statement now share one set of row shapes, so the
  two pages cannot drift apart about what a statement line looks like.

## [0.36.0] - 2026-12-28

### Added

- `bay report promises` counts how each customer's promises went - kept, broken and still
  standing - with the money behind the broken ones, the customers who missed most first. A
  customer who promises often and misses often reads differently from one who promised once
  and paid, which is the point of counting rather than averaging.

### Added

- `bay partner import-limits`, `import-terms` and `import-policies` read the settings a
  business agrees away from the system from a CSV file, judge every line against the
  partner records first, and write only with `--record`. A blank limit or rate clears the
  setting instead of setting it to zero; an unknown code, an amount that is not money and a
  blank day count are reported with the line number in the file the person has open.

### Fixed

- The forecast table prints the columns it always printed again: the extra week-start
  column belongs to the CSV file only, and adding it to the table made the printed rows
  disagree with their header.

### Added

- `bay report revenue --csv` and `bay report balances --csv` write the billed months and the
  customer balances to a spreadsheet, which is the shape an accountant asks for.

### Added

- `bay report cash --csv`, `bay report dso --csv` and `bay report forecast --csv` write the
  months, the days to pay and the weeks ahead to a spreadsheet; the forecast file names the
  week it starts on as well as its label.

### Added

- `bay report aging --csv FILE` writes the aging bands, or with `--by-customer` one line
  per customer, to a spreadsheet; `bay report overdue --csv FILE` writes the late bills.

### Changed

- The money reports are split across modules: aging in `report_aging`, cash, dso and
  forecast in `report_cashflow`, overdue in `report_overdue`, and the ledger-wide revenue
  and balances reports stay in `report_finance`. The commands and their output are
  unchanged; the file that held all of them had grown past a page.

## [0.35.0] - 2026-12-28

### Added

- `bay report brief --csv FILE` writes the morning's figures to a spreadsheet: the open and
  late totals, the calls, the letters and the fees, one row each.

### Added

- `bay report brief` runs the collecting morning in one pass: the receivables page, the
  letters that would go out today, the late fees each customer's own policy earns, and the
  calls to make. It writes nothing without `--record`, and with it the reminders and the
  fees go in through the same store calls the individual commands use, so the brief can
  never do something an operator could not have done by hand.

### Changed

- The statement import reads its file through the shared CSV reader, so a header that is
  renamed or reordered upstream is refused by name instead of quietly moving a value into
  the wrong field, and blank lines are skipped the same way every other import skips them.

### Added

- `bay invoice fees --csv FILE` and `bay invoice promises --csv FILE` write the charges and
  the promises to a spreadsheet, so a customer's charges or promises can go to whoever asks
  for them without retyping a table.

### Added

- `bay report exposure --csv FILE` and `bay report collections --csv FILE` write their rows
  to a spreadsheet, with the same column names the table prints.

### Added

- `bay report calls --csv FILE` and `bay report disputes --csv FILE` write their rows to a
  spreadsheet, with `-` for stdout. An empty list still writes its header, so a file that
  is meant to hold the week's calls is a valid empty file rather than a missing one.

### Added

- `bay report ar --csv FILE` writes the receivables page to a spreadsheet, and with
  `--by-customer` writes the per-customer book instead; `--csv -` writes to stdout for a
  pipe. The header names match the columns the table prints, and the command reports how
  many rows it wrote so the file can be checked against the screen without opening it.

## [0.34.0] - 2026-12-28

### Added

- `bay report ar --by-customer` reads the same receivables page one customer at a time: the
  balance each one holds, how much of it is late, how much is promised and how much was
  promised and missed. A bill split into a plan counts once, not once per instalment.

### Added

- `bay report disputes` lists the bills customers are arguing about, how long each argument
  has run and what money it is holding, the longest first. Age is measured from the day the
  dispute was raised, and a disputed bill that has since been paid drops off the list
  because nothing is being held any more.

### Added

- `bay report calls` is the call list: the promises falling due inside a window, and the
  late bills with no promise standing on them, the latest first. A bill with a standing
  promise appears once, as a promise, so nobody is rung twice about the same money, and a
  broken promise comes back as a late call rather than disappearing.

## [0.33.0] - 2026-12-28

### Added

- `bay invoice promises` can be narrowed with `--customer` and `--broken`, so the promises
  one customer gave, or only the ones the money missed, are one command away.

### Added

- `bay report ar` is the receivables page: how much is open, how much is late, how much
  nobody has asked about, what is disputed, what customers promised, which promises broke
  and what was charged after issue, each figure taken from the store module that owns it
  so the page cannot disagree with the report it summarises. Promised money counts a bill
  once even when a plan split it into several instalments.

### Added

- `bay invoice plan` splits one balance into dated instalments that add up to it exactly -
  the odd cent goes on the first part rather than being lost - and with `--record` writes
  each instalment as a promise, so the promises report judges a plan the same way it judges
  a single date. One part, more than twelve, a plan starting before the period it bills
  for, a paid bill and a disputed one are each refused with the reason.

### Added

- Late-fee policies on the customer: `bay partner late-fee` records the rate and grace
  period one customer agreed, and `bay invoice late-fees --policy` charges every overdue
  bill at its own customer's rate instead of one rate for the whole run. A customer with
  no policy recorded is left alone rather than charged nothing by accident, and asking for
  a rate and the policies together is refused.

## [0.32.0] - 2026-12-28

### Fixed

- The invoice and customer statements now show charges added after issue, so the running
  balance on the page a customer reads ends at what the bill actually owes instead of
  stopping before the fee.

### Added

- `bay invoice import` reads a statement of receipts (CSV: `paid_on,amount,invoice,reference`),
  judges every line against the books, and writes the payments only with `--record`. A bad
  day, a bad amount, an unknown or void bill, a payment larger than the balance and a line
  already recorded are each reported with the line number in the file, and the clean lines
  still pay. Re-importing the same statement reports the rows as already recorded instead
  of paying twice.

### Added

- `bay invoice late-fees` quotes what every overdue bill has earned at a stated monthly
  rate - pro-rated by days past the due date, rounded half up, with a grace period and no
  fee on a bill the customer is disputing - and with `--record` writes those fees to the
  books through the same charge command as any other after-issue charge. Quoting and
  charging are separate so the numbers can be read before they land.

### Added

- Charges after issue: `bay invoice fee` adds a dated charge with its reason to a bill that
  was already sent - a late fee, a re-delivery - and `bay invoice fees` lists them. Fees add
  to what the bill owes through the one balance rule, so every report that reads the open
  balance counts them without a second sum. A fee of nothing, a fee without a reason, a
  fee on a void bill and a fee dated before the bill was issued are all refused.

## [0.31.0] - 2026-12-28

### Added

- Payment promises: `bay invoice promise` records the day a customer said a bill would be
  paid, and `bay invoice promises` judges each one against the payments - kept when the
  money was all in by that day, broken with its days late once the day has passed, pending
  before it. Whether a promise was kept is worked out when the report runs, not stored, so
  a late payment cannot leave a stale verdict behind.

### Added

- `bay invoice chase` drafts the letter for every bill that needs one today in a single
  pass, using the same rule as `bay report unchased`, and with `--record` logs a reminder
  against each bill it wrote for. A bill that settles while the batch runs is skipped
  instead of stopping the other letters.

## [0.30.0] - 2026-12-28

### Added

- Credit limits: `bay partner credit-limit` records how much one customer may owe at once,
  or clears the limit, and `bay report exposure` puts every customer's open money beside
  it, with the headroom left and the ones already past it first. A customer with no limit
  is reported as unlimited rather than at zero, and a disputed bill still holds exposure
  because the money is still owed while the argument runs.

### Added

- `bay report collections` measures the chase: of the bills paid in full, how many were
  reminded first, how many reminders each took, and how long the money took to arrive
  after the first one. Bills closed by a credit or a write-off are left out, because
  nothing arrived and there is no time to measure.

## [0.29.0] - 2026-12-28

### Added

- `bay invoice letter` drafts the reminder to send about a late bill: the open balance, the
  due date and the days past it come from the ledger, the tone is `friendly` or `firm`, and
  a second letter says it follows the first. A bill the customer is disputing, or one that
  owes nothing, is refused rather than chased.

## [0.28.0] - 2026-12-28

### Added

- `bay invoice settle --dry-run` shows how a transfer would be split across the open
  invoices without writing a row: the same walk over the same invoices in the same order,
  so a mistake costs a second look rather than a correction in the books.

- A settlement now skips disputed bills. The customer says the bill is wrong, so applying
  a transfer to it would settle an argument nobody has had yet; the money goes to the
  undisputed debt and the refusal to settle a customer whose only bill is disputed says
  they owe nothing to settle.

### Added

- `bay report forecast [--weeks 4]` says what is expected to arrive week by week, from the
  due date on every open bill, with everything already past its date collected into one
  row at the front. Treasury does not ask how much is owed, it asks what is due in the next
  few weeks, because that is the money that can be planned against. Disputed bills are left
  out and counted separately - a customer who says the bill is wrong is not going to pay it
  on the day it falls due - and so are bills with no due date, because nobody agreed one.

## [0.27.0] - 2026-12-28

### Added

- `bay partner terms CUS-1 --days 30` records how long a customer has to pay, and every
  bill issued to them afterwards carries the day it falls due (schema version 19, both
  columns nullable). Age is not lateness: a bill on thirty-day terms is a week old and not
  late at all, and a report that counts days since the issue date as delay sends reminders
  to customers who are inside their terms - rude, and a good way to lose the argument when
  the customer is right.

- `bay report overdue [--as-of YYYY-MM-DD]` lists the bills past the day they were due,
  how far past, what is still open and whether the customer is disputing it. A bill with
  no due date is not counted, because nobody agreed a date and inventing one here would
  invent the claim with it.

## [0.26.1] - 2026-12-28

### Changed

- `cli/commands/report_finance.py` reached 605 lines - past the 500 the repository refuses
  - and is now two: the money reports (384) and the reports about work (234). It is the
  split the stores already make, both files register on the same group so the help reads
  as one list, and nothing moved between layers.

## [0.26.0] - 2026-12-28

### Added

- `bay report unchased [--within-days 14]` names the open bills nobody has asked about
  inside the window, the ones with no reminder at all first. A reminder that was sent is
  a fact; the fact that matters on a Monday is the opposite one. Disputed invoices are
  left out - the customer is already on the phone, so a reminder is the wrong move and the
  report would be telling somebody to make it - and a reminder from a month ago counts as
  no reminder at all.

### Added

- `bay invoice remind INV-1 --note "letter sent"` records that a reminder went out, and
  `bay invoice reminders` lists them newest first (schema version 18, its own table).
  Chasing a debt is a series of small events, and a business that cannot say when it last
  asked for its money either asks too often or not at all; keeping them lets the next
  person see the whole chase. A reminder is refused on a bill that owes nothing or is
  void, because a row saying otherwise would make the chase look busier than it is.

### Added

- `bay report aging --by-customer` marks how much of each customer's debt is disputed, as
  a column and as `disputed` in the JSON. A dispute leaves the balance alone, so without
  this the report cannot tell a customer who is being chased from one who is on the phone:
  the money is in the total either way, and the difference is what somebody does next.

### Added

- `bay invoice dispute INV-1 --reason "rate is wrong"` and `bay invoice resolve INV-1`
  record that a customer is arguing about a bill (schema version 17, two nullable
  columns). A dispute is not a credit and not a write-off: nothing has been taken off and
  nothing given up on, so the balance stays exactly where it was - the money is still owed
  until somebody agrees otherwise - but the debt stops looking like a quiet one, and a
  report that cannot tell a disputed invoice from an unread one sends reminders to
  customers who are already on the phone. `invoice show` names the dispute and its reason,
  a void bill cannot be disputed, and resolving clears both columns while the audit row
  says who did it.

### Added

- `bay invoice settle --customer CUS-1 --amount 500.00 --reference BANK-9` applies one
  payment across a customer's open invoices, oldest first. A customer sends one transfer
  for three bills and the operator should not have to guess which ones it was for: the
  money goes to the oldest debt first, one payment row per invoice, so the statement and
  the ledger show what happened rather than a lump somebody has to explain later. More
  than the customer owes is refused before anything is written, with the open figure in
  the message, and `--paid-on` still dates the money to the day it arrived.

## [0.25.0] - 2026-12-28

### Added

- `bay report dso --customer CUS-1` measures how fast one customer pays. Whether a
  customer pays in a week or in a quarter is the fact that decides their terms, and it is
  invisible in an average over everybody; the average, the months and the count of bills
  closed by a credit or a write-off all narrow together.

### Added

- `bay report cash --by-customer` reads the same three tables as the monthly cash report
  but groups by the customer on the invoice instead of the month on the stamp: one
  answers "when did the money move" and the other "whose money was it", and neither is a
  different set of rows. The line says received, credited, written off and how many
  movements, the biggest receipt first.

### Changed

- `bay invoice list` now prints what is still open on each bill, as a column and as
  `open` in the JSON. A total without its balance is a number a person has to go and look
  up somewhere else, and the list is where they look. `--open` uses the same figure to
  decide what to show, so the column and the filter cannot disagree.

### Added

- `bay statement CUS-1 --from 2026-03-01 --to 2026-04-01` gives a customer's account for
  a window, with the balance brought forward. The window hides lines but never restarts
  the balance: every `balance_after` is still the real figure at that moment and
  `opening` is what was owed when the window started, so a statement cannot tell a
  customer they owe less than they do. A window that starts after the last movement still
  prints the carried-forward balance instead of "nothing on the account".

### Fixed

- Money could be dated before the invoice it belongs to existed, which put a payment
  ahead of the bill on the statement and made the running balance go negative before it
  went positive. A payment, credit note or write-off dated before the invoice's issue day
  is now refused, with the issue day in the refusal.

### Added

- `bay report aging --by-customer` prints the same aging report one customer at a time,
  the biggest debt first, with every band as a column. The totals answer "how much is
  late"; this answers "who is late", which is the question someone picks up the phone
  about. The bands, the balances and the customers come from the same place the whole
  report and the balances report use, so a customer's line here is the open figure the
  balances report prints for them - a test pins the two together.

## [0.24.0] - 2026-12-28

### Added

- `bay report cash --customer CUS-1` narrows the cash report to one partner's bills. A
  customer's cash is the same rows filtered by the invoice they belong to, so the
  customer's figures and the warehouse's are the same money added up differently; the
  filter rides on the union that already reads the three tables rather than a second pass
  over them.

## [0.23.0] - 2026-12-28

### Added

- `bay report dso` says how many days customers take to pay: for every invoice paid in
  full, the days between issue and the last payment, averaged overall and split by the
  month the bill went out, with the worst in each month. A balance says how much is owed
  and this says whether the customers are slow, which is the figure that changes how a
  business chases. Only closed invoices are measured - an open one has no answer yet, and
  counting it as paid today would flatter the number while counting it as overdue would
  invent one - and an invoice closed by a credit or a write-off is reported apart,
  because how a debt ended is not how long it took to pay.

### Added

- `bay report aging --buckets 15,30,60` sets the bands the report reads. Thirty-day
  bands are the default because they are what most businesses recognise, but a business
  on fifteen-day terms reads a different report, and the edges were the one part of it
  that was not an argument. The edges have to be positive and strictly rising: a band
  that ends before it starts would swallow invoices, and the report would be wrong in a
  way its own numbers could not show.

### Added

- `bay report cash [--since YYYY-MM]` says how much money moved in each month, dated by
  the day it moved: received, credited, written off and how many movements. The revenue
  report groups by the month of the invoice, which answers "of what we billed in March,
  how much has come in"; this answers "how much arrived in March". A March bill paid in
  June is March revenue and June cash, and a business reading only one of them is either
  planning against money it does not have or worrying about a month already paid. Every
  row is dated by the column that records when it happened, never by the day it was
  typed.

## [0.22.0] - 2026-12-28

### Added

- `bay receipt cancel DN-1` closes a draft delivery that will never be posted - opened
  by mistake, or for a delivery that never came. Leaving it as a draft makes the list of
  work a lie, and deleting it would free the number for a different delivery, which is
  the one thing a receipt number must never mean. A posted receipt is refused: its stock
  is already in the ledger, and that is corrected by a count or a transfer rather than by
  pretending the delivery never happened.

## [0.21.0] - 2026-12-28

### Added

- `bay partner show CUS-1` now prints the customer's account with the partner: invoices,
  invoiced and open, in text and under `account` in the JSON. Looking a partner up is
  usually a money question, and the answer belongs on the page rather than in a second
  command; the figures come from the same `store/balances.py` the balances report reads,
  so the two can never disagree.

## [0.20.0] - 2026-12-28

### Added

- `bay report shortages` names the open orders that cannot be filled and by how much,
  the shortest first. An allocation plan answers one order at a time; the question a
  buyer asks on Monday is which orders together come up short, so this runs the same
  plan over every open order in the order they were promised, and each order's shortage
  is what the orders before it left on the shelf. The plans are computed and never
  stored: allocation proposes and picking records, so a report that read a stored figure
  would be reading something nobody wrote.

## [0.19.0] - 2026-12-28

### Added

- `bay invoice list --open --customer CUS-1` narrows the list to the bills that still
  owe money, and to one customer. The list a person works from is the one that needs
  chasing: a bill paid in full and a bill issued in error are both noise on it, and the
  open figure is the same balance the aging and revenue reports use.

### Added

- `bay invoice pay --paid-on 2026-03-06`, and the same `--credited-on` and
  `--written-off-on` for the other two ways a balance moves. Money arrives when the bank
  moved it, not when someone typed it in, and a payment dated to the day it landed is
  what makes a statement match a bank statement. A day in the future is refused: it
  would put a figure in a report nobody can act on yet, and the time of day is taken
  from the clock so the row still orders against the others.

### Added

- `bay stock ledger --item MILK-1` shows one item's whole history in order, with the
  stock after every move, and `--from`/`--to` to narrow it. "Where did these three units
  go" is answered by the ledger and by nothing else: a stock level is a number with no
  story, and an auditor asking why the count is what it is needs the moves. The running
  balance is the sum of every move for the item, the same sum the on-hand report makes,
  so the last line is the figure a count would find - and a window hides lines without
  restarting the balance from zero.

### Added

- `bay report balances` says what each customer owes, one line per customer, the ones
  who owe the most first: invoices, invoiced, paid, credited, written off and open. The
  aging report says how late the money is; this says who has it. A customer who has paid
  in full is still listed, because "paid" and "never billed" are different facts and a
  list of debtors alone cannot tell them apart, and a void invoice is left out because
  it was never owed.

### Changed

- `cli/commands/report.py` was 333 lines and is now two: the warehouse reports (fill
  rate, occupancy) and the ones that read money and time (aging, revenue, throughput,
  late orders). The split is the one the store already makes - what the building did
  against what the books say - and both files register on the same group, so the help
  still reads as one list.

### Changed

- `store/invoicing.py` was 408 lines and is now two: reading a bill (220) and issuing
  one (212). Issuing is the one moment a bill is written, with its own refusals and its
  own arithmetic, and it now sits in a file where that is the whole subject.

### Changed

- Two more modules were over the 250-line rule and are now split: `store/invoicing.py`
  into reading a bill (220) and issuing one (212), and `cli/commands/report.py` into the
  warehouse reports (125) and the ones that read money and time (230). Nothing moved
  between layers and no behaviour changed - the same functions, in files small enough to
  read in one sitting - and each new module says in its docstring what the other half
  owns and why the line is where it is.

## [0.18.0] - 2026-12-28

### Changed

- `cli/commands/invoice.py` reached 499 lines and is now two modules: the bill itself
  (issue, show, list) and the commands that move money (pay, credit, write-off, void,
  statement). The rule is that a module over 250 lines splits in its own release, and
  the invoice commands had grown past it by collecting every way a balance changes in
  one file. Both files register their commands on the same group, so the help still
  reads as one list under the invoice group.

## [0.17.0] - 2026-12-28

### Changed

- Every dependency range now has a ceiling (`click>=8.1,<9`, `pydantic>=2.7,<3`, ...).
  A range with no upper bound is a decision to take whatever is published next, and a
  major version can remove the function this code calls: the build would break on a day
  nobody changed anything here. Moving a ceiling is now a deliberate commit that runs
  the suite against the new major, and `uv.lock` is regenerated with it.

- CI gains a `fresh-install` job: a new venv, `pip`, the project with every extra
  (`.[dev,telemetry]`), then the whole suite. A suite that passes only where the old
  environment already had the versions has not been run where a user runs it. It is
  recorded as CI-only in the gate registry - it needs the network to install - and it
  runs on every push and pull request, so nothing is tagged before it has passed. Run
  by hand before this release: a clone of the tree, a new venv, `pip install -e
  ".[dev,telemetry]"`, then the suite, which passed on the newest versions in every
  range (structlog 26.1, sentry-sdk 3.1) as well as on the locked ones (25.5, 2.78):
  the two ends of each range are both green, so a version difference inside a range is
  not a guess.

### Added

- `bay report late-orders [--as-of YYYY-MM-DD]` names the open orders whose requested
  day has passed: the order, the customer, the day it was wanted, how many days late it
  is, and how much of it is still inside the building. A warehouse is judged on the
  promise it made, and the promise is the day the customer asked for; the short
  quantity is read from the move ledger, so a part-shipped order shows what is left
  rather than the whole order again. A draft order counts as late - the day was asked
  for before the lines were finished - while a picked, shipped or cancelled order does
  not.

### Added

- `bay report throughput --from 2026-03-01 --to 2026-03-08` says what the warehouse did
  each day: how many moves were posted, how much stock came in, went out and was
  corrected, read straight from the move ledger rather than from a stock level. A level
  is a photograph and says nothing about the work; this is the work. Days with no moves
  are absent rather than zero, and the window is half-open at the end, so two reports
  for consecutive periods neither double-count a move nor lose a day between them.

### Added

- `bay statement CUS-1` shows one customer's whole account: every bill, then every
  payment, credit and write-off, in the order they happened, with one running balance
  that belongs to the customer rather than to any single invoice. The per-invoice
  ledger answers "why did this bill change"; this answers "what does this customer owe
  and how did it get there", which is the page an operator answers the phone with.
  A void invoice is left out because it was never owed, the totals are invoiced and
  still open, and every figure comes from the tables the balance is computed from.

## [0.16.0] - 2026-12-28

### Added

- `bay invoice statement INV-1` shows one bill as a ledger: the invoice, then every
  payment, credit note and write-off against it in the order they happened, each with
  the balance after it. A customer's question is never "what is the total", it is "why
  did this change", and the answer is a line rather than an explanation. The last
  balance on the statement is the balance a payment is refused against - both read the
  same tables - so the statement cannot be a second opinion about the same money. A
  void bill's statement is the void and nothing else, because nothing on it is owed.

## [0.15.0] - 2026-12-28

### Added

- An invoice now names the customer it is addressed to: `bay invoice issue` takes
  `--customer CUS-1`, refuses a partner code that does not exist and refuses a partner
  who is not a customer, and `bay invoice list` and `invoice show` name it back
  (schema version 16). Without a customer a bill is a number with a total: it cannot
  be sent, and the questions worth asking - what does this customer owe, what did they
  pay, what is late - cannot be answered. The column is nullable because the invoices
  already issued have no customer recorded and inventing one would be a lie in the
  ledger; new bills require it.

- `bay report aging --customer CUS-1` and `bay report revenue --customer CUS-1` narrow
  both reports to one customer, on the same balance and the same rows as the whole
  warehouse.

## [0.14.0] - 2026-12-28

### Added

- `bay invoice void INV-1 --reason "billed twice"` marks a bill issued in error. The
  invoice is never edited, because the customer may already hold a copy and the number
  has to keep meaning the same bill; it is marked with the day and the reason, stays
  readable through `invoice show`, and stops counting in the aging and revenue reports
  (schema version 15, two nullable columns, so no backfill). An invoice with money
  against it is refused - voiding it would hide a payment or a loss - and the refusal
  names the credit note and the write-off instead. A void invoice owes nothing, so a
  payment against it is refused like any other payment over the balance.

### Added

- `bay report revenue` says what was billed in each month and how much of it has come
  in since: invoices, invoiced, paid, credited, written off and open, one row per
  month of the invoice, with `--since YYYY-MM` to start from a month. A total says what
  is owed; this says whether the money arrived against the bills that asked for it, and
  a written-off month shows the loss as a loss instead of an invoice that never closes.
  Every figure is asked of `store/balance.py`, so the columns of a row add up to the
  invoice the row describes.

### Added

- `bay invoice write-off INV-1 --reason "customer insolvent"` gives up on what an
  invoice still owes, and `bay invoice write-offs` lists them. A credit is a charge
  that was wrong; a write-off is a charge that was right and will not be collected,
  and a business reading its own numbers needs the difference, so it is its own row
  with its own reason (schema version 14) rather than a credit with a special note.
  What is written off is the whole open balance, never part of it: a partial
  write-off is a credit by another name, and an invoice that owes nothing is refused
  rather than stored as a zero row. `invoice show` now names all four ways the total
  moves: paid, credited, written off, open.

### Fixed

- The aging report counted an invoice that had been written off. Its SQL computed the
  open balance a second time and knew about payments and credits but not write-offs,
  which is the failure the "one rule in one place" guard exists to prevent. The report
  now asks `store/balance.py` for each balance and the duplicate formula is gone, so a
  way of reducing a balance cannot be forgotten by a report again.

## [0.13.0] - 2026-12-28

### Added

- `bay report aging` says what is still owed and how long it has been owed: every
  open invoice placed in the 0-30, 31-60, 61-90 or 90+ band by days since it was
  issued, with the count and the money in each. A total says how much is owed but not
  whether it is late, and an invoice a week old means something different from one a
  hundred days old with the same figure on it. Only what is still open is aged - a
  paid or fully credited invoice is closed and has no age - and the open figure is the
  same balance a payment is refused against, so the two cannot disagree. `--as-of`
  ages the report to a chosen day instead of today.

## [0.12.0] - 2026-12-28

### Added

- `bay invoice credit INV-1 --amount 10.00 --reason "rate corrected"` takes an amount
  off an invoice, and `bay invoice credits` lists them. A credit is the other way a
  balance moves: a payment is money arriving, a credit is a charge taken back, and a
  customer asking "what did I pay" and "what did you take off" is asking two
  questions. So a credit is its own dated row with its reason, the invoice is still
  issued once and never edited, and the open balance is the total less payments less
  credits, computed in one place (`store/balance.py`) so the payment refusal and the
  printed balance cannot disagree. A credit of nothing, a credit without a reason and
  a credit larger than the open balance are all refused (schema version 13).

### Changed

- The release gates are split into three test shards with a coverage report after
  them, because the whole suite plus five other gates does not fit in one call.
  The shards write into one coverage file (`--cov-append`) and the floor is checked
  once at the end, so the number is the number a single run gives: the same tests,
  the same files, the same floor. Splitting a gate is not relaxing it.

- The release is now two steps, because the gates outlast a single call. `--check`
  runs every gate and writes a log in `.git` naming the commit it was written for,
  the gate list it ran, and a hash over both. `--tag` reads that log and refuses a
  log for another commit, a log older than thirty minutes, a gate list that has
  changed since, a hash that does not match, and any gate that failed. `--all`
  does both in one process for a tree fast enough to check twice, and `--dry-run`
  writes no log: a log is what a tag trusts, so a rehearsal must not leave one
  behind. `--reuse-gates` skips the gates only when the log still speaks for this
  commit.

## [0.11.0] - 2026-12-28

### Added

- A release now writes the whole history beside the tag:
  `git bundle create /tmp/<repo>.bundle --all`. A working tree is one version of
  every file; the history behind it is every earlier version, which is what a
  reader measuring a repository is looking at, and a bundle is the only way to
  hand that over without a clone. `--dry-run` still writes nothing.

### Added

- `bay invoice pay INV-1 --amount 120.50 --reference BANK-1` records money received
  against an invoice and reports what is still open. An invoice is issued once and
  never edited, so a payment is its own dated row beside it (schema version 12) and
  the balance is computed from the two; a payment of nothing, a payment of more
  than the open balance, and a payment against an invoice that does not exist are
  all refused, and the refusal names the amount that is open.

- Tests for the error branches that had none: an import row whose number, flag or
  role is not what the column means, a code that appears twice in one file, a
  record the warehouse already holds, a backup whose manifest is missing,
  unreadable or incomplete, a table whose row count no longer matches its
  manifest, and an unknown export or import kind. Coverage moved from 94.48% to
  94.96% and the test count from 622 to 636.

- `scripts/check_commits.py` checks that every commit in the range being released
  begins with a known prefix (`feat:`, `fix(cli):`, `docs:`, ...), and it is a
  release gate: a release refuses if any commit it would name is written another
  way. The quality measurement counts commits by prefix, so an "Add the tax
  column" costs the same as no message at all, and a release is the last moment
  that can be fixed without rewriting history.

- `bay invoice issue --tax-percent 7.25` charges tax on the sum of the charges and
  keeps the subtotal, the rate in basis points and the tax on the invoice itself,
  so the total can be recomputed from what the bill shows years later. The rate is
  read as a decimal and stored exactly (7.25% is 725 basis points, never a float),
  and anything outside 0..100 is refused before the invoice exists. Schema version
  11 adds the three columns and fills the subtotal of every invoice already issued
  from its total.

- `tests/test_every_command_smoke.py` reads the parser, builds the smallest legal
  argument list for every command from the parameters themselves, and runs all 61
  of them once against one seeded warehouse. A command must answer - an exit
  status and a message - and must not raise: an unexpected exception prints
  `error [internal]`, which fails the test, and a usage error fails it too because
  it means the generated list was not legal after all. The values are well formed
  on purpose (a real date, a real rate, an existing path), so each command reaches
  the work behind its parser, which is where a defect would be hiding. A command
  added tomorrow is covered the moment it is registered, and the walk is checked
  against `docs/commands.md` so it cannot quietly stop seeing half the surface.

- `tests/test_release.py` proves the clean-tree guard on a real repository: a
  tracked file is edited to the same length and its timestamp restored to the
  nanosecond, so the stat cache has nothing to notice, and the release still
  refuses. Two more tests pin the mechanism - the index is refreshed before the
  diffs are asked, `git status` is never parsed, and a staged change refuses the
  release as well as an unstaged one.

- `tests/test_entry_point.py` runs every main path through the real entry point
  (`python -m baywright` in a subprocess) instead of calling `run` with an
  argument list, and compares the module and the installed script against the
  in-process call on the cases whose output is comparable. Calling `run` directly
  cannot see a defect in the entry point itself: a wrong program name, a status
  that never leaves the process, or a command that is only registered in one of
  the two ways in.

- `bay billing rate tier --kind K --from D [--up-to N] --rate R` prices one
  block of a storage tariff, and the block without `--up-to` prices everything
  above the earlier ones. A block needs the dated tariff it belongs to, and the
  same block twice is refused, because two blocks ending at the same point would
  make the price ambiguous.
- Tiered storage tariffs and schema version 10: `storage_rate_tier` prices the
  first block of usage differently from the rest, so a contract can say "the
  first hundred unit-days cost five cents and the rest ten". `billing.price_of`
  walks the blocks in order and the last block takes whatever is left; a tariff
  with no tiers prices everything at its flat rate, which is the same arithmetic
  with one block.
- `bay report occupancy`: how full every location is, fullest first, with the
  capacity, what is used, what is free and the fill percentage. The used quantity
  is a sum over the ledger, so the report cannot disagree with the on-hand
  figures, and a location holding more than its capacity reports its real fill
  rather than a negative free figure.
- Invoices and schema version 9: `bay invoice issue|show|list`. An invoice is one
  numbered document for a period that has already been priced: it collects the
  storage and handling charges stored for that period, keeps one line per charge
  so every figure on the bill is traceable, and refuses a period that has nothing
  behind it or has already been invoiced. An invoice is issued, never edited.
- Handling charges and schema version 8: `bay handling rate set|list`, `bay
  handling run --from --to` and `bay handling show`. Storage is billed for time
  and handling for work, so a posted receipt and a shipment each carry a charge at
  a dated per-unit tariff. A document is billed once, a period that overlaps one
  already billed is refused, and the rate that prices a period is the one in force
  on its first day, exactly like storage.
- `bay report fill-rate --from --to`: of everything customers asked for in a
  window, how much actually left the building. The figures come from the shipment
  moves in the ledger and the order lines, so a part-shipped order shows up as
  short instead of disappearing, and the report stores nothing of its own. A
  shipment belongs to the day it happened: the window is the move's own
  timestamp, so editing an order later cannot move an old shipment into a new
  period.
- `bay pack NUMBER` and schema version 7: a pack confirmation between picking and
  shipping. The command records the quantity actually in staging against the
  order, once; `bay ship` now refuses an order nobody packed, so goods cannot
  leave the building without somebody having confirmed what is in the tote. The
  refusal names the missing step and the command that performs it.
- `bay wave plan --order SO-1 --order SO-2`: one walk over several open orders.
  The stops are merged by place - the same location, item and lot collected into
  one stop naming every order it serves - and ordered by coordinate, so a picker
  walks the aisle once instead of once per order. The plan writes nothing, like an
  allocation, and it reports the total shortage the walk cannot cover.
- `bay pick --short` and `bay ship --short`: the operator can accept a partial
  pick and a partial shipment. `pick --short` moves what the shelf can cover into
  staging and reports the shortfall instead of refusing; `ship --short` ships the
  staged quantity and reports the gap. The ledger, the order status and the
  printed number then agree on what actually moved. Refusing remains the default
  for both commands, and both report the shortfall in `--json` too.
- Guard files: `docs/guards.md` names every document that keeps an operator
  honest (quick start, runbook, architecture page, contributing, security,
  changelog, command reference, Makefile) together with the sections that must
  stay and the test that watches each one. `docs/test-count.txt` records a floor
  for the number of collected tests, and `tests/test_guards.py` fails when the
  suite collects fewer, so a test file cannot be emptied without the build
  noticing. No test file was deleted or replaced to make room for any of this:
  every collected test is either an older test or a new one added inside an
  existing file.
- `docs/commands.md`: the command reference, one line per command. Three tests
  keep it honest: every command the parser has must be listed, every line listed
  must be a command the parser has, and every command is run through the real
  parser with `--help` so a command wired to nothing cannot pass on its docstring.
  A fourth test checks that every `bay ...` the changelog names is a command the
  parser knows.
- `scripts/release.py`, run as `make release VERSION=x.y.z`, is now the only way a
  tag is made. It refuses a dirty tree, a version that disagrees across
  `version.py`, `pyproject.toml` and the changelog, a tag that already exists, and
  any red gate (full test suite, lint, format, strict types, the security rules).
  `--dry-run` runs every check and tags nothing. Sixteen tests cover the refusals.

### Notes

- The dependency audit stayed named: the CI step is called "pip-audit over the
  runtime dependencies", `SECURITY.md` names `pip-audit` and the advisory it
  records, and `CONTRIBUTING.md` carries the update procedure. Moving the work
  into `scripts/audit_runtime.py` is the correct shape, but a tool the repository
  really uses should still be visible by name - a reader looking for "how are
  dependencies checked" should find the tool, not a script that hides it.

- Coverage is 96.00% against a floor of 96, so the gate is green in both places
  again. It had drifted to 94.48% while the build was red and a release was tagged
  anyway; the fix was tests for the error branches that had none, not a lower
  floor: the import refusals, the restore checks, the transaction boundary, the
  allowlist refusals in the generic store, the decimal parser and the wave's
  shortfall. The floor itself never moved.

- The block pricing moved out of `store/billing.py` into `store/tiers.py`: the
  blocks are a shape a dated tariff has, not the tariff itself, and `price_of` now
  takes the price of a unit rather than a whole rate so it depends on nothing in
  the billing module. No behaviour changed; the tariff, the charge and the run
  stay where they were. Measured on the same tree: p90 of file sizes in `src` is
  242 lines, the maximum went from 436 to 402, and `store/billing.py` from 436 to
  375.

- Two commits in this repository are named `release: 0.10.0 ...` and
  `release: 0.9.0 ...`, which the convention above does not accept; the prefix for
  that work is `chore(release):`. They are before the current tag, so they are
  outside every range the new gate checks. History is not rewritten for a number:
  the ratio is 118 of 120 commits, and the two outliers stay where they are.

- The column allowlists moved out of `store/support.py` into `store/columns.py`:
  they are the longest part of that module, they change whenever the schema does,
  and a reader asking whether a column may be written should not have to scroll
  past the row helpers. No behaviour changed. Measured on the same tree: p90 of
  file sizes in `src` went from 245 to 242 lines, the maximum from 469 to 436.

- `cli/render/records.py` was 498 lines and held the mapping and the table row of
  every record in the program. It is now five modules by domain - master data,
  inbound, outbound, billing, counts - the largest 171 lines, with no re-export
  shim: every importer names the module it actually wants. Measured on the same
  tree: p90 of file sizes in `src` went from 249 to 245 lines, the maximum from
  498 to 469, and the number of files above 250 from 9 to 8.

- The "it failed before the fix" proofs for the fixes in this release were re-run
  the hard way, because the package is installed into the virtualenv in editable
  mode: running pytest inside an old worktree imports `src/` from the working
  tree, so the proof comes back green and empty. Each fix was re-checked with the
  old source on the path (`PYTHONPATH=<worktree>/src`) and the imported module
  confirmed to be the worktree's. 13 of the 15 tests added by those fixes fail
  against the code before them; the two that pass are coverage of the corrected
  behaviour, not proofs of the defect. `CONTRIBUTING.md` now states the
  procedure and a guard test keeps it there.

- Duplication is 3.13% of shipped code (310 of 9,900 lines), above the 2.00%
  ceiling. Removing the two identical period runners in the CLI and routing both
  stores through one `tariff.amount` rounding helper took repeated blocks from 17
  to 16 and near-duplicate pairs from 37 to 36 without moving the percentage: the
  remainder is structural (billing and handling are two tariffs of the same shape,
  and their command modules mirror each other), which the next pass addresses by
  pointing the handling commands at the same emit helpers the billing commands use.

- `tests/test_flows.py` compared a billed amount against Python's `round()`, which
  is half-to-even, while money in this codebase rounds half up. The two disagree
  on an exact half cent, so the assertion passed or failed depending on the
  minute of the day the test ran. It now computes the expected figure with the
  same half-up rule the ledger uses.

- A test that pinned the wrong behaviour was found and corrected while closing
  the milestone-review defects.
  `tests/test_store_putaway.py::test_a_location_that_forbids_mixing_takes_one_item_only`
  asserted that the second item lands in the mixed location and that the
  single-item location stays empty. It passed before the fix for the wrong
  reason: the mixing check could not see the other items, so both items went to
  the mixed location and the single-item location was never really consulted.
  After the fix the same assertions hold, now because the mixed location is the
  only place that may take the second item. No number changed; the reason did,
  which is exactly the kind of test that would have hidden the defect.
- `tests/test_store_billing.py` and `tests/test_flows.py` used to bill a period
  while their clock stood inside it. With the new rule that a period may only be
  billed once it has ended, both stand their clock on the period's last day. The
  assertions and the amounts are unchanged.

- v0.10.0 was tagged while `ruff format --check` was red on 15 files. The tag is
  not moved: the tree was formatted in the commits after it, and the release
  script above exists so the next tag cannot repeat it. Recorded here as the
  incident it was.

- Shipped-code duplication is 2.66% against a 2.00% gate: 218 of 8,201 lines,
  10 repeated six-line blocks and 34 near-duplicate pairs. The gate is red and
  the report is informational in CI, as agreed; the number is printed in every
  round's report and is not waived.

### Changed

- `store/putaway.place` was 83 lines of checks, a choice and two ledger moves. It
  is now `_check_it_can_be_placed`, `_target_for`, `_move` and a 46-line `place`
  that reads as the order the work happens in: refuse what cannot be placed, choose
  the place, move the stock off the dock, move it onto the shelf. The named-place
  rules are unchanged, including the refusal that stops a full location being
  accepted because the operator named it.

- `store/invoicing.issue` was one 107-line function doing four things: refusing an
  impossible issue, collecting the charges, pricing them, and writing the header
  and the lines. It is now four functions with those names, and `issue` is 67 lines
  of the order the work happens in. Behaviour is unchanged and the invoice tests
  are the same ones.

### Fixed

- The database file's mode is tested. `open_connection` sets `0o600` on a file it
  creates, and nothing checked it, so a regression that left a warehouse readable
  by every account on the machine would have passed the build. One test asserts the
  mode on a fresh path, and a second asserts that reopening an existing file leaves
  the mode its owner gave it alone - tightening it would be a surprise, and the
  program has no business deciding that for a file it did not create.

- `docs/architecture.md` described a `domain/` layer that does not exist, and said
  a rule never contains SQL while the allocation rule and its query sit together in
  `store/allocation.py`. A reader who believed the page would have put new logic in
  a directory nobody wrote. The page now names the real tree - `cli/commands`,
  `cli/render`, `store`, `spec`, `db` - says why the rule and its query live in one
  module, and states the dependency direction that is actually enforced. A guard
  test reads the tree out of the page and fails on a package that is not there.

- No test skips any more. Two did: one when the installed `bay` script was missing
  beside the interpreter (it now calls the same entry point directly instead), and
  one inside a property test when the generated weights summed to zero (the
  strategy now always generates at least one positive weight, rather than
  discarding the case at run time). A skip is a test that did not run, and a
  reader cannot tell it from a test that passed.

- Three steps could turn the build red while a release was still tagged. The
  dependency audit and the coverage floor were CI-only in practice - neither was
  in `scripts/release.py` - and the release workflow itself asked for coverage 80
  while the build asked for 96. Gates are now declared by kind: local gates (tests
  with the coverage floor, lint, format, types, security, commit names) block both
  the tag and the build with the same numbers, and CI-only gates (the dependency
  audit, the container build) block the build and are never `continue-on-error`.
  `tests/test_gates.py` compares the two lists, and `CONTRIBUTING.md` states the
  rule.
- The dependency audit now asks about the dependencies a user installs rather than
  the whole development environment. Auditing everything reports a vulnerability in
  `filelock`, which arrives through `pip-audit`'s own cache plugin and has no fixed
  release that supports Python 3.10 - a finding no user can install and no version
  can fix. The exported runtime set audits clean. This is a CI-only gate.

- `bay invoice list` counted zero lines for every invoice. The list never loaded
  the lines, so the column reported `len(lines)` on an empty tuple while `bay
  invoice show` printed the real charges - two views of one bill disagreeing. The
  list now counts the lines in the query, and a test compares the two views.

- The release script decides a tree is clean from the diffs, not from
  `git status`. `git status` answers out of the per-file stat cache, and that
  cache can call a tree clean when a file has changed: an edit that keeps the size
  and the timestamp, or a cache written before the edit, is reported unchanged
  without the content being read, which is how a tag can be cut on a tree holding
  work that was never committed. `dirty_paths` now refreshes the index
  (`git update-index --refresh`) and then asks `git diff --quiet` and
  `git diff --cached --quiet`, whose exit status is the answer; untracked files
  still come from `git ls-files --others --exclude-standard`. The refusal text
  names the paths, as before: the old assertion looked for the `git status`
  porcelain line (` M path`) and now looks for the path, because the porcelain
  line is no longer what the guard reads.

- `python -m baywright` raises the command's status itself instead of leaving it
  to `main` to raise from inside. The old shape worked, but only because `main`
  happens to call `sys.exit`: any refactor of `main` would have turned a failed
  command into exit 0 for every script and container that runs the module. Audited
  end to end: `python -m baywright`, the installed `bay` script on `PATH`, and the
  Dockerfile's `HEALTHCHECK` command all report 2 for a failed command and 0 for a
  good one, and `tests/test_entry_point.py` pins it.

- The README quick start runs as written: the commands it showed had the wrong
  flags (`receipt create --partner`, `add-line --receipt`, `putaway suggest
  --receipt`, `inventory balance`, `init --data-dir`), and the architecture
  section named `domain/` and `io/` packages and an `inventory_moves` table that
  do not exist. `tests/test_readme.py` now executes the block and checks the
  package names, so neither can drift again (milestone review, defect 5).
- `docs/operations.md` said `bay backup` had not shipped. It ships, with
  `backup-verify` and `restore`, and the page now documents those instead of a
  raw `sqlite3 .backup` recipe (defect 5).
- Putaway now applies a location's mixing rules to everything already in it, not
  just to the item being placed. A location that forbids mixing items used to
  accept a second item because the other items were invisible to the check
  (milestone review, defect 1).
- Allocation plans an order as a whole: each line claims the stock it takes, so a
  second line for the same item can no longer promise the same cartons, report
  the order as covered, and let the pick drive the shelf negative (defect 2).
- Allocation no longer offers stock a picker cannot reach: staging and receiving
  stock picked for another order, quarantine stock, and lots past their expiry
  date are excluded. FEFO used to take an expired lot first (defect 3).
- A posted count corrects against what the ledger holds when it posts, not
  against the snapshot taken when it opened, so a movement during the walk is not
  counted twice. `bay count post` now reports the corrections and variance it
  actually wrote.
- Storage billing refuses a period that overlaps one already billed, instead of
  only refusing an identical one, so two runs can no longer bill the same days
  twice. A period that has not ended yet is refused too (milestone review,
  defect 4).
- Storage billing now uses the warehouse's own timezone offset for day
  boundaries. The offset was stored and documented as the billing day and was
  ignored, so a facility east of UTC billed on UTC midnight (defect 4).

## [0.10.0] - 2026-12-27

### Added

- `bay expiry report` lists the stock whose lot expires inside a window, soonest
  first, with the days left and a total; lots already past their date are
  reported with a negative day count rather than dropped. It reads the ledger,
  so it agrees with `bay stock on-hand` by construction.
- An unexpected failure is now recorded instead of ending in a raw traceback:
  one JSON line per failure in `errors.log` in the data directory (time, version,
  command, exception, traceback), with the path printed when it happens. When
  `BAY_SENTRY_DSN` is set and the telemetry extra is installed the same failure
  is also sent to that endpoint and its event identifier is kept in the line.
- `bay health` reports how many failures the installation has recorded.
- A `docker-compose.yml` for a trial run without installing Python, with the
  README saying when to use it and when not to.

### Notes

- Shipped-code duplication is 2.60% against a 2.00% gate, so the gate is red for
  this release as it was for 0.9.0. Every new record type adds the same shape
  (a row mapper, a dict, a table row), and those lines are counted as duplicates
  even though the records they build are different. The number is printed in
  every round's report and is not waived.

## [0.9.0] - 2026-12-27

### Added

- Cycle counts: schema version 6 adds `cycle_count` and `cycle_count_line`.
  Opening a count snapshots what the ledger says is in one location, `record`
  takes the quantity the counter found, and `post` refuses while any line is
  uncounted - a forgotten line is not a line that matched - then writes one
  `count_correction` move per difference into the same ledger every other
  movement uses.
- `bay count open`, `record`, `post`, `show`, `list` and `cancel`.

### Changed

- A backup counts every table it ships, including the count tables.

### Notes

- Shipped-code duplication is 2.48% against a 2.00% gate, so the gate is red for
  this release. The remaining repeated lines are dataclass field declarations,
  CLI helper signatures and loop headers: the record types are distinct but
  structurally alike, and the only way to remove those lines is to merge
  distinct records or introduce a generic record layer. The number is printed in
  every round's report and is not waived.

## [0.8.0] - 2026-12-27

### Added

- Backup, verify and restore. A backup is a `VACUUM INTO` snapshot plus a
  manifest beside it: the file's SHA-256, its size, the schema version and the
  row count of every table. `bay restore` re-checks all four before replacing
  anything, keeps the database it replaced, and refuses without `--yes`.
- A read-only database opener, because the normal opener sets the journal mode
  and that rewrites the file header - which would change the hash a copy is
  being checked against.

## [0.7.0] - 2026-12-27

### Added

- CSV export and import. `bay export items|locations|partners|lots|stock`
  writes a fixed column set; `bay import items|locations|partners` validates the
  whole file first and writes nothing if any row fails, reporting the line, the
  field and the problem for every bad row. A code already in the warehouse and a
  code repeated inside the file are reported per line rather than aborting.

## [0.6.0] - 2026-12-27

### Added

- Storage billing: schema version 5 adds `storage_rate` and `storage_charge`.
  A rate is dated and priced per location kind in cents per unit per day; a run
  prices one period from the ledger in quantity-days, so stock that arrives
  mid-period counts from its arrival, and the rate in force on the first day is
  copied onto the charge so a later price change cannot rewrite an issued bill.
- `bay billing rate set`, `bay billing rate list`, `bay billing run`,
  `bay billing show`. The same period cannot be billed twice.

## [0.5.0] - 2026-12-27

### Added

- `bay allocate` prints the picks an order would take under FEFO or FIFO and the
  shortage it cannot cover, changing nothing.
- `bay pick` turns that proposal into stock in a staging location, and `bay ship`
  takes it out of the building; both refuse an order in the wrong state and both
  write their moves under the order's own reference.

### Fixed

- Putaway without `--lot` counted the unplaced stock of every lot of the item and
  wrote a lotless move. It now counts only stock of the named lot, or of no lot,
  and says which lot to name when the item has several.
- `bay --version` and `bay health` reported a version that no tag ever carried;
  the package version, `pyproject.toml` and the newest changelog release are now
  kept in step by a test.

## [0.4.0] - 2026-12-27

### Added

- Putaway: `store/putaway.py` ranks the locations that can take a quantity by
  storage environment, remaining capacity read from the ledger, and the mixing
  rules (mixed items, lot limit, mixed lots). The same item and lot comes first,
  then the same item, then an empty location, then the coordinate.
- `bay stock on-hand` with `--item`, `--location` and `--unplaced`, and
  `bay putaway suggest` / `bay putaway place`.
- Stock that has been posted but not placed yet is reported as `not placed`,
  because it is stock an operator can still find and must still place.

### Changed

- A putaway is recorded as a transfer - one move off the dock and one into the
  location under the same reference - so a move never doubles the total.
- A location that declares no storage environment is an ambient one rather than
  a location that accepts anything, so a frozen item cannot be stored on an
  ordinary shelf.
- A stock move travels as one `MoveRequest` record instead of nine keyword
  arguments, so a caller cannot forget the reference that explains it.
- Putaway reads the placed stock once and ranks against that, instead of two
  queries per location.

## [0.3.0] - 2026-12-27

### Added

- Receiving: schema version 3 adds `receipt`, `receipt_line` and the `stock_move`
  ledger, with a `stock_on_hand` view that sums the ledger by item, lot and
  location. Posted stock that has not been put away yet is stock with no
  location, and it is counted like any other.
- `bay receipt add`, `add-line`, `post`, `show` and `list`. Posting creates or
  joins the lot each line names and writes one receipt move per line; a receipt
  with a shelf-life item and no expiry on the line is refused, and a lot on hold
  cannot receive stock.
- `bay partner add`, `list` and `show`, and `bay lot add`, `list` and
  `set-status`.
- A rejected record now prints one line per bad field under the error summary, so
  the operator sees which field was wrong.

### Changed

- The four code-keyed record stores share one reader for identifier lookup, code
  lookup, paging and the audited status change, so the rules cannot drift between
  items, locations, partners and lots.
- Every command renders, pages and writes through the same helpers, and one
  `--limit` option definition serves every listing.

## [0.2.0] - 2026-12-27

### Added

- Location commands: `bay location add`, `list` and `show`, with aisle, bay and
  level coordinates, capacity in milli-units, mixing rules and an optional
  storage environment.
- `bay metrics export` publishes record counters for a monitoring agent's textfile
  collector; `docs/operations.md` documents the consumer.

### Changed

- The schema composes its repeated column shapes from one declaration, and the
  code-bearing specs share one validator factory, so a bound or a column type is
  defined once.

## [0.1.0] - 2026-12-27

### Added

- Project skeleton: package layout, typed error hierarchy, integer money and
  quantity value objects, injectable clock, sortable identifiers, layered
  configuration loading, structured logging setup and the SQLite connection
  wrapper with an append-only migration runner.
