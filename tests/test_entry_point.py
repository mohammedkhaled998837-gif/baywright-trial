"""The console entry point is the program an operator runs, so a test runs it.

Every other test calls :func:`baywright.cli.main.run` with an argument list,
which is not the same thing as the program: the console script calls :func:`main`,
which reads `sys.argv`, exits with the status, and is the only path that sees the
interpreter's own stdout, stderr and encoding. A command that works in-process and
not from the shell is broken for the person typing it, so the main paths are
exercised here through `python -m baywright` in a subprocess, and the two entry
points are compared on the cases where their output is comparable.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from tests.conftest import ENVIRONMENT_KEYS, CliResult, run_cli

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"


def console(*arguments: str, data_dir: Path) -> subprocess.CompletedProcess[str]:
    """Run one command through the module entry point, the way an operator would."""
    environment = {key: value for key, value in os.environ.items() if key not in ENVIRONMENT_KEYS}
    environment.update(
        {
            "BAY_DATA_DIR": str(data_dir),
            "BAY_ACTOR": "tester",
            "PYTHONPATH": str(SOURCE),
            "COLUMNS": "100",
        }
    )
    return subprocess.run(  # noqa: S603 - the argument list is written by this test
        [sys.executable, "-m", "baywright", *arguments],
        capture_output=True,
        text=True,
        env=environment,
        cwd=ROOT,
        check=False,
    )


def one_day() -> tuple[str, str]:
    """A period that has ended today, so a bill may be issued for it."""
    today = datetime.now(tz=timezone.utc).date()
    return today.isoformat(), (today + timedelta(days=1)).isoformat()


def main_paths(tmp_path: Path) -> list[tuple[str, ...]]:
    """One command for every path an operator takes through the warehouse."""
    start, end = one_day()
    backup_dir = tmp_path / "backups"
    metrics = tmp_path / "metrics.prom"
    return [
        ("init", "--code", "MAIN", "--name", "Main Warehouse"),
        ("health",),
        ("migrate",),
        ("partner", "add", "--code", "SUP-1", "--name", "Northwind Supply", "--role", "supplier"),
        ("partner", "add", "--code", "CUS-1", "--name", "Harbour Traders", "--role", "customer"),
        ("item", "add", "--sku", "BOLT-M8", "--name", "Hex bolt M8", "--uom", "each"),
        ("item", "show", "BOLT-M8"),
        (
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
            "500",
        ),
        (
            "location",
            "add",
            "--code",
            "STAGE-1",
            "--aisle",
            "0",
            "--bay",
            "0",
            "--level",
            "0",
            "--capacity",
            "500",
            "--kind",
            "staging",
        ),
        ("receipt", "add", "--number", "DN-1001", "--supplier", "SUP-1", "--customer", "CUS-1"),
        ("receipt", "add-line", "DN-1001", "--item", "BOLT-M8", "--quantity", "240"),
        ("receipt", "post", "DN-1001"),
        ("putaway", "suggest", "--item", "BOLT-M8", "--quantity", "240"),
        ("putaway", "place", "--item", "BOLT-M8", "--quantity", "240"),
        ("stock", "on-hand", "--item", "BOLT-M8"),
        ("order", "add", "--number", "SO-1001", "--customer", "CUS-1"),
        ("order", "add-line", "SO-1001", "--item", "BOLT-M8", "--quantity", "40"),
        ("order", "open", "SO-1001"),
        ("allocate", "SO-1001"),
        ("wave", "plan", "--order", "SO-1001"),
        ("pick", "SO-1001"),
        ("pack", "SO-1001"),
        ("ship", "SO-1001"),
        ("count", "open", "--number", "CNT-1", "--location", "A-01-01"),
        ("count", "record", "CNT-1", "--item", "BOLT-M8", "--counted", "199"),
        ("count", "post", "CNT-1"),
        ("billing", "rate", "set", "--kind", "pick", "--rate", "0.05", "--from", start),
        ("billing", "run", "--from", start, "--to", end),
        ("billing", "show"),
        ("handling", "rate", "set", "--kind", "receipt", "--rate", "0.25", "--from", start),
        ("handling", "run", "--from", start, "--to", end),
        (
            "invoice",
            "issue",
            "--number",
            "INV-1",
            "--customer",
            "CUS-1",
            "--from",
            start,
            "--to",
            end,
        ),
        ("invoice", "list"),
        ("report", "fill-rate", "--from", start, "--to", end),
        ("report", "occupancy"),
        ("export", "items"),
        ("backup", "--out", str(backup_dir)),
        ("metrics", "export", "--path", str(metrics)),
    ]


def test_every_main_path_runs_through_the_console_script(tmp_path: Path) -> None:
    """A command that only works in-process is a command the operator cannot run."""
    data = tmp_path / "var"
    for arguments in main_paths(tmp_path):
        result = console(*arguments, data_dir=data)
        assert result.returncode == 0, (
            f"bay {' '.join(arguments)} exited {result.returncode}\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
    balance = console("stock", "on-hand", "--item", "BOLT-M8", data_dir=data)
    assert "BOLT-M8" in balance.stdout
    # 240 received, 40 shipped, then the count posted 199 on the shelf.
    assert "199" in balance.stdout, balance.stdout
    backups = list((tmp_path / "backups").glob("*.sqlite3"))
    assert backups, "backup wrote no database copy"
    assert (tmp_path / "metrics.prom").exists()


def test_the_console_and_the_in_process_entry_point_agree(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`main` reads argv and exits; `run` takes a list and returns. Same program."""
    data = tmp_path / "var"
    assert (
        console("init", "--code", "MAIN", "--name", "Main Warehouse", data_dir=data).returncode == 0
    )
    cases = [
        ("--version",),
        ("--help",),
        ("item", "add"),
        ("item", "show", "NOPE"),
        ("report", "fill-rate", "--from", "2026-01-01", "--to", "2026-01-02"),
    ]
    # Both sides see the same terminal width, or --help wraps differently.
    monkeypatch.setenv("COLUMNS", "100")
    for arguments in cases:
        through_console = console(*arguments, data_dir=data)
        in_process: CliResult = run_cli(
            arguments, env=None, data_dir=data, monkeypatch=monkeypatch, capsys=capsys
        )
        assert through_console.returncode == in_process.exit_code, (
            f"bay {' '.join(arguments)}: console exited {through_console.returncode}, "
            f"run() returned {in_process.exit_code}"
        )
        assert through_console.stdout == in_process.stdout, (
            f"bay {' '.join(arguments)} printed different text through the two entry points"
        )


