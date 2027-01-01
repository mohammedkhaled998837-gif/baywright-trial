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

The CI workflow runs on pull requests and pushes to `main`. See Gates below
for the blocking checks. Duplication is reported with `continue-on-error: true`.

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

The local release script `scripts/release.py` runs three test shards with combined
coverage of at least 96%, Ruff lint and format checks, strict mypy on `src`,
Ruff security rules on `src` and commit subject checks.

The CI quality job checks lint, format, commit subjects and strict mypy
over `src`, `tests` and `scripts`. Duplication is monitored only. Its
ceilings are 2% in shipped code, two repeated blocks and two near-duplicate
pairs involving shipped code. See `release.MONITORED_ONLY` and `tests/test_gates.py`.

The CI test matrix runs Python 3.10 through 3.12 on Ubuntu and macOS with
96% coverage, a runtime dependency audit and security lint. Separate Ubuntu
jobs run the suite with the same floor in a clean Python 3.12 virtual
environment with the dev and telemetry extras, and build and smoke-test the
container with version, init and health. The audit, fresh install and
container checks run outside the local tag script.

## Dependencies

The CI dependency audit uses `scripts/audit_runtime.py` and `pip-audit`
on the exported runtime set. It needs network access.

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
make release-dry VERSION=0.11.0   # local gates, no tag, no log left behind
make check VERSION=0.11.0         # local gates, and the gate log in .git
make release VERSION=0.11.0       # the tag, if that log still holds
```

The log records the commit, gate list and results. `make release` rejects a
changed commit or gate list, a mismatched hash, a failed check or a log
older than thirty minutes. `make release-all` checks and tags in one process.
The script requires a clean tree, matching versions in the package, metadata
and changelog, and an unused tag. After making the annotated tag, the script
writes a history bundle in the temporary directory. A bundle failure leaves
the tag in place. Keep existing tags and fix forward.

A push of a `v*` tag triggers the release workflow. It checks the tag against
the package version, runs the suite with a 96% coverage floor, builds the
distributions and uploads them as a workflow artifact. After verification it
builds the container locally and checks version, init, health and metrics
export. The workflow has no registry push or package publication step.
