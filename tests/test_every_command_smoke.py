"""Every command the parser knows answers, even when it is given nonsense.

A documented command that raises is worse than a missing one: it looks present,
it is advertised in `bay --help`, and it fails with a traceback the moment an
operator tries it. This test reads the parser, builds the smallest legal argument
list for each command from the parameters themselves, runs them all against one
seeded warehouse, and requires an answer - an exit status and a message - rather
than an unexpected exception.

The argument list is derived, not written by hand, so a command added tomorrow is
covered the moment it is registered. What each command is given is deliberately
wrong for its domain: a number that does not exist, a date in the past, a code
nobody registered. The command is expected to say so. What it is not allowed to do
is blow up.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import click
import pytest

from baywright.cli.main import cli
from baywright.store import items as item_store
from tests.conftest import CliResult, Invoke

INTERNAL = "error [internal]"
DATE_NAMES = ("from", "to", "expected", "requested", "expires", "on", "since", "until")
PATH_NAMES = ("out", "path", "backup_path", "file", "directory")
TEXT_VALUES = {
    "rate": "0.05",
    "quantity": "1",
    "counted": "1",
    "capacity": "10",
    "aisle": "1",
    "bay": "1",
    "level": "1",
    "limit": "5",
    "weight_g": "10",
    "units_per_case": "2",
    "shelf_life_days": "30",
    "days": "30",
    "max_lots": "1",
}


def leaf_commands() -> list[tuple[str, click.Command]]:
    """Every command that runs, as its words on the command line."""
    found: list[tuple[str, click.Command]] = []

    def walk(command: click.Command, path: list[str]) -> None:
        if isinstance(command, click.Group):
            for name, child in command.commands.items():
                walk(child, [*path, name])
            return
        found.append((" ".join(path), command))

    walk(cli, [])
    return found


def today() -> str:
    """The warehouse's own day, which is when a billable period may end."""
    return datetime.now(tz=timezone.utc).date().isoformat()


def a_date() -> str:
    """A day far enough back that a period ending today has already ended."""
    return (datetime.now(tz=timezone.utc).date() - timedelta(days=30)).isoformat()


def an_existing_path(kind: click.Path, tmp_path: Path) -> str:
    """A path the parser will accept: it must exist when the parameter says so."""
    if not kind.exists:
        return str(tmp_path / "smoke-output")
    if kind.file_okay is False:
        directory = tmp_path / "smoke-directory"
        directory.mkdir(exist_ok=True)
        return str(directory)
    target = tmp_path / "smoke-file"
    target.write_text("", encoding="utf-8")
    return str(target)


def value_for(param: click.Parameter, name: str, tmp_path: Path) -> str:
    """A legal value of the right shape for one parameter, and no more than that."""
    kind = param.type
    if isinstance(kind, click.Choice):
        first = kind.choices[0]
        return str(first[0]) if isinstance(first, tuple) else str(first)
    if isinstance(kind, click.types.IntParamType):
        return "1"
    if isinstance(kind, click.Path):
        return an_existing_path(kind, tmp_path)
    if name in PATH_NAMES:
        return str(tmp_path / "smoke-output")
    if name in DATE_NAMES:
        return a_date() if name != "to" else today()
    return TEXT_VALUES.get(name, "SMOKE-1")


def minimal_arguments(command: click.Command, *, name: str, tmp_path: Path) -> list[str]:
    """The shortest command line the parser accepts, with values it will reject."""
    arguments: list[str] = []
    for param in command.params:
        if isinstance(param, click.Argument):
            if param.required:
                arguments.append(value_for(param, param.name or "", tmp_path))
            continue
        if not isinstance(param, click.Option) or not param.required:
            continue
        flag = param.opts[0]
        arguments.append(flag)
        if not param.is_flag:
            arguments.append(value_for(param, flag.lstrip("-"), tmp_path))
    return arguments


@pytest.fixture
def warehouse(invoke: Invoke) -> None:
    """One seeded warehouse every command is then pointed at."""
    assert invoke("init", "--code", "MAIN", "--name", "Main Warehouse").exit_code == 0
    assert (
        invoke(
            "partner", "add", "--code", "SUP-1", "--name", "Supply", "--role", "supplier"
        ).exit_code
        == 0
    )
    assert invoke("item", "add", "--sku", "BOLT-M8", "--name", "Bolt").exit_code == 0
    assert (
        invoke(
            "location",
            "add",
            "--code",
            "A-01-01",
            "--aisle",
            "1",
            "--bay",
            "1",
            "--level",
            "1",
            "--capacity",
            "100",
        ).exit_code
        == 0
    )


def test_every_command_answers_instead_of_raising(
    warehouse: None, invoke: Invoke, tmp_path: Path
) -> None:
    """A registered command is a command an operator can run without a traceback."""
    commands = leaf_commands()
    assert len(commands) > 40, "the parser walk found suspiciously few commands"
    for name, command in commands:
        arguments = [*name.split(), *minimal_arguments(command, name=name, tmp_path=tmp_path)]
        result: CliResult = invoke(*arguments)
        output = result.stdout + result.stderr
        assert INTERNAL not in output, (
            f"bay {name} raised an unexpected exception\narguments: {' '.join(arguments)}\n{output}"
        )
        assert "Traceback" not in output, f"bay {name} printed a traceback\n{output}"
        assert result.exit_code in (0, 1, 2, 3, 4, 5), (
            f"bay {name} exited {result.exit_code}\n{output}"
        )
        assert output.strip(), f"bay {name} said nothing at all"
        assert "Usage:" not in output, (
            f"bay {name} was given an argument list the parser rejects\n"
            f"arguments: {' '.join(arguments)}\n{output}"
        )


def test_the_walk_reaches_every_documented_command() -> None:
    """The guard is only as good as its reach: the reference page and it agree."""
    page = Path(__file__).resolve().parents[1] / "docs" / "commands.md"
    documented = {
        line.split("`bay ")[1].split("`")[0]
        for line in page.read_text(encoding="utf-8").splitlines()
        if line.startswith("- `bay ")
    }
    assert {name for name, _ in leaf_commands()} == documented


def test_a_crash_shows_up_as_an_internal_error(
    warehouse: None, invoke: Invoke, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The guard above is only worth having while a crash is visible, so prove it is."""

    def explode(*args: object, **kwargs: object) -> None:
        raise TypeError("a defect worth catching")

    monkeypatch.setattr(item_store, "require_by_sku", explode)
    result: CliResult = invoke("item", "show", "BOLT-M8")
    assert INTERNAL in result.stdout + result.stderr
    assert result.exit_code != 0
