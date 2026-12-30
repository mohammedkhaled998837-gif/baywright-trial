"""The README's quick start is executed, not trusted.

Prose drifts away from a program faster than anything else in a repository, and a
quick start that does not run is the first thing a new operator hits. This test
runs every line of the block against a throwaway data directory, and checks that
the packages the architecture section names are in the tree.
"""

from __future__ import annotations

import re
import shlex
from pathlib import Path

from tests.conftest import Invoke

README = Path(__file__).resolve().parents[1] / "README.md"


def quick_start_commands() -> list[list[str]]:
    """The arguments of every `bay` line in the README's quick start block."""
    text = README.read_text(encoding="utf-8")
    block = re.search(r"## Quick start\n\n(?:.*?\n)*?```bash\n(.*?)```", text, re.DOTALL)
    assert block is not None, "the README has no quick start block"
    commands: list[list[str]] = []
    for line in block.group(1).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        words = shlex.split(stripped)
        assert words[0] == "bay", f"quick start line does not call bay: {stripped}"
        commands.append(words[1:])
    return commands


def test_the_readme_quick_start_runs(invoke: Invoke) -> None:
    commands = quick_start_commands()
    assert len(commands) >= 8
    for command in commands:
        result = invoke(*command)
        assert result.exit_code == 0, f"{' '.join(command)} failed: {result.stderr}"


def test_the_architecture_section_names_packages_that_exist() -> None:
    """Every `src/baywright/` path the README lists is in the tree."""
    root = Path(__file__).resolve().parents[1] / "src" / "baywright"
    text = README.read_text(encoding="utf-8")
    listed = re.findall(r"^  ([a-z_]+(?:\.py|/))", text, re.MULTILINE)
    assert listed, "the README lists no packages"
    for name in listed:
        assert (root / name).exists(), f"README names {name}, which does not exist"
