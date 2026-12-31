# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

@AGENTS.md

## Commands

```bash
python3 -m venv .venv && . .venv/bin/activate && python -m pip install -e ".[dev]"   # setup (Python >= 3.12)

# CI runs exactly these four
ruff check .
ruff format --check .
mypy                      # strict; covers src and tests
pytest

pytest tests/test_call_matcher.py             # one file
pytest tests/test_cli.py -k json              # by name

tminus scan <app-or-file> --target v16 --fail-on never     # T-30 static scan
tminus env <bench> --target v16                            # T-30 environment check
tminus data <site> --target v16 --restored-copy --target-app <v16-source>   # T-14, restored copies only
```

`--format html` and `--format pdf` save to Downloads and open a viewer; pass `--no-open` and `--output` when running them from a script or agent.

## Architecture

T-MINUS is a read-only CLI that finds Frappe/ERPNext v15 → v16 upgrade risks in custom apps. Work is organised by countdown stage (T-30 static scan, T-14 site data; T-7 to T-0 are not built). One YAML file is one breaking change; the engine is generic.

**Rule → finding flow.** `engine/loader.py` validates YAML into the pydantic models in `engine/models.py`. `Rule.match` is a union discriminated on `type`, and that `type` decides which code handles the rule:

- `import_path`, `call`, `doctype_field`, `doctype_name`, `query_syntax`: per-file matchers registered in `MATCHERS` (`engine/matchers/__init__.py`), run by `scanners/python_ast.py`. They receive a `FileContext` (`engine/context.py`) holding the parsed tree, import aliases, guarded ranges and DocType/field references. Add shared facts there instead of re-walking the tree in a matcher.
- `hook_function`, `hook_class`, `hook_defined`: `scanners/hooks.py`, which resolves dotted paths from `hooks.py` to other files in the app.
- `package`: `scanners/packaging.py`.
- `data_check`: `engine/data_check.py`, only under `tminus data`.

A type missing from `MATCHERS` is silently ignored by the per-file pass, by design. A new match type therefore needs a model added to the `Match` union, a handler wired in one of these places, and a row in `docs/rule-schema.md`.

**One field rule covers many languages.** `doctype_field` and `doctype_name` rules also apply to SQL text, JavaScript, Jinja print formats and hook parameters. The `*_refs.py` modules extract references from each language into `FieldRef`s, and `ref_rules.py` applies the rules to the non-Python ones. Improve detection in the extractor, not in the rule.

**Scan passes.** `engine/runner.py` runs Python files, hooks, JavaScript (tree-sitter), print formats, then packaging. Anything that could not be checked goes into `ScanResult.skipped` and must be reported, never dropped. A file that should have been checked but could not be is also in `ScanResult.incomplete`, which affects the exit code; known analysis limits are in `skipped` only. Find files with `paths.find_files`, not `rglob`, and check `is_regular_file` before opening them.

**T-14 data checks.** `SiteDatabase` shells out to the `mariadb`/`mysql` client, rejects queries that do not start with `SELECT` (a prefix check, so keep queries fixed and read-only), and passes credentials through a temporary mode-600 file, never as arguments. Tests use the `Database` protocol with a fake. Saved Server/Client Scripts are run back through the T-30 scanners. Custom Field collisions are skipped, with a note, unless `--target-app` is given.

**Stable contracts.** Exit codes: 0 clean, 1 findings at or above `--fail-on`, 2 usage error, 3 could not run, incomplete or nothing checked, which wins over 1 (`--fail-on never` only turns 1 into 0). An incomplete scan never writes a baseline. Baseline fingerprints are (rule id, relative file, snippet, detail), so changing a rule's id or a matcher's `detail` text invalidates users' saved baselines.

## Adding a rule

The file name must equal the rule `id`, and the folder must equal `target`. See `docs/rule-schema.md` for keys and match types.

- T-30 rules: trigger the rule in `tests/fixtures/violations.py` or a `*_bad` fixture app, and put the correct form in `clean.py` or a `*_clean` app. A new fixture folder must also be added to the lists in `tests/test_rule_coverage.py`.
- T-14 rules: `test_rule_coverage.py` checks only their references; violation and clean coverage is enforced in `tests/test_data_check.py`.
- Fixtures contain deliberately broken code and are excluded from ruff and mypy; do not "fix" them.

## Docs and releases

- `docs/DEVLOG.md` is newest first; `docs/DECISIONS.md` is a table, appended at the bottom.
- The version lives in both `pyproject.toml` and `src/tminus/__init__.py`.
- Pushing a `v*` tag publishes to PyPI and creates a GitHub release. Never push one unless asked.
