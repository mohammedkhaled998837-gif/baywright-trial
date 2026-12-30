# Operations

How to run Baywright on the machine that holds the warehouse database, and how to
watch it once it is running.

## First setup

```bash
bay init --code MAIN --name "Main Warehouse" --timezone-offset-hours 2
bay health
```

`bay init` creates the data directory (`0700`), the database (`0600`), applies the
schema and writes the warehouse record. `bay health` is the check to run before
and after anything else: it exits `0` when the database, schema and warehouse
record are usable, `1` when the database is reachable but degraded, and `2` when
it cannot be used at all.

The container image declares the same check as its `HEALTHCHECK`, so Docker marks
the container unhealthy for exactly the conditions `bay health` reports.

## Backups

The backup directory lives beside the database (`<data_dir>/backups`, mode
`0700`). `bay backup` writes a consistent copy there together with the manifest
that describes it, and it is safe to run while the warehouse is in use:

```bash
bay backup                    # copy and manifest into <data_dir>/backups
bay backup-verify BACKUP_PATH # check a copy against its manifest
bay restore BACKUP_PATH --yes # put a verified copy back
```

Copying the database file with `cp` is not safe, because a write in progress can
be caught half-applied; the backup command uses SQLite's own online copy for that
reason.

## Counters for monitoring

`bay metrics export` writes one file of Prometheus counters:

```bash
BAY_METRICS_DIR=/var/lib/node_exporter/textfile bay metrics export
```

The file is written to a temporary name and renamed into place, so a scraper never
reads a half-written document. Every record type gets one gauge per status, for
example `baywright_item_total{status="active"}`.

**Who consumes it:** a monitoring agent's textfile collector. With `node_exporter`,
enable `--collector.textfile.directory=/var/lib/node_exporter/textfile` and scrape
the node as usual. Schedule the export before each scrape:

```cron
*/5 * * * * BAY_DATA_DIR=/srv/bay BAY_METRICS_DIR=/var/lib/node_exporter/textfile /usr/local/bin/bay metrics export
```

Without `BAY_METRICS_DIR` or `--path`, the same document is printed to stdout.

## Logs

Logs go to stderr, one line or one JSON object each, at the level set by
`BAY_LOG_LEVEL`. `BAY_LOG_FORMAT=json` is the setting for a log pipeline. A
command's answer goes to stdout and is never mixed with a log line.

## Crash reporting

Every failure the code did not plan for is written to `errors.log` in the data
directory, one JSON object per line: the time, the version, the command, the
exception, its traceback, and the reporting event identifier when one was sent.
The CLI prints that path when it happens, so an operator holding a failed run
knows where to look without enabling anything.

```bash
tail -n 1 /srv/bay/errors.log | jq .
bay health | grep error_log
```

**Who consumes it:** whoever is diagnosing the failure, and `bay health`, which
reports how many failures the installation has recorded.

Reporting to an endpoint is additional and off by default. Set `BAY_SENTRY_DSN`
and install the `telemetry` extra and the same failure is also sent with the
release and the command name attached; the local line is written either way, so
turning reporting on never changes what is kept on the machine. Nothing else
leaves the host.

```bash
pip install 'baywright[telemetry]'
export BAY_SENTRY_DSN=https://key@example.invalid/1
```

## Routine checks

| When | Command | Healthy result |
| --- | --- | --- |
| After deploy | `bay health` | exit `0`, `status: ok` |
| Every 5 minutes | `bay metrics export` | file mtime moves, no error |
| Weekly | `bay migrate` | `schema is already current` |
| Before an upgrade | `bay health` plus a backup | exit `0` and a new backup file |
