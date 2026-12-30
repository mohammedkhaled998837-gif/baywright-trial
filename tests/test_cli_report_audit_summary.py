"""The audit page: what changed lately, added up by action and by actor."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_fresh_warehouse_says_what_creating_it_recorded(invoke: Invoke) -> None:
    """Creating the warehouse is itself an audited change, so the page counts that one."""
    invoke("init")
    found = json.loads(invoke("--json", "report", "audit-summary").stdout)
    assert found["rows"] >= 1
    assert any(entry["action"].startswith("warehouse") for entry in found["actions"])


def test_the_changes_are_counted_by_action(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "audit-summary").stdout)
    assert found["rows"] > 0
    assert found["first"] is not None
    assert found["last"] is not None
    actions = {entry["action"]: entry["count"] for entry in found["actions"]}
    assert actions
    assert all(count > 0 for count in actions.values())


def test_the_actor_who_made_the_changes_is_named(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "audit-summary").stdout)
    actors = {entry["actor"] for entry in found["actors"]}
    assert "tester" in actors
    printed = invoke("report", "audit-summary")
    assert "tester" in printed.stdout
    assert "changes read" in printed.stdout


def test_the_page_can_be_narrowed_to_one_actor(invoke: Invoke) -> None:
    seed_open_order(invoke)
    mine = json.loads(invoke("--json", "report", "audit-summary", "--actor", "tester").stdout)
    assert mine["rows"] > 0
    other = json.loads(invoke("--json", "report", "audit-summary", "--actor", "nobody").stdout)
    assert other["rows"] == 0


def test_the_actions_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "actions.csv"
    printed = invoke("report", "audit-summary", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "ACTION,CHANGES,ACTORS"
