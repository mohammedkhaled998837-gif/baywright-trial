"""Version 24: a hold somebody put on a customer, with the reason it went on.

The credit limit is a number the customer agreed; a hold is a decision a person made. They
are different facts and they need different records: one is arithmetic on the open book and
lifts itself the moment the money arrives, the other is a judgement - a bounced cheque, a
cheque that was never sent, an argument nobody has settled - and it stays until somebody
with the authority says otherwise.

The reason is stored beside the date because a hold without one is a mystery to the next
person who answers the phone: they can see the customer is stopped and cannot see what to
do about it. Both columns are nullable, and a partner with no hold recorded is simply a
partner nobody has stopped.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

CREDIT_HOLD_SCHEMA = Migration(
    version=24,
    name="credit_hold",
    statements=(
        "ALTER TABLE partner ADD COLUMN credit_hold_at TEXT",
        "ALTER TABLE partner ADD COLUMN credit_hold_reason TEXT",
    ),
)
