"""The release script: it must refuse every red tree, and tag only a green one."""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from scripts import release

ROOT = Path(release.__file__).resolve().parents[1]

GREEN = {"tests": 0, "lint": 0, "format": 0, "types": 0, "security": 0}
HEAD_SHA = "1" * 40


class FakeShell:
    """A shell that answers from a script instead of running anything."""

    def __init__(
        self,
        *,
        dirty: Sequence[str] = (),
        tags: Sequence[str] = (),
        failing: Sequence[str] = (),
        broken: Sequence[str] = (),
    ) -> None:
        self.dirty = list(dirty)
        self.tags = set(tags)
        self.failing = set(failing)
        self.broken = set(broken)
        self.calls: list[tuple[str, ...]] = []

    def _named(self, staged: bool) -> list[str]:
        """The paths this fake reports as changed, split by where the change sits."""
        names = []
        for line in self.dirty:
            is_staged = not line.startswith(("??", " M", "M ")) and not line.startswith(" D")
            if is_staged == staged:
                names.append(line[3:].strip())
        return names

    def run(self, command: Sequence[str], cwd: Path) -> tuple[int, str]:
        self.calls.append(tuple(command))
        answer: tuple[int, str] = (0, "")
        if command[:2] == ("git", "diff"):
            names = self._named(staged="--cached" in command)
            answer = (
                (0, "\n".join(names)) if "--name-only" in command else ((1 if names else 0), "")
            )
        elif command[:2] == ("git", "ls-files"):
            answer = (0, "\n".join(line[3:] for line in self.dirty if line.startswith("??")))
        elif command[:2] == ("git", "rev-parse"):
            if str(command[-1]) == "HEAD":
                answer = (0, HEAD_SHA)
            else:
                tag = str(command[-1]).split("/")[-1]
                answer = (0, "") if tag in self.tags else (1, "")
        elif " ".join(command[:2]) in self.broken:
            answer = (1, "the repository refused")
        elif command[:2] == ("git", "tag"):
            # git tag -a v1.2.3 -m v1.2.3: the tag is the first word that is not a flag.
            words = [word for word in command[2:] if not word.startswith("-")]
            if words:
                self.tags.add(words[0])
        else:
            for gate in release.gates_for(cwd):
                if tuple(command) == gate.command:
                    answer = (1 if gate.name in self.failing else 0), f"{gate.name} output"
        return answer


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A minimal tree holding the three places a version lives."""
    (tmp_path / "src" / "baywright").mkdir(parents=True)
    (tmp_path / "src" / "baywright" / "version.py").write_text(
        '__version__: Final = "0.11.0"\n', encoding="utf-8"
    )
    (tmp_path / "pyproject.toml").write_text('version = "0.11.0"\n', encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n## [0.11.0] - 2026-12-27\n", encoding="utf-8"
    )
    # The gates are built from the test files on disk, so the fixture has three:
    # enough for every shard to exist, so the gate list matches the real one.
    (tmp_path / "tests").mkdir()
    for name in ("test_a.py", "test_b.py", "test_c.py"):
        (tmp_path / "tests" / name).write_text("", encoding="utf-8")
    return tmp_path


def test_a_clean_green_tree_is_tagged(repo: Path) -> None:
    shell = FakeShell()
    assert release.release_problems(shell, repo, "0.11.0") == []
    release.create_tag(shell, repo, "0.11.0")
    assert "v0.11.0" in shell.tags


def test_an_uncommitted_change_refuses_the_release(repo: Path) -> None:
    shell = FakeShell(dirty=[" M src/baywright/version.py"])
    problems = release.release_problems(shell, repo, "0.11.0")
    assert any("src/baywright/version.py" in problem for problem in problems)


def test_a_dirty_tree_stops_before_the_gates_run(repo: Path) -> None:
    shell = FakeShell(dirty=["?? notes.txt"])
    release.release_problems(shell, repo, "0.11.0")
    gate_commands = {gate.command for gate in release.gates_for(repo)}
    assert not [call for call in shell.calls if call in gate_commands]


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("src/baywright/version.py", '__version__: Final = "0.10.0"\n'),
        ("pyproject.toml", 'version = "0.10.0"\n'),
        ("CHANGELOG.md", "# Changelog\n\n## [0.10.0] - 2026-12-27\n"),
    ],
)
def test_a_number_that_disagrees_refuses_the_release(repo: Path, path: str, text: str) -> None:
    (repo / path).write_text(text, encoding="utf-8")
    problems = release.release_problems(FakeShell(), repo, "0.11.0")
    assert any("not 0.11.0" in problem for problem in problems)


def test_a_staged_change_refuses_the_release(repo: Path) -> None:
    """A change already added to the index is not committed either."""
    problems = release.release_problems(
        FakeShell(dirty=["A  src/baywright/new.py"]), repo, "0.11.0"
    )
    assert any("staged changes" in problem for problem in problems)


def test_the_guard_refreshes_the_index_before_asking_the_diffs(repo: Path) -> None:
    """The stat cache is refreshed first, and `git status` is never parsed."""
    shell = FakeShell()
    release.dirty_paths(shell, repo)
    assert shell.calls[0] == ("git", "update-index", "--refresh")
    assert ("git", "diff", "--quiet") in shell.calls
    assert ("git", "diff", "--cached", "--quiet") in shell.calls
    assert not [call for call in shell.calls if call[:2] == ("git", "status")]


def test_a_change_whose_timestamp_was_restored_still_refuses_the_release(
    repo: Path,
) -> None:
    """A stat cache would miss this edit; the release guard must not."""
    shell = release.SubprocessShell()
    for command in (
        ("git", "init", "-q", "."),
        ("git", "config", "user.email", "tester@example.com"),
        ("git", "config", "user.name", "Tester"),
        ("git", "add", "-A"),
        ("git", "commit", "-qm", "tree"),
    ):
        status, output = shell.run(command, repo)
        assert status == 0, f"{' '.join(command)}: {output}"
    target = repo / "src" / "baywright" / "version.py"
    before = target.stat()
    original = target.read_text(encoding="utf-8")
    replacement = original.replace("0.11.0", "0.12.0")
    assert len(replacement) == len(original)
    target.write_text(replacement, encoding="utf-8")
    os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert target.stat().st_size == before.st_size
    assert target.stat().st_mtime_ns == before.st_mtime_ns
    assert release.dirty_paths(shell, repo), "an edit with the old timestamp was reported clean"


def test_the_changelog_check_ignores_unreleased(repo: Path) -> None:
    assert release.changelog_version(repo) == "0.11.0"


def test_an_existing_tag_refuses_the_release(repo: Path) -> None:
    problems = release.release_problems(FakeShell(tags=["v0.11.0"]), repo, "0.11.0")
    assert any("already exists" in problem for problem in problems)


def test_a_bad_version_shape_refuses_the_release(repo: Path) -> None:
    problems = release.release_problems(FakeShell(), repo, "0.11")
    assert any("not MAJOR.MINOR.PATCH" in problem for problem in problems)


@pytest.mark.parametrize("gate", [gate.name for gate in release.gates_for(ROOT)])
def test_every_gate_can_refuse_the_release(repo: Path, gate: str) -> None:
    """A gate that cannot stop the release is a check nobody is running."""
    failures = release.run_gates(FakeShell(failing=[gate]), repo, "0.11.0")
    assert any(problem.startswith(f"{gate} failed") for problem in failures)
    log = release.read_gate_log(repo)
    assert log is not None
    assert [entry["name"] for entry in log["gates"] if not entry["ok"]] == [gate]


def test_a_dry_run_checks_everything_and_tags_nothing(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shell = FakeShell()
    assert release.main(["--version", "0.11.0", "--dry-run"], shell=shell, root=repo) == 0
    assert shell.tags == set()
    gate_commands = {gate.command for gate in release.gates_for(repo)}
    assert len([call for call in shell.calls if call in gate_commands]) == len(gate_commands)
    assert release.read_gate_log(repo) is None, "a dry run wrote a gate log"


def test_a_refused_release_exits_one(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    shell = FakeShell(dirty=[" M README.md"])
    assert release.main(["--version", "0.11.0"], shell=shell, root=repo) == 1
    assert shell.tags == set()


def test_the_tests_gate_uses_the_same_coverage_floor_as_ci() -> None:
    """A release check weaker than the build check lets a red build be tagged."""
    assert release.COVERAGE_FLOOR == 96
    coverage = next(gate for gate in release.gates_for(ROOT) if gate.name == "coverage")
    assert "--fail-under=96" in coverage.command
    workflow = Path(release.__file__).resolve().parents[1] / ".github/workflows/ci.yml"
    assert "--cov-fail-under=96" in workflow.read_text(encoding="utf-8")


def test_a_release_writes_the_history_beside_the_tag(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The tag and the bundle are the two things a release leaves behind."""
    shell = FakeShell()
    assert release.main(["--version", "0.11.0"], shell=shell, root=repo) == 0
    tag_at = next(index for index, call in enumerate(shell.calls) if call[:2] == ("git", "tag"))
    bundle_at = next(
        index for index, call in enumerate(shell.calls) if call[:2] == ("git", "bundle")
    )
    assert bundle_at > tag_at
    assert "--all" in shell.calls[bundle_at]
    assert str(shell.calls[bundle_at][3]).endswith(".bundle")


