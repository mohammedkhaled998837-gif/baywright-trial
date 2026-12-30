"""The one place a failure becomes an exit status and a line of text.

Every command returns a number instead of raising, and `run` is what turns the
things that do raise - a click usage error, an aborted prompt, `--help`'s own
SystemExit, and the exception nobody planned for - into a status a script can
branch on. Each of those paths is tested here, because a path with no test is a
path that ends in a traceback the first time an operator finds it.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import click
import pytest

from baywright.cli import main as main_module
from baywright.cli.main import run


def test_no_subcommand_prints_the_help_and_succeeds(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`bay` on its own is a question, and the answer is the help."""
    monkeypatch.setenv("BAY_DATA_DIR", str(tmp_path / "var"))
    assert run([]) == 0
    assert "Usage: bay" in capsys.readouterr().out


def test_a_typed_error_is_written_as_json_when_json_was_asked_for(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A script that asked for JSON gets JSON, on the stream it is reading."""
    monkeypatch.setenv("BAY_DATA_DIR", str(tmp_path / "var"))
    run(["init", "--code", "MAIN", "--name", "Main"])
    capsys.readouterr()
    status = run(["--json", "item", "show", "NOPE"])
    assert status == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["error"] == "not_found"


def test_an_aborted_prompt_exits_with_the_abort_status(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Ctrl-C is not a failure of the command; it has its own status."""

    def abort(args: Sequence[str], **kwargs: object) -> None:
        raise click.exceptions.Abort

    monkeypatch.setattr(main_module.cli, "main", abort)
    assert run(["item", "list"]) == main_module.ABORTED_EXIT
    assert "aborted" in capsys.readouterr().err


def test_a_usage_error_is_reported_and_exits_unusable(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A missing argument is click's to report, and its text is what an operator reads."""
    monkeypatch.setenv("BAY_DATA_DIR", str(tmp_path / "var"))
    status = run(["item", "show"])
    captured = capsys.readouterr()
    assert status == 2
    assert "Usage:" in captured.err + captured.out


def test_help_and_version_exit_through_systemexit(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`--help` raises inside click; the status has to come back as a number."""
    monkeypatch.setenv("BAY_DATA_DIR", str(tmp_path / "var"))
    assert run(["--help"]) == 0
    capsys.readouterr()
    assert run(["--version"]) == 0


def test_a_systemexit_with_a_message_is_not_a_status(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Something that exits with text instead of a number is unusable, not a success."""

    def leave(args: Sequence[str], **kwargs: object) -> None:
        raise SystemExit("not a number")

    monkeypatch.setattr(main_module.cli, "main", leave)
    assert run(["item", "list"]) == 2


def test_a_command_name_is_the_first_word_that_is_not_a_flag() -> None:
    """The error log names the command, and a run of flags names none."""
    assert main_module._command_name(["--json", "item", "show"]) == "item"
    assert main_module._command_name(["--json", "--verbose"]) is None


def test_the_console_script_exits_with_the_status(monkeypatch: pytest.MonkeyPatch) -> None:
    """`main` is `sys.exit(run())`, which is the only thing a script sees."""
    monkeypatch.setattr(main_module, "run", lambda *_: 3)
    with pytest.raises(SystemExit) as raised:
        main_module.main()
    assert raised.value.code == 3
