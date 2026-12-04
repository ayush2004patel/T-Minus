# Countdown stages

| Stage | Question answered | Inputs | Output |
|---|---|---|---|
| T-30 `scan` | Which known source-code and packaging risks exist for the target? | app path, `--target` | Findings by rule and report format |
| T-14 `data` | Is the data safe for the target's patches and removals? | read-only DB | Invalid rows, row counts at risk, clashing custom fields |
| T-7 `trial` | Does migrate really succeed? | restored copy on a v16 bench | Classified log findings, per-run diff, "clean twice" counter |
| T-3 `diff` | Does the site behave the same? | v15 + v16 snapshots | Permission matrix diff, report-number diff, list-order diff, smoke results |
| T-1 `rehearse` | How long will cutover take, and can we roll back? | fresh backup | Timed steps, rollback checklist |
| T-0 `cutover` | Go / no-go | all previous results | Checklist with named owner, window, rollback trigger |

## Gate rules
- T-7 passes only when migrate is clean **twice in a row** on a fresh restore, with the whole log read.
- T-3 smoke tests run as a non-Administrator user (Administrator bypasses permissions).
- T-1 requires a dry run on a backup taken after the last data fix.
- T-0 requires: window, named decision maker, failure definition, post-cutover data-loss statement.

## T-30 checks
Static source and packaging checks: Python, JavaScript, Jinja print formats, hooks, SQL text,
removed fields and DocTypes, and app packaging. Site data, saved code, customisations, live
environment checks and migration execution belong to later stages.

## T-14 checks
- Available now: invalid JSON in `item_tax_rate` across sales and purchase item tables; row counts for Blog Post, Newsletter, Energy Point Log, S3 Backup Settings, Dropbox Settings, and Transaction Log; static-rule checks of saved Server and Client Scripts; and Custom Fields that collide with DocType fields read from supplied v16 source folders.
- The command requires `--restored-copy`, reads connection settings from `site_config.json`, and issues only fixed `SELECT` queries through the MariaDB client.
- Planned after source verification: Repost Allowed Types, ISO country values, and holiday-list assignments.
- Whether data of removed DocTypes survives migrate is disputed between sources; treat any non-zero count as at risk until T-7 proves otherwise.

## T-7 log classification
Record the table list before and after migrate and report extracted-app tables that disappeared; grep `skipping|warning|error|traceback`; treat "Skipping fixture syncing ... ImportError" as an error even when exit code is 0; classify each hit as data, loud code, quiet code or silent behaviour; link to the rule that predicts it.

## T-3 differential
- Permission matrix: per role x doctype x ptype, via `has_permission`, on both versions.
- Reports: run each custom report with fixed filters, diff totals.
- Lists: record order for `get_all` call sites flagged by the sort heuristic.
- Smoke: open list/form/report of each customised doctype, save/submit one doc per daily doctype, as a normal user; check Error Log and failed scheduler jobs.