def test_a_dry_run_writes_no_bundle(repo: Path) -> None:
    shell = FakeShell()
    release.main(["--version", "0.11.0", "--dry-run"], shell=shell, root=repo)
    assert not [call for call in shell.calls if call[:2] == ("git", "bundle")]


def write_log(repo: Path, *, commit: str = HEAD_SHA, minutes_ago: int = 0, drop: str = "") -> None:
    """A gate log that looks exactly like the one --check writes."""
    results = [
        {"name": gate.name, "command": " ".join(gate.command), "ok": True, "status": 0}
        for gate in release.gates_for(repo)
        if gate.name != drop
    ]
    release.write_gate_log(repo, commit=commit, results=results)
    if minutes_ago:
        path = release.gate_log_path(repo)
        log = json.loads(path.read_text(encoding="utf-8"))
        moment = datetime.now(tz=timezone.utc) - timedelta(minutes=minutes_ago)
        log["written_at"] = moment.isoformat()
        path.write_text(json.dumps(log), encoding="utf-8")


def test_a_tag_refuses_a_log_for_another_commit(repo: Path) -> None:
    """The log is a claim about one commit; a newer HEAD has not been tested."""
    write_log(repo, commit="2" * 40)
    shell = FakeShell()
    assert release.main(["--version", "0.11.0", "--tag"], shell=shell, root=repo) == 1
    assert shell.tags == set()


