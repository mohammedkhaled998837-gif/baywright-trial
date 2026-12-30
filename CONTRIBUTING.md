# Contributing

## Branches

Work happens on a topic branch named after the area it touches, for example
`feature/receiving-putaway` or `fix/allocation-fefo-ties`. Topic branches merge
into `main` with `--no-ff` so the shape of the work stays visible in history.

## Commits

One commit is one self-contained change that leaves the tree green. Messages use
a conventional prefix (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`)
followed by a plain description of the change:

```
feat: allocate orders by earliest expiry first

Orders with a FEFO strategy now draw from the lot with the earliest expiry
date before falling back to receipt order. Ties break on lot code so the
allocation is reproducible.
```

Avoid WIP commits, empty commits and messages that describe the process rather
than the change. If a commit needs a second commit to be correct, squash them
before merging.

## Quality gates

Every merge must pass:

- `ruff check` and `ruff format --check`
- `mypy` in strict mode over `src`, `tests` and `scripts`
- the duplication report at or under its current ceiling
- the full test suite with the coverage floor in `pyproject.toml`

## Tests

Tests exercise the real entry point: a temporary database, the real CLI, and
assertions on exit codes and exact values. Prefer one behaviour per test with a
name that states the rule being protected.

A fix is proved by a test that fails before it and passes after it. Proving the
failure is where the trap is: the package is installed into the virtualenv in
editable mode, so it imports `src/` from this working tree. Running pytest inside
an old worktree therefore tests today's code and the "it used to fail" proof comes
back green and empty. Put the old source on the path explicitly, and read the
failure to confirm which tree it came from:

```console
$ git worktree add --detach /tmp/old <fix>^
$ git -C /tmp/old checkout <fix> -- tests/test_that_proves_it.py
$ cd /tmp/old && PYTHONPATH=/tmp/old/src ../../path/to/.venv/bin/python -m pytest \
    tests/test_that_proves_it.py -q
```

The traceback must name a file under `/tmp/old`, not this tree. A proof that
cannot show that is not a proof, and the defect is reported as unproven.

At least one test per main path runs the real entry point, `python -m baywright`
in a subprocess, rather than calling `run` with an argument list. The two are not
the same program: the module path is what a script or a container runs, and it is
the only one that decides the process exit status. A command that works
in-process and not from the shell is broken for the person typing it.

## Code style

- A rule that reads the ledger lives in `store/` beside its query; formatting
  lives in `cli/render/`, and a command never prints on its own.
- Typed errors with stable codes; never a bare `ValueError` for input a user can
  fix.
- No function-local imports, no `getattr` probing of arguments, no mutable
  defaults.
- A comment explains a decision or an invariant; it never restates the line.

## Gates

A gate is a check that can stop a tag or a build, and there are two kinds:

- **Local** gates need no network and no docker: the tests with their coverage
  floor, lint, format, strict types, the security rules, the commit names. They
  block the tag (`scripts/release.py`) *and* the build (`.github/workflows/ci.yml`)
  with the same numbers, because a build that can be red while a tag is green is a
  contradiction.
- **CI-only** gates need the network or docker: the dependency audit of the
  runtime set, and the container build and smoke test. They block the build and
  are not release gates, because the machine that makes a tag has neither. They
  are never `continue-on-error`: if they fail, that is a result to fix.

`continue-on-error` is for one thing only: a gate that is red by a recorded
decision and monitored rather than blocking. Those are listed in
`release.MONITORED_ONLY` and the reason is in the changelog. `tests/test_gates.py`
checks all of it - every local gate in both places, every CI-only gate out of the
release script, and no silent `continue-on-error`.

## Dependencies

The dependency audit is `pip-audit`, run over the runtime set the package ships
(`scripts/audit_runtime.py`, exported with `uv export --no-dev`). It is a CI-only
gate: it needs the network to ask PyPI for advisories, and a machine that makes a
tag has none. Development-only advisories with no fix on this package's Python
floor are recorded in `SECURITY.md` rather than skipped quietly.

Updating a dependency:

1. whoever needs the bump runs `uv lock --upgrade-package <name>`, or
   `uv lock --upgrade` for a full refresh;
2. the full local gate list runs (`make check`), then the pull request runs
   `pip-audit` over the runtime set in CI;
3. a bump that changes a runtime dependency also gets a line in the changelog,
   because a user installs that one;
4. `SECURITY.md` loses its row when an advisory is fixed rather than when the
   package is pinned away.

## Releases

Bump `src/baywright/version.py` and `pyproject.toml`, add the changelog entry,
commit, and then run the release script:

```bash
make release-dry VERSION=0.11.0   # every check, no tag, no log left behind
make check VERSION=0.11.0         # every check, and the gate log in .git
make release VERSION=0.11.0       # the tag, if that log still holds
```

The gates run longer than one call is allowed to, so they are split into shards and
recorded: the log names the commit it was written for, the gate list it ran, and a
hash over both. `make release` refuses a log for another commit, a log older than
thirty minutes, a gate list that has changed since, a hash that does not match, and
any gate that failed. `make release-all` runs both in one process, for a tree fast
enough to check twice.

`scripts/release.py` is the only way a tag is made. It refuses a dirty tree, a
version that disagrees between the module, the metadata and the changelog, a tag
that already exists, and any red gate: the full test suite, lint, format, strict
types and the security rules. A tag is never moved and never recreated; if one
was made on a red tree, fix forward in a commit after it and record the incident
in the changelog. The release workflow then verifies the tag against the version
before building artifacts.
