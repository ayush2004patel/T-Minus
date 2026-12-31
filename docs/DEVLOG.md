# DEVLOG

Newest first. One entry per working session or logical change. Records what changed in each session.

## 2026-12-31 — Validate T-14 on a restored v15 site
- Commit: this commit (fix: connect to Frappe v15 sites without db_user)
- Changed: engine/data_check.py, tests/test_data_check.py, README.md, CHANGELOG.md, docs/DEVLOG.md.
- Why: `tminus data` refused standard v15 sites because it required `db_user`. Frappe v15 never writes it and logs in with `db_name`, so that is now the default.
- Tests: 473 passed; ruff check, ruff format --check and mypy clean. Run on a restored v15 site confirmed by its owner: complete, 14 tables, 1 error (a Custom Field collision), exit 1; result matched separate read-only SQL.
- Open: S3 Backup Settings and Dropbox Settings are Single DocTypes without a table, so the removed-DocType check can never report them. Custom Fields on HRMS DocTypes were not compared (no v16 HRMS source available). Both limits are in the README.

## 2026-12-31 — Prepare v1.1.0 release
- Commit: this commit (chore: prepare v1.1.0 release)
- Changed: pyproject.toml, src/tminus/__init__.py, README.md, CHANGELOG.md, docs/{gap-analysis,releasing,roadmap,DEVLOG}.md.
- Why: release the T-14 data checks, scan reliability work and report redesign. README screenshots use absolute URLs so they also show on PyPI.
- Tests: 471 passed; ruff check, ruff format --check and mypy clean. Built the wheel and source archive, `twine check --strict` passed, and the wheel was tested in a fresh environment.
- Open: push the `v1.1.0` tag to publish. `tminus data` has not been recorded as run against an identified restored v15 site.

## 2026-12-31 — HTML and PDF report redesign
- Commit: this commit (feat: redesign PDF and HTML compatibility reports)
- Changed: report/{render,pdf,html_assets}.py, cli/main.py, tests/test_report_design.py, CHANGELOG.md, docs/DEVLOG.md.
- Why: make both reports readable for developers and consultants, with the same content and order. The PDF overview and action plan listed the same rules and are now one table.
- Also: `scan .` shows the folder name in HTML and PDF; reportlab is imported only for PDF. Characters the built-in PDF fonts lack are shown as `\uXXXX` in the PDF.
- Tests: 471 passed; ruff check, ruff format --check and mypy clean. Sample reports with an incomplete scan inspected in Firefox and as PDF pages; text, JSON and SARIF output on the fixtures is identical to main.

## 2026-12-31 — Batch 1 accepted, final cleanup (NB-1 to NB-5)
- Commit: this commit (fix: improve scanner reliability and incomplete scan handling)
- Changed: cli/main.py (`--write-baseline` help), tests/test_scan_reliability.py (timeout for the named-pipe test), docs/DEVLOG.md.
- Why: the acceptance review found no blocking defects; NB-4 and NB-5 are fixed here, the rest is deferred.
- Tests: 466 passed; ruff check, ruff format --check and mypy clean.
- Deferred to Batch 2, with the baseline improvements:
  - NB-1: paths that are not UTF-8 are escaped before they are made relative to the scanned folder. If the folder itself has such a name, SARIF paths are wrong and baseline entries include the folder name. Baselines saved by earlier versions do not match findings under such names, which are then reported as new.
  - NB-3: `caf\xe9.py` (raw byte) and a file literally named `caf\udce9.py` get the same baseline fingerprint.
- Deferred, not scheduled:
  - NB-2: malformed JavaScript counts as complete if the error lies between a literal `{{` and `}}` that are taken for a Jinja tag, for example `x.replace("{{", a); function ( { y.replace("}}", b);`. The report still lists the tag as not checked.