def test_the_module_entry_point_returns_the_command_status(tmp_path: Path) -> None:
    """A failed command has to leave the process with a failure, not with 0."""
    data = tmp_path / "var"
    assert (
        console("init", "--code", "MAIN", "--name", "Main Warehouse", data_dir=data).returncode == 0
    )
    assert console("health", data_dir=data).returncode == 0
    for failing in (
        ("item", "show", "NOPE"),
        ("no-such-command",),
        ("--json", "item", "show", "NOPE"),
    ):
        result = console(*failing, data_dir=data)
        assert result.returncode == 2, (
            f"bay {' '.join(failing)} exited {result.returncode}, expected 2\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )


def test_the_installed_script_returns_the_same_status(tmp_path: Path) -> None:
    """The script on PATH is the other way in, and it must not differ either."""
    # The installed script is the usual way in; where the package is not installed
    # the same entry point is called directly, so this never has to skip.
    script = Path(sys.executable).parent / "bay"
    launcher = (
        [str(script)]
        if script.exists()
        else [sys.executable, "-c", "from baywright.cli.main import main; main()"]
    )
    data = tmp_path / "var"
    assert (
        console("init", "--code", "MAIN", "--name", "Main Warehouse", data_dir=data).returncode == 0
    )
    environment = {
        key: value for key, value in os.environ.items() if key not in ENVIRONMENT_KEYS
    } | {"BAY_DATA_DIR": str(data), "BAY_ACTOR": "tester", "PYTHONPATH": str(SOURCE)}
    for arguments, expected in ((("health",), 0), (("item", "show", "NOPE"), 2)):
        result = subprocess.run(  # noqa: S603 - the script and flags are this test's
            [*launcher, *arguments],
            capture_output=True,
            text=True,
            env=environment,
            cwd=ROOT,
            check=False,
        )
        assert result.returncode == expected, (
            f"bay {' '.join(arguments)} through the installed script exited "
            f"{result.returncode}, expected {expected}"
        )


def test_a_broken_warehouse_fails_the_container_healthcheck(tmp_path: Path) -> None:
    """The Dockerfile healthcheck is `bay health`, so it has to fail loudly."""
    empty = tmp_path / "nothing-here"
    empty.mkdir()
    result = console("health", data_dir=empty)
    assert result.returncode != 0
    assert "status: unusable" in result.stdout


def test_the_json_flag_reaches_the_console_unchanged(tmp_path: Path) -> None:
    """`--json` is detected from argv, so it must survive the real entry point."""
    data = tmp_path / "var"
    assert (
        console("init", "--code", "MAIN", "--name", "Main Warehouse", data_dir=data).returncode == 0
    )
    result = console("--json", "item", "show", "NOPE", data_dir=data)
    assert result.returncode != 0
    assert re.search(r'"error"', result.stdout + result.stderr), result.stdout + result.stderr
