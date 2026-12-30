"""Version 23: the late-fee rate each customer was given, on the partner.

A rate that lives only on the command line is a rate somebody has to remember, and the
customer it applies to has no record of agreeing to it. Putting it on the partner makes it
a property of the relationship, like the payment terms: agreed once, applied to every bill
from then on, and visible to the person who has to answer the phone.

Both columns are nullable. A partner with no rate recorded is not a partner charged 0% -
they are a partner nobody assessed, and the run that applies policies leaves them alone
rather than inventing a charge.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

LATE_FEE_POLICY_SCHEMA = Migration(
    version=23,
    name="late_fee_policy",
    statements=(
        "ALTER TABLE partner ADD COLUMN late_fee_basis_points INTEGER",
        "ALTER TABLE partner ADD COLUMN late_fee_grace_days INTEGER",
    ),
)