## 2026-12-31 — Batch 1 review fixes (B-1, N-1 to N-7, O-1 to O-3)
- Commit: uncommitted (branch fix/scan-reliability)
- Changed: engine/{app_packaging,data_check,jinja_refs,models,paths,pyparse,runner}.py, engine/scanners/{js_ast,packaging,print_format,python_ast}.py, cli/main.py, tests/{test_scan_reliability,test_scan_reliability_review}.py, README.md, CLAUDE.md, CHANGELOG.md, docs/{architecture,DECISIONS,DEVLOG}.md.
- Why: `--target-app` crashed on real v16 source, incomplete scans could still exit 0 or replace a baseline, one odd character could lose every result, and Jinja in JavaScript always made a scan incomplete.
- Replaces the exit codes of the entry below: incomplete now wins over findings (DECISIONS 9).
- Tests: 466 passed on Python 3.12, 3.13 and 3.14. Checked with Frappe 2ac00f5 and ERPNext 0ff50b0 (version-16) and a temporary MariaDB 10.6; findings on both apps are the same as on main.
- Open: valid Python with a BOM or a non-UTF-8 coding cookie is reported as incomplete; code using Python 3.14 syntax needs T-MINUS to run on 3.14.

## 2026-12-31 — Trustworthy scan results (audit batch 1: F-01 to F-05)
- Commit: uncommitted (branch fix/scan-reliability)
- Changed: engine/{paths,pyparse,models,runner,loader,app_packaging,data_check}.py, engine/scanners/{hooks,packaging,print_format}.py, cli/main.py, report/{render,pdf}.py, tests/{test_scan_reliability,test_cli}.py, README.md, CLAUDE.md, CHANGELOG.md, docs/{architecture,DECISIONS,DEVLOG}.md.
- Why: one bad file or saved script aborted everything, incomplete scans looked clean, `.bundle.js` and nested packages were skipped silently, and an empty target passed with no rules.
- Shared with later findings: only the reporting part of F-09, F-10 and F-13 (corrupt print format, malformed packaging file, unreadable folder), because those files would otherwise still pass a gate.
- Tests: 393 passed; ruff check, ruff format --check and mypy clean. Findings on the fixtures and four standard-library packages are unchanged.
- Open: F-06 to F-08, F-11, F-12, F-14 to F-18 and the rest of F-09, F-10 and F-13.

## 2026-12-31 — Project setup and documentation corrections
- Commit: this commit (docs: add Claude Code guidance and correct project documentation)
- Changed: CLAUDE.md (new), AGENTS.md, README.md, docs/{architecture,DEVLOG}.md.
- Why: add Claude Code guidance that imports AGENTS.md; correct the rules path, the README site-access description and the Custom Field collision status.
- Safety section: docs/architecture.md now covers saved reports, baselines, temporary credentials files and the limits of the `SELECT` guard, checked against the code and with a stub database client.
- Test counts: the 2026-12-04 and 2026-12-07 T-14 entries record 329, 331 and 333 passed, each 14 too high. Re-running those commits and their CI logs both give 315 (df7e8ba), 317 (f2e2ffe) and 319 (2e28082). No tests were lost; the origin of the extra 14 is unknown.
- Tests: 319 passed; ruff check, ruff format --check and mypy clean.
- Open: run T-14 only against an identified restored v15 site; after successful validation, prepare the v1.1 release.

## 2026-12-07 — Reconcile T-14 status before real-site validation
- Commit: uncommitted
- Changed: docs/DEVLOG.md.
- Why: distinguish completed implementation work from the single remaining real-site validation step.
- Tests: documentation-only change.
- Open: run T-14 only against an identified restored v15 site; after successful validation, prepare the v1.1 release.

## 2026-12-07 — Harden T-14 before real-site validation
- Commit: 2e28082 (Harden T-14 data validation)
- Changed: MariaDB result transport, T-14 coverage tests, report limitations and README roadmap.
- Why: preserve multiline saved scripts, enforce clean/violation coverage for every data rule, and state current capabilities accurately.
- Tests: 333 passed; ruff check, ruff format --check and mypy clean; verified `tminus data --help`.
- Open: run T-14 only against an identified restored v15 site.

