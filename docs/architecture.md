# Architecture

T-MINUS is a read-only Python package (`src/tminus/`). The core never imports `frappe`.

## Layout

| Path | Role |
|---|---|
| `cli/main.py` | `scan`, `env`, and read-only `data` commands; exit codes |
| `engine/models.py`, `loader.py` | rule/finding models (pydantic), YAML loading, `target.yaml` |
| `engine/runner.py` | runs the scan passes below |
| `engine/context.py`, `names.py`, `guards.py` | per-file facts: import aliases, `try/except ImportError` regions |
| `engine/matchers/` | one function per match type (`import_path`, `call`, `doctype`, `query_syntax`, ...) |
| `engine/scanners/` | app-level passes: `hooks`, `js_ast`, `print_format`, `packaging` |
| `engine/frappe_refs.py`, `sql_refs.py`, `jinja_refs.py`, `js_refs.py` | find DocType/field references in Python, SQL text, Jinja, JavaScript |
| `engine/app_packaging.py`, `versions.py`, `env_check.py` | packaging facts, version ranges, `tminus env` |
| `engine/data_check.py` | fixed SELECT queries against an explicitly restored site database (T-14), including Custom Field collisions with v16 source given by `--target-app` |
| `engine/baseline.py`, `report/` | baselines and text, JSON, HTML, PDF and SARIF reports |
| `rules/v16/*.yaml` | the rules (data) |

## Scan passes (`tminus scan`)

1. Per Python file: parse once, build the file context, run the per-file matchers.
2. `hooks.py`: hook functions/classes, removed hooks, typed hook parameters, `doc_events`.
3. JavaScript files (tree-sitter).
4. Standard print formats (JSON + Jinja template).
5. App packaging (`pyproject.toml`, `setup.py`, `requirements.txt`, `package.json`).

A file that cannot be read or fully parsed is added to `ScanResult.incomplete` and the scan goes
on. Only expected errors are caught (reading, syntax, malformed values, code nested too deeply); an
unexpected error stops the command with its traceback and exit code 3.

JavaScript that does not parse is parsed again with its Jinja tags blanked out. If that succeeds,
the tags are listed in `skipped` as a known limit; otherwise the file is incomplete. In
`--target-app` source only `doctype/<name>/<name>.json` must be a usable DocType; other JSON is
ignored, or noted if it cannot be read. Characters that XML forbids are escaped before MariaDB
output is parsed and restored afterwards, so saved scripts are checked unchanged.

Then the baseline is applied, the report is printed or saved, and the exit code is set.

## Safety

T-MINUS never modifies the scanned app or the site, and never runs the code it scans. It writes
only these files:

- **Reports** (`scan`, `data`): HTML, PDF and SARIF are saved to `~/Downloads` by default (created
  if missing); `--output` saves any format to a path you choose. An existing file at that path is
  overwritten. Text and JSON are only printed unless `--output` is given.
- **Baselines** (`scan`): only with `--write-baseline`, at the path you give.
- **Temporary credentials** (`data`): each query writes the database login to a file in the system
  temp folder, readable only by its owner, so the password never appears in process arguments. It
  is deleted when the query ends, even if the query fails; a killed process can leave it behind.

`tminus data` refuses to connect without `--restored-copy`, but cannot verify that claim. It logs
in with the site's own database user and runs only the fixed `SELECT` queries in `data_check.py`.
A guard rejects any query that does not start with `SELECT`; it is not a full SQL check, so new
queries must be reviewed as read-only.

`frappe`, `erpnext` and `hrms` themselves are skipped by the packaging and removed-hook
(`hook_defined`) rules, where their v15 files would only add noise; other rules still scan them.

## Exit codes

The first match applies: 2 usage error; 3 could not run, incomplete, or nothing was checked; 1
findings at or above `--fail-on`; 0 complete and clean. `--fail-on never` ignores findings only. An
incomplete scan never writes a baseline.

## Not built yet

Additional T-14 site-data checks, the migrate runner (T-7), rehearsal and cutover (T-1/T-0), the
Frappe app, differential tests and codemods. See `roadmap.md`.
