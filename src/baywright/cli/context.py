"""The object a command receives: configuration, clock, identifiers, database."""

from __future__ import annotations

import getpass
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Final, TypeVar

import click

from baywright.clock import Clock, SystemClock, local_date
from baywright.config import Config
from baywright.db.connection import Database
from baywright.db.migrations import applied_versions
from baywright.db.schema import MIGRATIONS
from baywright.errors import StorageError
from baywright.ids import IdFactory, UlidFactory
from baywright.store import warehouse

FALLBACK_ACTOR: Final[str] = "operator"
REQUIRED_VERSION: Final[int] = MIGRATIONS[-1].version

Result = TypeVar("Result")


def resolve_actor(explicit: str | None, config: Config) -> str:
    """Decide which actor name is recorded on a mutation.

    The order is the flag, then the configured default, then the operating system
    account that ran the command. The actor is attribution, not authentication:
    it says who to ask, and SECURITY.md states plainly that it proves nothing.
    """
    for candidate in (explicit, config.actor):
        if candidate is not None and candidate.strip():
            return candidate.strip()
    try:
        account = getpass.getuser().strip()
    except (KeyError, OSError):  # pragma: no cover - depends on the host account
        account = ""
    return account or FALLBACK_ACTOR


@dataclass(slots=True)
class AppContext:
    """Everything a command needs, built once per invocation."""

    config: Config
    json_output: bool = False
    force: bool = False
    actor: str | None = None
    clock: Clock = field(default_factory=SystemClock)
    ids: IdFactory = field(default_factory=UlidFactory)
    _database: Database | None = field(default=None, repr=False)
    _checked: bool = field(default=False, repr=False)

    def __post_init__(self) -> None:
        if isinstance(self.ids, UlidFactory) and not isinstance(self.clock, SystemClock):
            self.ids = UlidFactory(clock=self.clock)

    @property
    def effective_actor(self) -> str:
        return resolve_actor(self.actor, self.config)

    def database(self, *, create: bool = False) -> Database:
        """Open the database once per invocation and keep it open."""
        if self._database is None:
            self._database = Database.open(self.config.database_path, create=create)
        return self._database

    def require_database(self, *, any_version: bool = False) -> Database:
        """Open the database, or explain that it has to be set up or brought up to date.

        Only the commands that upgrade, check or save an older book pass any_version.
        """
        try:
            database = self.database()
        except StorageError as error:
            raise StorageError(
                "warehouse database is not initialised",
                path=str(self.config.database_path),
                hint="run 'bay init' first",
            ) from error
        if not any_version and not self._checked:
            self._require_schema(database)
            self._checked = True
        return database

    def _require_schema(self, database: Database) -> None:
        found = max(applied_versions(database), default=0)
        if found < REQUIRED_VERSION:
            hint = "save a copy with 'bay backup', then run 'bay migrate'"
        elif found > REQUIRED_VERSION:
            hint = "upgrade baywright or restore an older backup"
        else:
            return
        raise StorageError(
            f"this warehouse is at schema version {found} and baywright needs {REQUIRED_VERSION}",
            hint=hint,
        )

    def today(self) -> date:
        return local_date(
            self.clock, offset_hours=warehouse.offset_hours(self.require_database().read())
        )

    def page(self, rows: list[Result], *, limit: int) -> list[Result]:
        """Shorten the displayed rows after computing totals on the full set."""
        if len(rows) <= limit:
            return rows
        self.require_database().read().truncated = True
        return rows[:limit]

    def take_truncation(self) -> bool:
        """Consume the notice once, whether output is JSON, a table or CSV."""
        if self._database is None or not self._database.read().truncated:
            return False
        self._database.read().truncated = False
        return True

    def close(self) -> None:
        if self._database is not None:
            if self.take_truncation():
                click.echo("results truncated at the requested page size", err=True)
            self._database.close()
            self._database = None

    def read(self, operation: Callable[..., Result], /, **arguments: object) -> Result:
        """Run one store read against the open database and return its result."""
        return operation(self.require_database().read(), **arguments)

    def write(self, operation: Callable[..., Result], /, **arguments: object) -> Result:
        """Run one store call inside a write transaction and return its result.

        Every store takes the same identity arguments - the identifier factory,
        the clock and the actor - so a command that creates or changes a record
        states only what is specific to it. The transaction is opened here, which
        is why a command cannot forget to commit or leave one open on an error.
        """
        database = self.require_database()
        with database.transaction() as tx:
            return operation(
                tx, ids=self.ids, clock=self.clock, actor=self.effective_actor, **arguments
            )