## 2026-12-04 — First T-14 read-only data checks
- Commit: df7e8ba (Implemented the first complete, safe T-14 data-check milestone)
- Changed: data-check engine, CLI, T-14 rules, reports, tests and documentation.
- Why: inspect an explicitly restored v15 site safely before a v16 rehearsal, without importing Frappe or changing database data.
- Tests: 329 passed; ruff check, ruff format --check and mypy clean; verified `tminus data --help`.
- Open: completed by the follow-up Custom Field collision check; other data checks remain future work.

## 2026-12-04 — T-14 Custom Field collision check
- Commit: f2e2ffe (Check custom field collisions against v16 source)
- Changed: data-check engine, CLI, T-14 rule, tests and documentation.
- Why: detect site Custom Fields that conflict with standard fields from explicitly supplied v16 source, without hard-coding or guessing the target schema.
- Tests: 331 passed; ruff check, ruff format --check and mypy clean; verified `tminus data --help`.
- Open: optional future checks; do not add them until their v16 behaviour is verified from source.

## 2026-12-04 — Prepare v1.0.2 release
- Commit: fda20d2 (release preparation)
- Changed: pyproject.toml, src/tminus/__init__.py, CHANGELOG.md
- Why: align the installed CLI version with package metadata and prepare the report improvements for the next patch release.
- Tests: 310 passed; ruff, ruff format --check and mypy clean. Built the v1.0.2 wheel and source archive; installed the wheel in a fresh environment and ran `tminus --version` plus a clean scan.
- Open: finalize release labels, then create and push the `v1.0.2` tag.

## 2026-12-04 — Finalize v1.0.2 release labels
- Commit: e5e9a23 (Finalize v1.0.2 release metadata)
- Changed: README.md, CHANGELOG.md, docs/{gap-analysis,releasing,roadmap,DEVLOG}.md
- Why: label v1.0.2 consistently as the published release before creating its release tag.
- Tests: documentation-only change; prior release validation remains green.
- Open: completed; `v1.0.2` was published.

## 2026-12-03 — Structured PDF upgrade report
- Commit: uncommitted
- Changed: src/tminus/report/pdf.py
- Why: make PDF reports useful for developers, technical managers and migration teams while preserving every rule, location, code snippet, context and reference.
- Tests: 310 passed; ruff check and format check clean; mypy clean. Rendered and visually inspected all pages of a generated A4 PDF.
- Open: scanner version is omitted from the PDF until the separate CLI/package version mismatch is resolved.

## 2026-12-03 — Clearer terminal scan report
- Commit: uncommitted
- Changed: src/tminus/report/render.py, tests/test_baseline.py
- Why: make large scan results easier to read without hiding rule IDs, locations, source snippets, context or suggested actions.
- Tests: 310 passed; ruff check and format check clean; mypy clean.
- Open: none.

## 2026-11-24 — v1.0.1 documentation alignment
- Commit: uncommitted
- Changed: CHANGELOG.md, AGENTS.md, docs/{architecture,DECISIONS,gap-analysis,releasing,roadmap,source-verification,stages,v16-change-catalog}.md, src/tminus/rules/v16/v16-removed-python-stdlib.yaml
- Why: record v1.0.1 as the current release and keep project documentation and rule evidence independent of other upgrade tools.
- Tests: documentation and YAML reference audit pending.
- Open: the CLI source version still reports 1.0.0 and needs a separate, approved source-code fix.

## Template
```
## YYYY-MM-DD — <short title>
- Commit: <hash or "uncommitted">
- Changed: <repo-relative paths>
- Why: <one line>
- Tests: <what ran, result>
- Open: <anything unfinished or risky>
```

## 2026-11-21 — Version 1.0.0 release preparation
- Commit: uncommitted
- Changed: pyproject.toml, src/tminus/__init__.py, CHANGELOG.md
- Why: align the installed package and CLI version with the first release tag.
- Tests: 310 passed; ruff, ruff format --check and mypy --strict clean. Built `tminus-1.0.0` wheel and source archive; installed the wheel in a fresh environment and ran `tminus --version` plus a clean scan.
- Open: resolved by the v1.0.1 release.

