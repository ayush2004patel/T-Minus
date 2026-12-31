# Roadmap

Release pattern: ship a focused v1, then release often. Each release adds one stage or one
capability; nothing ships half-built.

## v1.0 — T-30 static scanner (released as v1.0.2)

Already built (M0–M1.7): Python, JavaScript, Jinja print formats, hooks, SQL text, removed
fields and DocTypes, app packaging checks, `tminus env`, 236 tests, rules verified against
frappe, erpnext and hrms version-15 vs version-16 source.

| Day | Completed work |
|---|---|
| 1 | `--baseline` and a summary grouped by stage and severity |
| 2 | SARIF, HTML and PDF reports — complete |
| 3 | Run on a real app (`precision_mass`); fix false positives, speed, gaps |
| 4 | Missing wiki rules, each verified against framework source |
| 5 | README quickstart, docs, CHANGELOG, LICENSE and PyPI package setup |
| 6 | Release workflow, wheel smoke test, GitHub release and PyPI publication |
| 7 | Release follow-up fixes published as `v1.0.2` |

Definition of done for v1.0: `pytest`, `ruff`, `mypy --strict` green in CI; a clean install
from the built wheel runs `tminus scan` and `tminus env`; the README states plainly what is
and is not checked.

## After v1.0

| Release | Content |
|---|---|
| v1.1 (released as v1.1.0) | T-14 read-only data checks: invalid JSON, removed-DocType row counts, saved Server/Client Script coverage, and Custom Field collisions against supplied v16 source; redesigned HTML and PDF reports; incomplete-scan handling; assignment checks follow after source verification |
| v1.2 | T-7 migrate runner and log analyzer: classify failures, clean-twice gate, table-survival comparison |
| v1.3 | T-1 rehearsal timing and T-0 cutover checklist |
| v2.0 | Thin Frappe app, T-3 differential tests (permission matrix, report numbers), `fix --apply` codemods, `rules generate` |

## Ongoing
- Keep the v16 rule set current with the Frappe wiki and releases (regenerate the frappe pins).
- `--online` checks (required apps have a version-16 branch).
- v17 rule set.
- Other frameworks: idea only.

## Open items
- Optional: follow symlinked app folders.
