# DEVLOG

Newest first. One entry per working session or logical change. Records what changed in each session.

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
