"""The gates are declared once and checked in both places.

There are two kinds of gate, and consistency means each one appears in exactly the
places it belongs:

* a **local** gate needs no network and no docker - tests, lint, format, types, the
  security rules, the commit names. It blocks the tag *and* the build, with the
  same numbers in both, because a build that can be red while a tag is green is a
  contradiction someone will find.
* a **CI-only** gate needs the network or docker - the dependency audit, the
  container build. It blocks the build and is not a release gate, because a
  machine that makes a tag has neither. It is never `continue-on-error`: if it
  fails, that is a result to fix.

`continue-on-error` belongs to one thing only: a gate that is red by a recorded
decision and monitored rather than blocking, listed in `release.MONITORED_ONLY`.
"""

from __future__ import annotations

import pathlib
import re

import pytest
from scripts import release

ROOT = pathlib.Path(release.__file__).resolve().parents[1]
CI = ROOT / ".github" / "workflows" / "ci.yml"


def ci_steps() -> list[tuple[str, str, bool]]:
    """Every step in the CI workflow: its name, what it runs, and whether it may fail."""
    steps: list[tuple[str, str, bool]] = []
    name = ""
    run = ""
    may_fail = False
    for line in CI.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("- name:"):
            if name:
                steps.append((name, run, may_fail))
            name = stripped.split("- name:", 1)[1].strip()
            run = ""
            may_fail = False
        elif stripped.startswith("continue-on-error: true"):
            may_fail = True
        elif stripped.startswith("run:"):
            run = stripped.split("run:", 1)[1].strip()
        elif stripped.startswith("- run:") and name:
            run = stripped.split("- run:", 1)[1].strip()
    if name:
        steps.append((name, run, may_fail))
    return steps


def key_of(command: str) -> str:
    """The tool a step runs, so the release gates and the CI steps can be compared.

    Both sides write the same tool in different shapes - `python -m ruff check .`
    in the release script, `uv run ruff check .` in the workflow - so the
    interpreter, the runner and the flags are dropped and the tool's own words are
    kept.
    """
    words = [
        word
        for word in command.split()
        if not word.startswith("-")
        and "python" not in pathlib.Path(word).name
        and word not in {"uv", "run"}
    ]
    script = next((word for word in words if word.endswith(".py")), None)
    if script is not None:
        return pathlib.Path(script).name
    if not words:
        return ""
    if words[0] in {"ruff", "pip"} and len(words) > 1 and not words[1].startswith("."):
        return f"{words[0]} {words[1]}"
    return words[0]


# The CI step that performs a gate's check, when the local run splits it up. The
# test suite is three shards locally because one call cannot run them all, but in
# CI it is a single `pytest --cov --cov-fail-under` step, which erases its own
# coverage data first: the same checks, differently divided.
CI_PERFORMS = {
    "erase-coverage": "pytest",
    "coverage": "pytest",
    "tests-1": "pytest",
    "tests-2": "pytest",
    "tests-3": "pytest",
}


@pytest.mark.parametrize("gate", release.gates_for(ROOT), ids=lambda gate: gate.name)
def test_every_local_gate_runs_in_ci_as_well(gate: release.Gate) -> None:
    """A gate that blocks the tag has to block the build too."""
    keys = {key_of(step[1]) for step in ci_steps() if step[1]}
    key = CI_PERFORMS.get(gate.name, key_of(" ".join(gate.command)))
    assert key in keys, f"{gate.name} is not a CI step"


def test_the_coverage_floor_is_the_same_in_both_places() -> None:
    """Same number, or the weaker of the two is the real one."""
    gate = next(gate for gate in release.gates_for(ROOT) if gate.name == "coverage")
    assert f"--fail-under={release.COVERAGE_FLOOR}" in gate.command
    assert f"--cov-fail-under={release.COVERAGE_FLOOR}" in CI.read_text(encoding="utf-8")


@pytest.mark.parametrize(("name", "marker"), sorted(release.CI_ONLY.items()))
def test_a_ci_only_gate_is_not_a_release_gate(name: str, marker: str) -> None:
    """It cannot run on the machine that tags, so it must not pretend to."""
    assert name not in [gate.name for gate in release.gates_for(ROOT)]
    assert marker in CI.read_text(encoding="utf-8"), f"{name} is not in the CI workflow"


def test_the_dependency_audit_runs_in_ci_on_the_runtime_set() -> None:
    """The audit that blocks the build is the one that asks what a user installs."""
    assert "scripts/audit_runtime.py" in CI.read_text(encoding="utf-8")


def test_continue_on_error_is_only_for_a_recorded_exception() -> None:
    """A step allowed to fail has to be a decision on the list, not an accident."""
    allowed = set(release.MONITORED_ONLY)
    for name, _run, may_fail in ci_steps():
        if not may_fail:
            continue
        assert any(entry in name.lower() for entry in allowed), (
            f"{name} may fail without being on the monitored list"
        )


def test_a_monitored_gate_does_not_block_the_release() -> None:
    """Red by decision means the same in both places: monitored, never blocking."""
    gate_names = {gate.name for gate in release.gates_for(ROOT)}
    assert not set(release.MONITORED_ONLY) & gate_names


def test_the_duplication_report_is_the_monitored_one() -> None:
    """The one gate this repository runs red, and the reason is in the CHANGELOG."""
    assert release.MONITORED_ONLY == ("duplication",)
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "duplication" in changelog.lower()


def test_the_clean_install_runs_in_ci_before_anything_is_tagged() -> None:
    """A suite that passes only in an environment that already had the versions is a
    suite that has not been run where a user runs it: a new venv, pip, every extra."""
    text = CI.read_text(encoding="utf-8")
    assert "fresh-install" in text
    assert 'pip install -e ".[dev,telemetry]"' in text
    assert "python -m venv /tmp/fresh" in text
    assert "--cov-fail-under=96" in text
    assert "fresh-install" in release.CI_ONLY
    assert "fresh-install" not in [gate.name for gate in release.gates_for(ROOT)]


def test_every_dependency_range_has_a_ceiling() -> None:
    """An open range is a decision to take whatever is published next, untested."""
    manifest = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    declared = re.findall(r'"([A-Za-z0-9_.\-]+)\s*(>=|==|~=)([^"]*)"', manifest)
    assert declared, "no dependency ranges found to check"
    unbounded = [
        f"{name}{specifier}{rest}" for name, specifier, rest in declared if "<" not in rest
    ]
    assert not unbounded, f"these ranges have no ceiling: {unbounded}"
