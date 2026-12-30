# The release path: `make release VERSION=0.11.0` is the only way to make a tag.
# Every check the tag promises lives in scripts/release.py, so it can be run and
# tested without remembering five commands.
#
# The gates take longer than one call is allowed to run, so they are split: `check`
# runs them and writes a log in `.git`, `release` tags if that log still names this
# commit and this gate list. `release-all` does both in one process.

VERSION ?= $(shell sed -n 's/^__version__: Final = "\(.*\)"/\1/p' src/baywright/version.py)

.PHONY: help check release release-all release-dry

help:
	@echo "make check                  run every gate and write the gate log"
	@echo "make release VERSION=x.y.z  tag, if the gate log still holds"
	@echo "make release-all VERSION=x.y.z  check and tag in one process"
	@echo "make release-dry VERSION=x.y.z  check everything, tag nothing"

check:
	uv run python scripts/release.py --version "$(VERSION)" --check

release:
	@test -n "$(VERSION)" || { echo "usage: make release VERSION=x.y.z"; exit 2; }
	uv run python scripts/release.py --version "$(VERSION)" --tag

release-all:
	@test -n "$(VERSION)" || { echo "usage: make release-all VERSION=x.y.z"; exit 2; }
	uv run python scripts/release.py --version "$(VERSION)" --all

release-dry:
	@test -n "$(VERSION)" || { echo "usage: make release-dry VERSION=x.y.z"; exit 2; }
	uv run python scripts/release.py --version "$(VERSION)" --dry-run
