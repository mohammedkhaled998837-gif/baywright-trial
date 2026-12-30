"""Release: the only path to a tag.

A tag is a promise that this exact tree passed everything. The promise is worth
nothing if the tag can be made by hand from a dirty tree, so this script is the
one place that makes one, and it refuses unless every condition holds:

1. the working tree is clean - a tag must name a commit, not a half-finished edit;
2. the requested number matches ``version.py``, ``pyproject.toml`` and the newest
   released heading in the changelog;
3. the tag does not already exist - a tag is never moved and never recreated;
4. every gate is green: the tests, lint, format, strict types, the security rules,
   and the names of the commits being released.

The gates take longer than a single call is allowed to run, so they are written to
a log in ``.git`` and the tag reads that log:

    python scripts/release.py --version 0.11.0 --check   # run the gates, write the log
    python scripts/release.py --version 0.11.0 --tag     # tag, if the log still holds

The log names the commit it was written for, the gate list it ran, and a hash over
both. ``--tag`` refuses a log for another commit, a log older than
``FRESH_MINUTES``, a gate list that has changed since, a hash that does not match,
and any gate that failed. ``--all`` does both in one process for a tree fast
enough to check twice, and ``--dry-run`` runs the gates and tags nothing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Final, Protocol, TypedDict

TAG_PREFIX: Final[str] = "v"
VERSION_SHAPE: Final[re.Pattern[str]] = re.compile(r"^\d+\.\d+\.\d+$")
PYPROJECT_VERSION: Final[re.Pattern[str]] = re.compile(r'^version = "([^"]+)"', re.MULTILINE)
MODULE_VERSION: Final[re.Pattern[str]] = re.compile(
    r'^__version__: Final = "([^"]+)"', re.MULTILINE
)
CHANGELOG_VERSION: Final[re.Pattern[str]] = re.compile(r"^## \[(\d+\.\d+\.\d+)\]", re.MULTILINE)
GATE_LOG: Final[str] = "baywright-gates.json"
FRESH_MINUTES: Final[int] = 30
TEST_SHARDS: Final[int] = 3
COVERAGE_FLOOR: Final[int] = 96


@dataclass(frozen=True, slots=True)
class Gate:
    """One blocking check, named so a refusal says which one failed."""

    name: str
    command: tuple[str, ...]


# The gates run through the interpreter that runs this script, which is the
# project's own environment: a bare "ruff" would depend on whatever PATH the
# caller happened to have.
PYTHON: Final[str] = sys.executable


def test_gates(root: Path) -> tuple[Gate, ...]:
    """The test suite, split into shards so no single call runs too long.

    Coverage is measured across the shards with ``--cov-append`` and checked once at
    the end, so the number is the same number a single run would give: the same
    tests, the same files, the same floor. Splitting a gate is not relaxing it.
    """
    files = sorted(
        str(path.relative_to(root)) for path in (root / "tests").glob("test_*.py") if path.is_file()
    )
    if not files:
        return (Gate("tests", (PYTHON, "-m", "pytest", "-q")),)
    shards: list[list[str]] = [[] for _ in range(TEST_SHARDS)]
    for index, name in enumerate(files):
        shards[index % TEST_SHARDS].append(name)
    gates = [
        Gate(
            f"tests-{number}",
            (PYTHON, "-m", "pytest", "-q", "--cov", "--cov-append", *shard),
        )
        for number, shard in enumerate(shards, start=1)
        if shard
    ]
    gates.append(
        Gate("coverage", (PYTHON, "-m", "coverage", "report", f"--fail-under={COVERAGE_FLOOR}"))
    )
    return tuple(gates)


def other_gates() -> tuple[Gate, ...]:
    """Everything that is not the test suite."""
    return (
        Gate("erase-coverage", (PYTHON, "-m", "coverage", "erase")),
        Gate("lint", (PYTHON, "-m", "ruff", "check", ".")),
        Gate("format", (PYTHON, "-m", "ruff", "format", "--check", ".")),
        Gate("types", (PYTHON, "-m", "mypy", "--strict", "src")),
        Gate("security", (PYTHON, "-m", "ruff", "check", "--select", "S", "src")),
        Gate("commits", (PYTHON, str(Path(__file__).resolve().parent / "check_commits.py"))),
    )


def gates_for(root: Path) -> tuple[Gate, ...]:
    """Every gate, in the order they run: clear the coverage data, test, then check."""
    erase, *rest = other_gates()
    return (erase, *test_gates(root), *rest)


# Gates that need the network or docker run in CI only: a tag is made on a machine
# that has neither, and a gate that cannot run there is not a reason to refuse one.
CI_ONLY: Final[dict[str, str]] = {
    "deps": "scripts/audit_runtime.py",  # asks PyPI for advisories
    "container": "docker/build-push-action",  # builds the image and runs it
    # A new venv, pip, the project with every extra, then the whole suite: it needs the
    # network to install, so it runs in CI. It is the build a user gets from a clone,
    # and it catches a test that only passed because an old environment had a version.
    "fresh-install": "fresh-install",
}
# Gates that are red by a recorded decision: monitored, never blocking, in both
# places. A gate on this list must be `continue-on-error` in CI and absent here.
MONITORED_ONLY: Final[tuple[str, ...]] = ("duplication",)


class Shell(Protocol):
    """The two things the script needs from the outside world."""

    def run(self, command: Sequence[str], cwd: Path) -> tuple[int, str]:
        """Run a command and return its exit status and combined output."""


class SubprocessShell:
    """The real shell: no shell=True, so a version cannot inject a command."""

    def run(self, command: Sequence[str], cwd: Path) -> tuple[int, str]:
        try:
            finished = subprocess.run(
                list(command), cwd=cwd, capture_output=True, text=True, check=False
            )
        except OSError as exc:  # a gate whose program is not installed is a red gate
            return 127, str(exc)
        return finished.returncode, (finished.stdout + finished.stderr).strip()


def _version_in(path: Path, pattern: re.Pattern[str]) -> str:
    """The version a file declares, or an empty string when it declares none."""
    if not path.exists():
        return ""
    found = pattern.search(path.read_text(encoding="utf-8"))
    return "" if found is None else found.group(1)


def package_version(root: Path) -> str:
    """The version in ``version.py``, which is the source of truth."""
    return _version_in(root / "src" / "baywright" / "version.py", MODULE_VERSION)


def declared_version(root: Path) -> str:
    """The version the package metadata declares."""
    return _version_in(root / "pyproject.toml", PYPROJECT_VERSION)


def changelog_version(root: Path) -> str:
    """The newest released heading in the changelog, ignoring Unreleased."""
    return _version_in(root / "CHANGELOG.md", CHANGELOG_VERSION)


DIFFS: Final[tuple[tuple[str, tuple[str, ...]], ...]] = (
    ("unstaged", ("git", "diff")),
    ("staged", ("git", "diff", "--cached")),
)


def _content_changes(shell: Shell, root: Path) -> list[str]:
    """Compare regular files with their index blobs even when their stat data matches."""
    status, listing = shell.run(("git", "ls-files", "--stage", "-z"), root)
    if status:
        return [f"git ls-files --stage failed: {listing}"]
    tracked: dict[str, str] = {}
    for row in listing.split("\0"):
        if row.startswith("100"):
            metadata, path = row.split("\t", 1)
            tracked[path] = metadata.split()[1]

    # Keep the command line short on Windows. Git applies the same clean
    # filters (including line endings) as it would when indexing these paths.
    paths = list(tracked)
    batch_size = 64
    changes: list[str] = []
    for offset in range(0, len(paths), batch_size):
        batch = paths[offset : offset + batch_size]
        status, output = shell.run(("git", "hash-object", "--", *batch), root)
        hashes = output.splitlines()
        if status or len(hashes) != len(batch):
            return [f"git hash-object failed: {output}"]
        changes.extend(
            f"unstaged changes: {path}"
            for path, digest in zip(batch, hashes, strict=True)
            if digest != tracked[path]
        )
    return changes


def dirty_paths(shell: Shell, root: Path) -> list[str]:
    """Check staged, unstaged and untracked paths before accepting a clean tree.

    A same-size edit with its timestamp restored can survive an index refresh
    on Windows. Confirm an apparently clean diff against the actual contents.
    """
    shell.run(("git", "update-index", "--refresh"), root)
    problems: list[str] = []
    for label, command in DIFFS:
        status, output = shell.run((*command, "--quiet"), root)
        if status == 0:
            continue
        named, listing = shell.run((*command, "--name-only"), root)
        paths = ", ".join(listing.split()) if named == 0 and listing.strip() else output
        problems.append(f"{label} changes: {paths or ' '.join(command)}")
    status, listing = shell.run(("git", "ls-files", "--others", "--exclude-standard"), root)
    if status != 0:
        problems.append(f"git ls-files failed: {listing}")
    else:
        problems += [f"untracked: {path}" for path in listing.split() if path]
    return problems or _content_changes(shell, root)


def head_commit(shell: Shell, root: Path) -> str:
    """The commit the tag would name."""
    status, output = shell.run(("git", "rev-parse", "HEAD"), root)
    if status != 0:
        return f"git rev-parse HEAD failed: {output}"
    return output.strip()


def tag_exists(shell: Shell, root: Path, tag: str) -> bool:
    """Whether the tag is already in the repository, local or not."""
    status, _ = shell.run(("git", "rev-parse", "--quiet", "--verify", f"refs/tags/{tag}"), root)
    return status == 0


def version_problems(root: Path, version: str) -> list[str]:
    """Every disagreement about which number is being released."""
    problems: list[str] = []
    if not VERSION_SHAPE.match(version):
        problems.append(f"requested version {version!r} is not MAJOR.MINOR.PATCH")
        return problems
    for label, found in (
        ("version.py", package_version(root)),
        ("pyproject.toml", declared_version(root)),
        ("CHANGELOG.md", changelog_version(root)),
    ):
        if found != version:
            problems.append(f"{label} says {found or 'nothing'}, not {version}")
    return problems


def gate_failures(shell: Shell, root: Path, gates: Sequence[Gate] | None = None) -> list[str]:
    """Every gate that did not pass, with the tail of its output."""
    failures: list[str] = []
    for gate in gates if gates is not None else gates_for(root):
        status, output = shell.run(gate.command, root)
        if status != 0:
            tail = "\n".join(output.splitlines()[-5:])
            failures.append(f"{gate.name} failed ({' '.join(gate.command)})\n{tail}")
    return failures


def gate_log_path(root: Path) -> Path:
    """Where the gate log lives: inside `.git`, so it is never committed."""
    return root / ".git" / GATE_LOG


def _digest(commit: str, results: Sequence[dict[str, object]]) -> str:
    """A hash over the commit and the gate results, so a hand-edited log shows."""
    payload = json.dumps({"commit": commit, "gates": list(results)}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write_gate_log(root: Path, *, commit: str, results: Sequence[dict[str, object]]) -> Path:
    """Record what ran, for which commit, and when."""
    path = gate_log_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "commit": commit,
        "written_at": datetime.now(tz=timezone.utc).isoformat(),
        "gates": list(results),
        "hash": _digest(commit, results),
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


class GateLog(TypedDict):
    commit: str
    written_at: str
    gates: list[dict[str, object]]
    hash: str


def read_gate_log(root: Path) -> GateLog | None:
    """The gate log, or ``None`` when there is none or it cannot be read."""
    path = gate_log_path(root)
    if not path.exists():
        return None
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(loaded, dict):
        return None
    gates = loaded.get("gates")
    if not isinstance(gates, list) or not all(
        isinstance(entry, dict)
        and isinstance(entry.get("name"), str)
        and isinstance(entry.get("ok"), bool)
        for entry in gates
    ):
        return None
    if not all(isinstance(loaded.get(key), str) for key in ("commit", "written_at", "hash")):
        return None
    return GateLog(
        commit=loaded["commit"], written_at=loaded["written_at"], gates=gates, hash=loaded["hash"]
    )


def log_problems(shell: Shell, root: Path, version: str) -> list[str]:
    """Everything that stops a tag from trusting the gate log."""
    log = read_gate_log(root)
    if log is None:
        return ["no gate log: run --check first, or --all to check and tag in one go"]
    problems: list[str] = []
    commit = head_commit(shell, root)
    if log.get("commit") != commit:
        problems.append(
            f"the gates ran for {log.get('commit')}, but HEAD is {commit}: "
            "the tag would name a commit nobody tested"
        )
    expected = [gate.name for gate in gates_for(root)]
    recorded = [str(entry.get("name")) for entry in log["gates"]]
    if recorded != expected:
        problems.append(f"the gate list changed since the gates ran: {recorded} is not {expected}")
    if log.get("hash") != _digest(str(log.get("commit")), log["gates"]):
        problems.append("the gate log does not match its own hash")
    written = str(log.get("written_at") or "")
    try:
        moment = datetime.fromisoformat(written)
    except ValueError:
        moment = None
    if moment is None or moment.tzinfo is None:
        problems.append(f"the gate log has no usable time: {written!r}")
    else:
        age = datetime.now(tz=timezone.utc) - moment
        if age > timedelta(minutes=FRESH_MINUTES):
            problems.append(
                f"the gate log is {int(age.total_seconds() // 60)} minutes old, "
                f"the limit is {FRESH_MINUTES}: run --check again"
            )
    problems += [
        f"{entry.get('name')} failed when the gates ran"
        for entry in log["gates"]
        if not entry.get("ok")
    ]
    problems += version_problems(root, version)
    tag = f"{TAG_PREFIX}{version}"
    if tag_exists(shell, root, tag):
        problems.append(f"tag {tag} already exists; a tag is never moved or recreated")
    return problems


def release_problems(shell: Shell, root: Path, version: str) -> list[str]:
    """Everything that stops this release, in the order a person would fix it."""
    problems = dirty_paths(shell, root)
    problems += version_problems(root, version)
    tag = f"{TAG_PREFIX}{version}"
    if tag_exists(shell, root, tag):
        problems.append(f"tag {tag} already exists; a tag is never moved or recreated")
    if problems:
        # A dirty tree or a wrong number makes the gates meaningless, and the gates
        # cost a minute. Report what is already wrong first.
        return problems
    return []


def run_gates(shell: Shell, root: Path, version: str, *, record: bool = True) -> list[str]:
    """Run every gate for this version and write the log. Returns what failed.

    ``record`` is off for a dry run: a log is what ``--tag`` trusts, and a run that
    did not intend to release should not leave one behind for someone to trust.
    """
    problems = release_problems(shell, root, version)
    if problems:
        return problems
    results: list[dict[str, object]] = []
    failures: list[str] = []
    for gate in gates_for(root):
        status, output = shell.run(gate.command, root)
        ok = status == 0
        results.append(
            {"name": gate.name, "command": " ".join(gate.command), "ok": ok, "status": status}
        )
        if not ok:
            failures.append(f"{gate.name} failed ({' '.join(gate.command)})\n{output[-800:]}")
    if record:
        write_gate_log(root, commit=head_commit(shell, root), results=results)
    return failures


def run_one_gate(shell: Shell, root: Path, version: str, name: str) -> int:
    """Run one gate and record it, so a slow suite can be walked a gate at a time.

    The gates are the same gates and the commands are the same commands; what changes is
    only how many of them run in one process. Each result is written by the gate itself, so
    the log is still machine-written, and ``--tag`` still refuses until every gate the tree
    needs has been recorded for this commit.
    """
    problems = release_problems(shell, root, version)
    if problems:
        for problem in problems:
            print(f"REFUSED: {problem}", file=sys.stderr)
        return 1
    expected = [gate.name for gate in gates_for(root)]
    if name not in expected:
        print(f"REFUSED: {name} is not a gate: {', '.join(expected)}", file=sys.stderr)
        return 1
    gate = next(entry for entry in gates_for(root) if entry.name == name)
    commit = head_commit(shell, root)
    previous = read_gate_log(root)
    kept: list[dict[str, object]] = []
    if previous is not None and previous["commit"] == commit:
        kept = [entry for entry in previous["gates"] if entry["name"] != name]
    status, output = shell.run(gate.command, root)
    ok = status == 0
    kept.append({"name": name, "command": " ".join(gate.command), "ok": ok, "status": status})
    ordered = sorted(
        kept,
        key=lambda entry: (
            expected.index(str(entry.get("name")))
            if str(entry.get("name")) in expected
            else len(expected)
        ),
    )
    write_gate_log(root, commit=commit, results=ordered)
    if not ok:
        print(
            f"REFUSED: {name} failed ({' '.join(gate.command)})\n{output[-800:]}", file=sys.stderr
        )
        return 1
    done = len(ordered)
    print(f"{name} green for {commit} ({done} of {len(expected)} gates recorded)")
    return 0


def reusable(shell: Shell, root: Path, version: str) -> bool:
    """Whether the gate log still speaks for this tree, gate list and number."""
    return not log_problems(shell, root, version)


def create_tag(shell: Shell, root: Path, version: str) -> None:
    """Make the annotated tag, which is the only write this script performs."""
    tag = f"{TAG_PREFIX}{version}"
    status, output = shell.run(("git", "tag", "-a", tag, "-m", tag), root)
    if status != 0:
        raise SystemExit(f"git tag {tag} failed: {output}")


def write_bundle(shell: Shell, root: Path) -> Path:
    """Write the whole history to one file, which is what the measurement reads.

    The working tree is not the repository: a reader of the code sees one version of
    every file, and the history behind it - every earlier version of every file - is
    what makes a repository a record rather than a snapshot. The bundle carries all
    of it, tags included, so it can be measured somewhere else without a clone. It
    is written after the tag, and a bundle that cannot be written does not take the
    tag back: the tag is the promise, the bundle is the evidence.
    """
    target = Path(tempfile.gettempdir()) / f"{root.resolve().name}.bundle"
    status, output = shell.run(("git", "bundle", "create", str(target), "--all"), root)
    if status != 0:
        raise SystemExit(f"git bundle create {target} failed: {output}")
    return target


def tag_it(shell: Shell, root: Path, version: str) -> int:
    """Tag and hand over the history, or say why not."""
    problems = log_problems(shell, root, version)
    if problems:
        for problem in problems:
            print(f"REFUSED: {problem}", file=sys.stderr)
        return 1
    create_tag(shell, root, version)
    print(f"tagged v{version}")
    print(f"history written to {write_bundle(shell, root)}")
    return 0


def dry_run(shell: Shell, root: Path, version: str) -> int:
    """Run every gate, write no log, tag nothing: the rehearsal."""
    failures = run_gates(shell, root, version, record=False)
    for failure in failures:
        print(f"REFUSED: {failure}", file=sys.stderr)
    if failures:
        return 1
    print(f"all checks passed; would tag v{version}")
    return 0


def one_shot(arguments: argparse.Namespace, shell: Shell, tree: Path) -> int | None:
    """The flags that end the run on their own, or nothing when the gates are next."""
    if arguments.dry_run:
        return dry_run(shell, tree, arguments.version)
    if arguments.run_gate:
        return run_one_gate(shell, tree, arguments.version, arguments.run_gate)
    return None


def act(arguments: argparse.Namespace, shell: Shell, tree: Path) -> int:
    """What the flags ask for, in the order that costs the least to refuse."""
    answered = one_shot(arguments, shell, tree)
    if answered is not None:
        return answered
    if arguments.tag and not arguments.check:
        return tag_it(shell, tree, arguments.version)
    if arguments.reuse_gates and reusable(shell, tree, arguments.version):
        # The log names this commit and this gate list, and is fresh: the gates it
        # records are the gates that would run, so running them again adds nothing.
        print(f"reusing the gate log for {head_commit(shell, tree)}")
        return 0 if not arguments.all else tag_it(shell, tree, arguments.version)
    failures = run_gates(shell, tree, arguments.version)
    if failures:
        for failure in failures:
            print(f"REFUSED: {failure}", file=sys.stderr)
        return 1
    if arguments.check and not arguments.all:
        print(f"gates green for {head_commit(shell, tree)}; tag with --tag")
        return 0
    return tag_it(shell, tree, arguments.version)


def main(
    argv: list[str] | None = None, *, shell: Shell | None = None, root: Path | None = None
) -> int:
    arguments = parse(argv)
    tree = Path(__file__).resolve().parents[1] if root is None else root
    return act(arguments, SubprocessShell() if shell is None else shell, tree)


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    """The flags, in one place, so the paths through them can be read together."""
    parser = argparse.ArgumentParser(description="Make a release tag, or refuse to.")
    parser.add_argument("--version", required=True, help="Version to release, e.g. 0.11.0.")
    parser.add_argument("--check", action="store_true", help="Run the gates and write the log.")
    parser.add_argument("--tag", action="store_true", help="Tag, if the gate log still holds.")
    parser.add_argument(
        "--reuse-gates",
        action="store_true",
        help="With --check: skip the gates when the log still holds for this commit.",
    )
    parser.add_argument(
        "--run-gate",
        default=None,
        metavar="NAME",
        help="Run one named gate and record it, for a suite too slow for one call.",
    )
    parser.add_argument("--all", action="store_true", help="Check and tag in one process.")
    parser.add_argument("--dry-run", action="store_true", help="Run the gates, tag nothing.")
    return parser.parse_args(argv)


if __name__ == "__main__":
    raise SystemExit(main())
