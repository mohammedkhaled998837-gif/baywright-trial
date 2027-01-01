"""The working day shared by CLI setup and the dates computed at collection."""

from datetime import datetime, timezone

DESK = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
TODAY = DESK.date()
