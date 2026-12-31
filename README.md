# T-MINUS

> Count down to a clean Frappe/ERPNext upgrade.

[![PyPI version](https://img.shields.io/pypi/v/tminus.svg)](https://pypi.org/project/tminus/)
[![Python](https://img.shields.io/pypi/pyversions/tminus.svg)](https://pypi.org/project/tminus/)
[![License](https://img.shields.io/github/license/ayush2004patel/T-Minus.svg)](LICENSE)
[![CI](https://github.com/ayush2004patel/T-Minus/actions/workflows/ci.yml/badge.svg)](https://github.com/ayush2004patel/T-Minus/actions/workflows/ci.yml)

T-MINUS is a read-only Python CLI that identifies known compatibility risks before upgrading a
Frappe/ERPNext custom app from **v15 to v16**. `tminus scan` statically checks source code
and app packaging without connecting to a site. `tminus data` runs `SELECT`-only checks on a site
database, and only after you confirm it is a restored copy; never point it at production. T-MINUS
never changes or migrates a site.

[PyPI](https://pypi.org/project/tminus/) ·
[GitHub repository](https://github.com/ayush2004patel/T-Minus) ·
[Issues](https://github.com/ayush2004patel/T-Minus/issues) ·
[Releases](https://github.com/ayush2004patel/T-Minus/releases) ·
[Documentation](docs/roadmap.md)

## Why T-MINUS?

Major Frappe/ERPNext upgrades can break custom apps in several ways: removed APIs can fail during
migration, a changed field can fail only when a user opens a form, and a behavior change can run
without an error at all. T-MINUS gives developers an early, evidence-based checklist so they can
fix known risks before beginning a migration rehearsal.

A clean T-MINUS report means **no known problems were found by its current rules**. It does not
guarantee that an upgrade is safe; a restored-site rehearsal is still required.

## Features

- Read-only static analysis of Python, JavaScript, print-format templates, hooks, SQL text, and
  app packaging.
- Rule-driven checks with a source reference, a violating fixture, and a clean fixture for every
  rule.
- Environment comparison for Python, Node, MariaDB, and Redis.
- Read-only T-14 site-data checks on an explicitly restored v15 database.
- Professional PDF and searchable, offline HTML reports, plus terminal text, JSON, and SARIF.
- Incomplete scans are never reported as clean: unreadable or malformed files do not stop the scan,
  are listed in every report, and make the command exit `3`.
- Baselines to focus on newly introduced findings, and suppressions for reviewed exceptions.
- CI-friendly exit codes and SARIF output for code-scanning tools.

## Installation

T-MINUS requires Python 3.12 or newer.

```bash
python3 -m pip install tminus
```

Check the installation:

```bash
tminus --version
tminus --help
```

## Quick Start

Scan a custom app for v16 compatibility risks:

```bash
tminus scan /path/to/your_app --target v16
```

Generate a shareable PDF report:

```bash
tminus scan /path/to/your_app --target v16 --format pdf --fail-on never
```

HTML, PDF, and SARIF reports are saved by default in Downloads as
`<app>-tminus-<target>-report.<format>`. HTML and PDF reports open automatically; use
`--no-open` when running in a script or CI environment.

## Typical Upgrade Workflow

1. Create a fresh v16 bench and restore a **copy** of the v15 production backup. Never test an
   upgrade on production.
2. Check the new bench environment:

   ```bash
   tminus env /path/to/v16-bench --target v16
   ```

3. Scan each custom app:

   ```bash
   tminus scan /path/to/custom_app --target v16 --format pdf --fail-on never
   ```

4. Check the restored site's known data risks. This command uses only `SELECT` queries and
   refuses to connect until you explicitly confirm the site is a restored copy:

   ```bash
   tminus data /path/to/restored-site --target v16 --restored-copy \
     --target-app /path/to/frappe-v16 --target-app /path/to/erpnext-v16 \
     --format pdf --fail-on never
   ```

5. Review every finding, then fix only the custom app. Keep behavior unchanged where possible.
6. If a data fix is needed, apply and test it on a separate restored v15 test site. Take a fresh
   backup of that test site and use it for the next upgrade rehearsal. **Never experiment on
   production data.**
7. Run a real migration rehearsal on the restored copy and read the complete migration log.

T-MINUS helps with steps 2–4. It does not replace the remaining steps.

## Reports

HTML and PDF reports share one structure: executive summary, prioritized overview, detailed
findings, readiness checklist, and scan coverage. Each upgrade problem is explained once, with its
recommended fix, references, and every affected file, line, and code snippet. If something could not
be checked, a warning appears in the summary.

The screenshots show a scan of `acme_retail`, a made-up sample app.

**HTML**: one self-contained file that works offline, with search, severity filters, expandable
findings, and a navigation sidebar.

![HTML report executive summary for the acme_retail sample app](https://raw.githubusercontent.com/ayush2004patel/T-Minus/main/docs/images/html-report.png)

![HTML report findings filtered by a file name](https://raw.githubusercontent.com/ayush2004patel/T-Minus/main/docs/images/html-findings.png)

**PDF**: a paginated A4 document for sharing, with links from the overview to each finding.

![First two pages of the PDF report for the acme_retail sample app](https://raw.githubusercontent.com/ayush2004patel/T-Minus/main/docs/images/pdf-report.png)

**Text** (the default) prints the same findings in the terminal:

```text
ERRORS  1
These findings are likely to break on v16. Status: ACTION REQUIRED.
[1] Removed Python standard library modules — 1 location
    Rule: v16-removed-python-stdlib  |  Classification: loud  |  Stage: T-30
    Risk: Python removed this standard library module (frappe v16 requires Python 3.14). The
          import fails at import time, before Frappe even loads.
    Review: Replace it with a maintained alternative, or declare a third-party backport.
    Locations:
      custom_app/api.py:14
        code: import imp
```

Use JSON for custom automation and SARIF for code-scanning integrations. Reports contain source
code, file paths, and, for `tminus data`, record names, so review them before sharing.

## Commands and Options

### `tminus scan PATH --target v16`

Scans one app folder or source file. `--target v16` is required.

| Option | Description |
|---|---|
| `PATH` | App folder or file to scan. |
| `--target v16` | Required target framework version. |
| `--format text\|json\|html\|pdf\|sarif` | Report format. Default: `text`. |
| `--output FILE` | Save the report, in any format, to this file. An existing file is overwritten. |
| `--open / --no-open` | Open saved HTML and PDF reports or leave them closed. Default: `--open`. |
| `--color auto\|always\|never` | Control terminal colors for text reports. Default: `auto`. |
| `--fail-on error\|warning\|info\|never` | Lowest severity that exits with code 1. Default: `error`. |
| `--write-baseline FILE` | Save the current findings as a baseline and exit 0. Refused if the scan is incomplete. |
| `--baseline FILE` | Hide findings already present in a baseline or JSON report. |

Exit codes, for `scan` and `data` (the first matching row applies):

| Situation | Exit code | With `--fail-on never` |
|---|---|---|
| Invalid usage, such as an unknown target, a missing scan path, or no `--restored-copy` | `2` | `2` |
| The scan could not run, nothing was checked, or something could not be read or fully parsed | `3` | `3` |
| Complete scan, findings at or above the threshold | `1` | `0` |
| Complete scan, no findings at the threshold | `0` | `0` |

`--fail-on never` ignores findings only, so an incomplete scan still exits `3`. The report is
produced either way, and every format lists what could not be checked. Known limits of static
analysis, such as a hook table computed at run time, are listed under "Not checked" and do not make
a scan incomplete. `--write-baseline` never creates or changes a file when the scan is incomplete.

JavaScript that is only valid after Frappe has rendered its Jinja tags is checked with the tags
blanked out, and the report says how many tags were not checked. If it still does not parse, for
example because `{% if %}` and `{% else %}` hold alternative halves of one statement, the scan is
incomplete. Jinja in a saved Client Script is a syntax error, because Frappe does not render those.

Dependencies, caches and virtualenvs are not scanned, nor are minified files. Folders named
`build`, `dist` or `env` are scanned only if they hold an `__init__.py` or are inside a Python
package; build output at the repository root or under `public` is not. `*.bundle.js` source files are scanned.

### `tminus env [PATH] --target v16`

Checks the Python, Node, MariaDB, and Redis requirements for a bench. `PATH` defaults to the
current directory and `--target v16` is required. This command is informational: it exits `0` even
when a version needs an upgrade.

### `tminus data SITE --target v16 --restored-copy`

Runs T-14 read-only data checks using the database connection in `SITE/site_config.json`. It
requires the `mariadb` or `mysql` client on the machine.

`--restored-copy` is mandatory: use this command only with a restored v15 test site, never with
production credentials or a production database. It supports `--format`, `--output`,
`--open/--no-open`, and `--fail-on` in the same way as `scan`.

Safety limits to know before running it:

- T-MINUS cannot verify that the site really is a restored copy. `--restored-copy` is your
  confirmation, so check the database host and name in `site_config.json` first.
- It runs only fixed `SELECT` queries and never imports Frappe. It logs in with the site's own
  database user, which can usually write, so the read-only behavior comes from T-MINUS, not from
  database permissions.
- The login is passed through a temporary file that only your user can read, and is deleted after
  each query. A killed process can leave that file in the system temp folder.

Pass `--target-app` once for each checked-out **v16** framework app (for example Frappe,
ERPNext, and HRMS) to check Custom Fields against the target's real standard DocType fields.
Without those folders, T-MINUS skips that check rather than guessing the target schema. A folder
without DocTypes, or a DocType file in it that cannot be used, makes the result incomplete.

### Global options

| Option | Description |
|---|---|
| `--version` | Print the installed T-MINUS version. |
| `--help` | Show command help. |

## Baseline Support

Use a baseline when an app already has known upgrade findings and you want CI to report only new
ones.

Create a baseline from the current scan:

```bash
tminus scan /path/to/your_app --target v16 --write-baseline tminus-baseline.json
```

Compare later scans with that baseline:

```bash
tminus scan /path/to/your_app --target v16 --baseline tminus-baseline.json
```

Baselines identify a finding by its rule, file, snippet, and technical detail—not its line number—so
ordinary line movement does not turn an existing finding into a new one.

## SARIF and CI Integration

SARIF is a machine-readable format understood by GitHub code scanning, VS Code extensions, and
other CI tools. T-MINUS generates the file; your CI workflow is responsible for uploading it.

```bash
tminus scan /path/to/your_app --target v16 --format sarif \
  --output tminus-v16.sarif --fail-on never
```

An incomplete scan still writes the file but exits `3`, so let the upload step run after a failure
(for example `if: always()` in GitHub Actions).

The SARIF file retains the T-MINUS rule ID, severity, file and line location, suggested action,
technical context, and available rule references.

## Suppressing Findings

Suppress a reviewed finding on the relevant line when the code is intentionally compatible:

```python
import imp  # tminus: ignore[v16-removed-python-stdlib]
```

Use `// tminus: ignore[rule-id]` in JavaScript and `{# tminus: ignore[rule-id] #}` in Jinja or
print-format templates. Keep suppressions specific and review them during the upgrade.

## What T-MINUS Checks

T-MINUS has T-30 source checks and a first set of T-14 read-only data checks. Both run before a site
migration begins.

| Area | Examples |
|---|---|
| Python | Removed Python modules; changed or removed ERPNext/HRMS functions; SQL strings in `get_all` / `get_list`; `frappe.db.commit()` in `doc_events`; unsupported `get_doc(..., field=value)` calls. |
| Fields and DocTypes | Removed, renamed, or moved Frappe/ERPNext/HRMS fields; removed DocTypes; references in Python, SQL text, query-builder variables, hooks, JavaScript, and print formats. |
| Hooks | `has_permission` hooks that can return `None`; incorrect `override_doctype_class` inheritance; hooks v16 no longer reads. |
| Client code and templates | JavaScript field references such as `frm.doc.field`, `frm.set_value(...)`, and `frappe.db.get_value(...)`; Jinja field references in standard print-format files. |
| Packaging and environment | Python, Frappe, Node, and dependency compatibility declarations; Python, Node, MariaDB, and Redis bench requirements. |
| Restored-site data (T-14) | Invalid `item_tax_rate` JSON, records in selected removed/extracted DocTypes, saved Server/Client Scripts checked with existing source rules, and Custom Fields that collide with supplied v16 standard fields. |

Rules are YAML data files in [`src/tminus/rules/v16/`](src/tminus/rules/v16/). See the
[rule schema](docs/rule-schema.md) to understand how rules are defined and verified.

## Finding Classifications

T-MINUS labels findings by the kind of upgrade risk they represent:

| Classification | Meaning |
|---|---|
| **Data** | Existing site data can block a patch or become unsafe during migration. |
| **Loud code** | The issue is likely to fail visibly during import or migration. |
| **Quiet code** | The issue may fail only when a user reaches the affected feature. |
| **Silent behavior** | The code runs but its behavior can change without an error. |

## What T-MINUS Does Not Check

A clean report means “no known problems found by the current rules,” not “safe to upgrade.”

T-MINUS does not yet check:

- Repost Allowed Types, ISO country values, or holiday-list assignments. These need separately
  verified v16 data rules.
- Site-saved Print Formats and other database customisations not listed above.
- S3 Backup Settings and Dropbox Settings. They are Single DocTypes without a table of their own, so
  `tminus data` lists them as “not present” even if they are configured. Check them by hand.
- Custom Fields on DocTypes of an app you did not pass with `--target-app`. HRMS DocTypes are compared
  only if you supply v16 HRMS source, and this has not yet been validated on a real site with HRMS.
- `bench migrate`, migration-log analysis, or rehearsal timing.
- Runtime behavior differences such as permissions and report totals.
- JavaScript in shared controller classes or child-table rows in print formats.

## Development

To contribute or run T-MINUS from source:

```bash
git clone https://github.com/ayush2004patel/T-Minus.git
cd T-Minus
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"
```

Run the quality checks:

```bash
ruff check .
ruff format --check .
mypy
pytest
```

To add a rule, follow the [rule schema](docs/rule-schema.md). Every rule needs a source
reference, a violating fixture, and a clean fixture; the rule-coverage tests enforce this.

For the release process, see [releasing](docs/releasing.md).

## Roadmap

v1.1 is the current release; the later stages are planned.

| Release | Focus |
|---|---|
| v1.1 | Read-only T-14 data checks: invalid JSON, removed-DocType row counts, saved-script coverage, and Custom Field collisions against supplied v16 source. Also the redesigned reports and incomplete-scan handling. |
| v1.2 | T-7 migration runner and log analysis. |
| v1.3 | T-1 rehearsal timing and T-0 cutover checklist. |
| v2.0 | Frappe app integration, T-3 differential tests, safe codemods, and rule generation. |

See the full [roadmap](docs/roadmap.md).

## License

T-MINUS is released under the [MIT License](LICENSE).
