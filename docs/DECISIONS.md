# DECISIONS

Short decision records. Add new ones at the bottom. Status: accepted | superseded.

| # | Date | Decision | Why | Status |
|---|---|---|---|---|
| 1 | 2026-10-30 | Project name: T-MINUS, CLI `tminus` | Countdown maps to upgrade stages T-30..T-0 | accepted |
| 2 | 2026-10-30 | Architecture: standalone Python CLI core + thin Frappe app | CI use without a bench, plus UI and runtime checks | accepted |
| 3 | 2026-10-30 | Read-only by default; mutation only via `tminus fix --apply` | Safety; matches playbook rules | accepted (confirmed by user's approval of stage design; re-confirm if disputed) |
| 4 | 2026-10-30 | v1 scope: Frappe/ERPNext v15 -> v16 only | Engine stays version-agnostic; other frameworks are a later idea | accepted (same note as #3) |
| 5 | 2026-10-30 | Stack: Python 3.12+, typer, ast, tree-sitter, YAML + pydantic v2, pytest, ruff and mypy | See docs/tech-stack.md; database and codemod dependencies remain future-stage choices | accepted |
| 6 | 2026-10-30 | Core never imports `frappe`; live-Frappe checks live in `tminus_app` | Core must run anywhere | accepted |
| 7 | 2026-10-30 | Project history kept in repo files (DEVLOG, DECISIONS, git log) | Continuity across work sessions | accepted |
| 8 | 2026-12-31 | An incomplete scan exits 3; findings (1) take precedence; `--fail-on never` only reports; known static-analysis limits are not "incomplete" | A gate must not pass on files that were never checked, but documented limits would fail many healthy apps | superseded by 9 |
| 9 | 2026-12-31 | As 8, but incomplete (3) takes precedence over findings (1), also with `--fail-on never`; an incomplete scan never writes a baseline | Partial coverage must never look like a finished check, and a partial baseline would replace a reviewed one | accepted |
| 10 | 2026-12-31 | Jinja in JavaScript is a known limit if the code parses without the tags, otherwise incomplete | Frappe renders such files, so they are valid, but the expressions in the tags are not checked and must be listed | accepted |