def test_a_tag_refuses_a_log_older_than_the_limit(repo: Path) -> None:
    write_log(repo, minutes_ago=release.FRESH_MINUTES + 1)
    shell = FakeShell()
    assert release.main(["--version", "0.11.0", "--tag"], shell=shell, root=repo) == 1
    assert shell.tags == set()


def test_a_tag_refuses_a_changed_gate_list(repo: Path) -> None:
    """A gate added after the log was written has never run for this commit."""
    write_log(repo, drop="types")
    shell = FakeShell()
    assert release.main(["--version", "0.11.0", "--tag"], shell=shell, root=repo) == 1
    assert shell.tags == set()


def test_a_tag_refuses_a_hand_edited_log(repo: Path) -> None:
    write_log(repo)
    path = release.gate_log_path(repo)
    log = json.loads(path.read_text(encoding="utf-8"))
    log["gates"][0]["ok"] = False
    path.write_text(json.dumps(log), encoding="utf-8")
    shell = FakeShell()
    assert release.main(["--version", "0.11.0", "--tag"], shell=shell, root=repo) == 1
    assert shell.tags == set()


def test_a_tag_refuses_a_log_that_records_a_failed_gate(repo: Path) -> None:
    results = [
        {
            "name": gate.name,
            "command": " ".join(gate.command),
            "ok": gate.name != "lint",
            "status": 1,
        }
        for gate in release.gates_for(repo)
    ]
    release.write_gate_log(repo, commit=HEAD_SHA, results=results)
    problems = release.log_problems(FakeShell(), repo, "0.11.0")
    assert any("lint failed when the gates ran" in problem for problem in problems)


def test_a_tag_without_a_log_refuses(repo: Path) -> None:
    shell = FakeShell()
    assert release.main(["--version", "0.11.0", "--tag"], shell=shell, root=repo) == 1
    assert shell.tags == set()


def test_reuse_gates_does_not_take_another_commits_log(repo: Path) -> None:
    write_log(repo, commit="2" * 40)
    shell = FakeShell()
    code = release.main(["--version", "0.11.0", "--check", "--reuse-gates"], shell=shell, root=repo)
    assert code == 0
    gate_commands = {gate.command for gate in release.gates_for(repo)}
    assert [call for call in shell.calls if call in gate_commands], "the gates were skipped"


def test_reuse_gates_skips_the_gates_for_the_same_commit(repo: Path) -> None:
    write_log(repo)
    shell = FakeShell()
    code = release.main(["--version", "0.11.0", "--check", "--reuse-gates"], shell=shell, root=repo)
    assert code == 0
    gate_commands = {gate.command for gate in release.gates_for(repo)}
    assert not [call for call in shell.calls if call in gate_commands]


def test_a_tag_that_git_refuses_is_an_error_not_a_quiet_success(repo: Path) -> None:
    """A release that prints nothing and exits zero is worse than a loud failure."""
    write_log(repo)
    shell = FakeShell(broken=["git tag"])
    with pytest.raises(SystemExit, match="git tag v0.11.0 failed"):
        release.main(["--version", "0.11.0", "--tag"], shell=shell, root=repo)
    assert shell.tags == set()


def test_a_bundle_that_cannot_be_written_does_not_take_the_tag_back(repo: Path) -> None:
    """The tag is the promise and the bundle is the evidence: keep the promise."""
    write_log(repo)
    shell = FakeShell(broken=["git bundle"])
    with pytest.raises(SystemExit, match="git bundle create"):
        release.main(["--version", "0.11.0", "--tag"], shell=shell, root=repo)
    assert "v0.11.0" in shell.tags