## 2026-11-21 — Release workflow and wheel smoke test
- Commit: uncommitted
- Changed: .github/workflows/release.yml, pyproject.toml, README.md, docs/releasing.md
- Why: build a wheel and source distribution, install the wheel in a clean environment, then create a GitHub Release and publish only for an intentional version tag.
- Tests: 310 passed; ruff, ruff format --check and mypy --strict clean. Built the wheel and source archive; installed the wheel into a fresh environment and ran `tminus --version` plus a clean scan.
- Open: resolved by the v1.0.1 release.

## 2026-11-21 — Saved HTML, PDF and SARIF reports
- Commit: uncommitted
- Changed: pyproject.toml, cli/main.py, report/{files,pdf,render}.py, tests/{test_cli,test_baseline,test_report_files}.py, README.md, CHANGELOG.md, docs/{roadmap,tech-stack}.md
- Why: write and automatically open self-contained HTML or PDF reports without shell redirection; use an installed Linux browser rather than an HTML file association that can launch the wrong application; use app-named Downloads-folder files by default; export SARIF 2.1.0 for code-scanning tools.
- Tests: 310 passed; ruff, ruff format --check and mypy --strict clean. A real CLI export produced SARIF 2.1.0 with 25 rule definitions and 22 findings; PDF rendered to five A4 pages and visually inspected.
- Open: upload integration for a specific CI provider is deliberately left to that provider's workflow.

## 2026-11-21 — Real-app scan noise fixes
- Commit: uncommitted
- Changed: engine/{pyparse,jinja_refs}.py, engine/{scanners/python_ast,matchers/query_syntax}.py, tests/test_real_app_fixes.py
- Why: precision_mass exposed a parser warning, duplicate unordered-query findings, and valid Jinja inline conditionals reported as unchecked.
- Tests: 298 passed; ruff, ruff format --check and mypy --strict clean. precision_mass: no SyntaxWarning or unparsable-Jinja note; first-row findings reduced 19 -> 16.
- Open: review the remaining real-app upgrade findings separately.

## 2026-11-04 — M1.7 bench and app compatibility
- New: engine/{versions,app_packaging,env_check}.py, scanners/packaging.py, 5 rules v16-app-*, fixtures pkg_*, tests/{test_versions,test_packaging,test_env_check}.py
- Edited: models.py (PackageMatch, TargetInfo), loader.py (load_target), runner.py (pass 5), cli/main.py (env), target.yaml (requirements), render.py
- Why: an app whose python/frappe/pins/node ranges exclude v16 cannot be installed on a v16 bench. Facts verified in frappe 16.54.0, erpnext/hrms v15+v16 and bench source.
- Tests: 236 passed. ERPNext v15 flagged (frappe bound, pycountry pin); ERPNext v16 and HRMS v16 clean.
- Open: frappe pins go stale when v16 is updated (regenerate); required_apps / version-16 branch existence needs --online; symlinked app folders are not followed.

