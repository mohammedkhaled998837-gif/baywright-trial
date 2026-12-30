"""The ``bay`` command line.

One rule shapes this module: a command returns an exit status instead of raising
one. :func:`run` is the only place that turns a typed error into output and a
status code, so every command reports failures the same way and a script can
branch on the code without parsing English.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

import click

from baywright.cli.commands import COMMANDS
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json
from baywright.config import Config
from baywright.errors import EXIT_OK, EXIT_UNUSABLE, BaywrightError
from baywright.iofiles import permit_overwrite
from baywright.logging_setup import configure_logging
from baywright.telemetry import install_error_tracking, report_failure
from baywright.version import __version__

ABORTED_EXIT: int = 130
LOG_LEVELS = ("debug", "info", "warning", "error")
LOG_FORMATS = ("text", "json")


@click.group(
    name="bay",
    context_settings={"help_option_names": ["-h", "--help"], "max_content_width": 100},
    invoke_without_command=True,
)
@click.option(
    "--data-dir",
    type=click.Path(path_type=Path, file_okay=False),
    default=None,
    help="Directory holding the database and backups. Default: $BAY_DATA_DIR or ./var",
)
@click.option(
    "--config",
    "config_path",
    type=click.Path(path_type=Path, exists=False, dir_okay=False),
    default=None,
    help="TOML configuration file to layer over the environment.",
)
@click.option("--json", "json_output", is_flag=True, help="Write the answer as one JSON document.")
@click.option("--actor", default=None, help="Name recorded on every mutation in this run.")
@click.option(
    "--force", "force", is_flag=True, help="Allow a command to replace a file that exists."
)
@click.option("--log-level", type=click.Choice(LOG_LEVELS), default=None, help="Log verbosity.")
@click.option("--log-format", type=click.Choice(LOG_FORMATS), default=None, help="Log line format.")
@click.version_option(version=__version__, prog_name="baywright")
@click.pass_context
def cli(
    ctx: click.Context,
    data_dir: Path | None,
    config_path: Path | None,
    json_output: bool,
    actor: str | None,
    force: bool,
    log_level: str | None,
    log_format: str | None,
) -> None:
    """Baywright warehouse operations."""
    config = Config.load(
        config_path=config_path,
        overrides={"data_dir": data_dir} if data_dir is not None else None,
    )
    configure_logging(
        level=log_level or config.log_level,
        fmt=log_format or config.log_format,
    )
    install_error_tracking(config.sentry_dsn, command=ctx.invoked_subcommand)
    app = AppContext(config=config, json_output=json_output, actor=actor, force=force)
    permit_overwrite(force)
    ctx.obj = app
    ctx.call_on_close(app.close)
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


for command in COMMANDS:
    cli.add_command(command)


def report_error(error: BaywrightError, *, json_output: bool) -> None:
    """Write a typed error where the caller expects it and say what to do next.

    A rejected record carries one problem per bad field. Those lines are printed
    under the summary, because an operator fixing a receipt needs to know which
    field was wrong, not only that the record was refused.
    """
    if json_output:
        emit_json(error.to_dict())
    click.echo(f"error [{error.code}]: {error.message}", err=True)
    for line in _problem_lines(error):
        click.echo(line, err=True)
    hint = error.details.get("hint")
    if isinstance(hint, str) and hint:
        click.echo(f"hint: {hint}", err=True)


def _problem_lines(error: BaywrightError) -> list[str]:
    """One readable line per field a rejected record got wrong."""
    problems = error.details.get("problems")
    if not isinstance(problems, list):
        return []
    lines: list[str] = []
    for problem in problems:
        if isinstance(problem, dict):
            field = str(problem.get("field") or "record")
            lines.append(f"  {field}: {problem.get('problem') or 'is not valid'}")
    return lines


def run(argv: Sequence[str] | None = None) -> int:
    """Run one command and return its exit status."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    wants_json = "--json" in arguments
    try:
        result = cli.main(args=arguments, prog_name="bay", standalone_mode=False)
    except click.exceptions.Abort:
        click.echo("aborted", err=True)
        return ABORTED_EXIT
    except click.ClickException as error:
        error.show()
        return EXIT_UNUSABLE
    except BaywrightError as error:
        report_error(error, json_output=wants_json)
        return error.exit_status
    except SystemExit as exit_request:  # raised by --help and --version
        code = exit_request.code
        return EXIT_OK if code is None else code if isinstance(code, int) else EXIT_UNUSABLE
    except Exception as error:  # noqa: BLE001 - the point is to catch what nothing planned for
        record = report_failure(error, command=_command_name(arguments))
        click.echo(f"error [internal]: {type(error).__name__}: {error}", err=True)
        click.echo(f"the failure was written to {record.path}", err=True)
        return EXIT_UNUSABLE
    return result if isinstance(result, int) else EXIT_OK


def _command_name(arguments: Sequence[str]) -> str | None:
    """The subcommand an argument list names, for the error log and the report."""
    for argument in arguments:
        if not argument.startswith("-"):
            return argument
    return None


def main() -> None:
    """Console-script entry point."""
    sys.exit(run())
