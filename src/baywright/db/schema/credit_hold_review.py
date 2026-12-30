"""Version 25: the day a hold should be looked at again.

A hold with no date on it is a hold nobody revisits. The customer stops ordering, the reason
sits on the record, and six months later the question "is this still true?" has no answer
because nobody wrote down when it was meant to be asked. The review date is that question,
put in the future at the moment the hold went on, so the holds page can say which ones are
due rather than leaving it to memory.

It is nullable: a hold put on for an obvious, short reason does not need a date, and
inventing one would fill the page with reviews nobody asked for.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

CREDIT_HOLD_REVIEW_SCHEMA = Migration(
    version=25,
    name="credit_hold_review",
    statements=("ALTER TABLE partner ADD COLUMN credit_hold_review_on TEXT",),
)