## 2026-11-04 — M1.6 Print Formats and client JavaScript
- New: engine/{jinja_refs,js_refs,ref_rules}.py, scanners/{js_ast,print_format}.py, tests/{test_js_refs,test_print_formats}.py
- Edited: runner.py (JS and print format passes), frappe_refs.py (seed), matchers/doctype.py (name_hits), suppress.py (// comments), pyproject.toml (tree-sitter)
- Why: client scripts and print formats reach fields through frm.doc / doc, not through get_doc.
- Tests: 176 passed. ERPNext v15: 82 genuine JS findings; v16 sources: only stale upstream leftovers.
- Open: shared controllers (this.frm.doc), child rows in print formats, DB-stored print formats and client scripts, other Jinja (Notification, Email Template).

## 2026-10-31 — M1.3 call matcher
- Changed (new): engine/{guards,names,context}.py, engine/matchers/call.py, 6 rules in rules/v16/ (get-batch-incoming-rate, get-item-tax-map, get-itemised-tax, validate-party-frozen-disabled, hrms get-max-benefits, tax-withholding helpers), tests/{test_names,test_call_matcher}.py
- Changed (edited): models.py (CallMatch), matchers/__init__.py, matchers/import_path.py, scanners/python_ast.py (FileContext), tests/test_loader.py, fixtures
- Why: removed/changed ERPNext and HRMS functions fail at import or call time. Paths and signatures verified against erpnext/hrms version-15 and version-16 source.
- Tests: 90 passed. Scan of ERPNext v15 = 12 real findings; ERPNext v16 + HRMS v16 = 0.
- Open: positional_count misses keyword-style calls; first_arg_named is a heuristic; alias table is scope-insensitive; string paths (frappe.get_attr("...")) not followed.

## 2026-10-31 — M1.2 override_doctype_class rule
- Commit: <your hash>
- Changed (new): engine/matchers/subclass.py, rules/v16/v16-override-doctype-class-{no-base,unreadable}.yaml, tests/{test_subclass,test_override_hook}.py, tests/fixtures/overrides_{bad,clean}/
- Changed (edited): engine/models.py (HookClassMatch), engine/scanners/hooks.py (refactored: _apply_rule, HookContext, Located), report/render.py, tests/test_rule_coverage.py, docs/rule-schema.md
- Why: v16 requires an override class to inherit from the class it overrides (PR #26152).
- Tests: 62 passed; ruff, ruff format --check, mypy --strict clean.
- Open: cannot verify a base is the original controller (needs runtime stage); only module-level classes resolved.

## 2026-10-30 — M1.1 has_permission rule (app-level scanning)
- Commit: uncommitted
- Changed (new): src/tminus/engine/{suppress,paths}.py, engine/matchers/returns_none.py, engine/scanners/hooks.py, rules/v16/{v16-has-permission-hook-returns-none,v16-has-permission-hook-unreadable}.yaml, tests/{test_returns_none,test_hooks_scanner}.py, tests/fixtures/app_bad/, tests/fixtures/app_clean/
- Changed (edited): engine/models.py (HookFunctionMatch, match union, Finding.detail + from_rule), engine/matchers/import_path.py (type guard), engine/scanners/python_ast.py and engine/runner.py (refactored: shared suppress/paths, second pass for hook rules), report/render.py (detail line), tests/test_rule_coverage.py (file + app fixtures), docs/rule-schema.md
- Why: a has_permission hook that can return None now denies access in v16 (silent behaviour; Administrator hides it). Needs hooks.py + the target function, so an app-level pass was added after the per-file pass.
- Tests: 46 passed; ruff, ruff format --check, mypy --strict clean.
- Open: only module-level functions are resolved (not class methods); hooks other than has_permission not covered yet; non-literal hook tables are listed as "not checked".

## 2026-10-30 — M0 skeleton
- Commit: uncommitted
- Changed: pyproject.toml, .gitignore, .github/workflows/ci.yml, src/tminus/{__init__,cli/main,engine/{models,loader,runner},engine/matchers/{__init__,import_path},engine/scanners/python_ast,report/render}.py, src/tminus/rules/v16/{target.yaml,v16-removed-python-stdlib.yaml}, tests/{test_loader,test_import_path,test_rule_coverage,test_cli}.py, tests/fixtures/{violations,clean}.py
- Why: working base for T-30: rule models, YAML loader, import_path matcher (skips try/except ImportError, supports `# tminus: ignore[id]`), `tminus scan` with exit codes 0/1/2/3, text and json output.
- Tests: 24 passed; ruff check, ruff format --check and mypy --strict clean (Python 3.12.3).
- Open: version-gated code (`if frappe.__version__ ...`) not skipped yet; only the import_path matcher exists; starter rule's module list still to verify against Python 3.14 release notes.

## 2026-10-30 — Design docs created and source-verified
- Commit: uncommitted
- Changed: README.md, AGENTS.md, docs/{vision,gap-analysis,architecture,stages,rule-schema,v16-change-catalog,tech-stack,roadmap,source-verification,DECISIONS,DEVLOG}.md
- Why: define T-MINUS (v15 -> v16 upgrade readiness tool) before writing code; catalog cross-checked against the Frappe v16 wiki and source materials.
- Tests: none (docs only)
- Open: name availability (PyPI/GitHub/Frappe app) unchecked; orphan-doctype data-loss claim disputed between sources; catalog entries still need verification against framework source.