def test_the_bundle_holds_the_whole_history(repo: Path) -> None:
    """A bundle without --all would be the working tree again, and that is the gap."""
    shell = FakeShell()
    target = release.write_bundle(shell, repo)
    bundle = next(call for call in shell.calls if call[:2] == ("git", "bundle"))
    assert bundle == ("git", "bundle", "create", str(target), "--all")
    assert target.name == f"{repo.resolve().name}.bundle"


def test_the_flags_say_what_they_do_and_nothing_else() -> None:
    """Every path through the release starts here, so the defaults are the promise."""
    arguments = release.parse(["--version", "1.2.3"])
    assert arguments.version == "1.2.3"
    assert not arguments.check
    assert not arguments.tag
    assert not arguments.all
    assert not arguments.dry_run
    assert not arguments.reuse_gates
    with pytest.raises(SystemExit):
        release.parse([])


def test_a_dry_run_that_fails_exits_one_and_leaves_no_log(repo: Path) -> None:
    shell = FakeShell(failing=["lint"])
    assert release.main(["--version", "0.11.0", "--dry-run"], shell=shell, root=repo) == 1
    assert release.read_gate_log(repo) is None
    assert shell.tags == set()


def test_the_gate_log_lives_where_it_cannot_be_committed(repo: Path) -> None:
    """A log inside the tree would be a file the next clean-tree check finds."""
    assert release.gate_log_path(repo).parent == repo / ".git"


@pytest.mark.parametrize("gates", [None, "lint", [None], [{"name": "lint", "ok": "false"}]])
def test_malformed_gate_results_cannot_authorize_a_tag(repo: Path, gates: object) -> None:
    write_log(repo)
    path = release.gate_log_path(repo)
    log = json.loads(path.read_text(encoding="utf-8"))
    log["gates"] = gates
    path.write_text(json.dumps(log), encoding="utf-8")
    assert release.read_gate_log(repo) is None
    assert release.log_problems(FakeShell(), repo, "0.11.0")


def test_a_gate_log_without_a_timezone_refuses_the_release(repo: Path) -> None:
    write_log(repo)
    path = release.gate_log_path(repo)
    log = json.loads(path.read_text(encoding="utf-8"))
    log["written_at"] = "2026-12-27T09:00:00"
    path.write_text(json.dumps(log), encoding="utf-8")
    problems = release.log_problems(FakeShell(), repo, "0.11.0")
    assert any("no usable time" in problem for problem in problems)


def test_a_log_that_cannot_be_read_is_no_log(repo: Path) -> None:
    release.gate_log_path(repo).parent.mkdir(parents=True, exist_ok=True)
    release.gate_log_path(repo).write_text("not json", encoding="utf-8")
    assert release.read_gate_log(repo) is None
    problems = release.log_problems(FakeShell(), repo, "0.11.0")
    assert any("no gate log" in problem for problem in problems)


def test_one_gate_is_recorded_by_itself(repo: Path) -> None:
    """A suite too slow for one call is walked a gate at a time, each writing its own row."""
    shell = FakeShell()
    assert release.run_one_gate(shell, repo, "0.11.0", "lint") == 0
    log = release.read_gate_log(repo)
    assert log is not None
    assert log["commit"] == HEAD_SHA
    assert [entry["name"] for entry in log["gates"]] == ["lint"]
    assert log["hash"] == release._digest(HEAD_SHA, log["gates"])


def test_a_gate_that_fails_is_recorded_as_failed(repo: Path) -> None:
    shell = FakeShell(failing=["lint"])
    assert release.run_one_gate(shell, repo, "0.11.0", "lint") == 1
    log = release.read_gate_log(repo)
    assert log is not None
    assert [entry["ok"] for entry in log["gates"]] == [False]


def test_an_unknown_gate_is_refused(repo: Path) -> None:
    shell = FakeShell()
    assert release.run_one_gate(shell, repo, "0.11.0", "nothing") == 1
    assert release.read_gate_log(repo) is None


def test_the_tag_waits_until_every_gate_is_recorded(repo: Path) -> None:
    shell = FakeShell()
    release.run_one_gate(shell, repo, "0.11.0", "lint")
    problems = release.log_problems(shell, repo, "0.11.0")
    assert any("gate list changed" in problem for problem in problems)


def test_every_gate_recorded_in_order_lets_the_tag_through(repo: Path) -> None:
    shell = FakeShell()
    for gate in release.gates_for(repo):
        assert release.run_one_gate(shell, repo, "0.11.0", gate.name) == 0
    log = release.read_gate_log(repo)
    assert log is not None
    assert [entry["name"] for entry in log["gates"]] == [
        gate.name for gate in release.gates_for(repo)
    ]
    assert not [
        problem
        for problem in release.log_problems(shell, repo, "0.11.0")
        if "gate" in problem or "hash" in problem
    ]
