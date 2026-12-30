"""The command reference, the changelog and the parser must be the same thing.

A command that exists in the parser but not in the reference is a surface nobody
can find; a command in the reference that the parser does not know is a promise
the program breaks the moment somebody types it. Both directions are checked
here, and every command is then run through the real parser so a command that is
wired to nothing cannot pass on the strength of its docstring.
"""

from __future__ import annotations

import re
from pathlib import Path

import click
import pytest

from baywright.cli.main import cli
from tests.conftest import Invoke

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "docs" / "commands.md"
CHANGELOG = ROOT / "CHANGELOG.md"

# A command word starts with a letter, so a global flag such as --version is not
# mistaken for a command name.
COMMAND_IN_REFERENCE = re.compile(r"`(bay [a-z][a-z0-9-]*(?: [a-z0-9-]+)*)`")
COMMAND_IN_CHANGELOG = re.compile(r"`(bay [a-z][a-z0-9-]*(?: [a-z0-9-]+)*)[^`]*`")


def command_tree(
    group: click.Group | None = None, prefix: tuple[str, ...] = ()
) -> dict[tuple[str, ...], str]:
    """Every leaf command the parser has, keyed by its path."""
    root = cli if group is None else group
    found: dict[tuple[str, ...], str] = {}
    for name, command in root.commands.items():
        path = prefix + (name,)
        if isinstance(command, click.Group):
            found.update(command_tree(command, path))
        else:
            found[path] = command.get_short_help_str(limit=90) or ""
    return found


def documented_commands() -> set[tuple[str, ...]]:
    """Every command path the reference page names."""
    text = REFERENCE.read_text(encoding="utf-8")
    return {tuple(match.split()[1:]) for match in COMMAND_IN_REFERENCE.findall(text)}


def resolve(words: list[str], tree: dict[tuple[str, ...], str]) -> tuple[str, ...] | None:
    """The longest command path at the start of these words, if there is one."""
    for length in range(len(words), 0, -1):
        path = tuple(words[:length])
        if path in tree:
            return path
    return None


def test_every_command_is_in_the_reference() -> None:
    tree = command_tree()
    missing = sorted(" ".join(path) for path in set(tree) - documented_commands())
    assert not missing, f"commands with no line in docs/commands.md: {missing}"


def test_every_documented_command_exists() -> None:
    tree = command_tree()
    invented = sorted(" ".join(path) for path in documented_commands() - set(tree))
    assert not invented, f"docs/commands.md names commands the parser does not have: {invented}"


@pytest.mark.parametrize("path", sorted(command_tree()), ids=" ".join)
def test_every_command_answers_its_own_help(invoke: Invoke, path: tuple[str, ...]) -> None:
    """The command is wired to the parser, not only to a service function."""
    result = invoke(*path, "--help")
    assert result.exit_code == 0, f"{' '.join(path)} --help failed: {result.stderr}"
    assert "Usage:" in result.stdout


def flags_of(path: tuple[str, ...]) -> set[str]:
    """Every option string the command accepts, long and short."""
    command: click.Command = cli
    for name in path:
        command = command.commands[name]  # type: ignore[attr-defined]
    found: set[str] = set()
    for param in command.params:
        found.update(param.opts)
        found.update(param.secondary_opts)
    return found


def test_every_command_the_changelog_names_is_wired() -> None:
    """A surface the changelog promises is a surface the parser must know."""
    tree = command_tree()
    text = CHANGELOG.read_text(encoding="utf-8")
    unknown: list[str] = []
    for match in COMMAND_IN_CHANGELOG.findall(text):
        words = match.split()[1:]
        path = resolve(words, tree)
        if path is None:
            unknown.append(match)
            continue
        accepted = flags_of(path)
        unknown += [
            f"{match} (no {word})"
            for word in words[len(path) :]
            if word.startswith("--") and word not in accepted
        ]
    assert not unknown, f"the changelog names commands or flags the parser does not have: {unknown}"
