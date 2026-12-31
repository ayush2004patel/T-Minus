# Changelog

## 1.1.0 (2026-12-31)

- Add `tminus data`: a T-14 command that requires an explicit restored-copy confirmation and
  uses only read-only database queries.
- Add checks for invalid item-tax JSON, records in selected removed/extracted DocTypes, and
  compatibility risks in saved Server and Client Scripts.
- Add Custom Field collision detection against local, explicitly supplied v16 DocType source.
- **Changed exit code:** an incomplete scan, or one that checked nothing, now exits 3, even if it has
  findings and with `--fail-on never`. An unexpected error exits 3 instead of 1.
- `--write-baseline` refuses an incomplete scan and leaves an existing baseline unchanged.
- Connect to standard Frappe v15 sites: `data` uses `db_name` as the database user if
  `site_config.json` has no `db_user`, as Frappe v15 does.
- Fix `data --target-app`, which crashed on real Frappe and ERPNext source. Unusable DocType files
  and folders without DocTypes are reported as incomplete.
- Check saved scripts that contain control characters, and report files whose names are not UTF-8.
- Check JavaScript that contains Jinja tags, and list the tags as not checked.
- One unreadable or malformed file no longer aborts `scan`, and one broken saved script no longer
  aborts `data`. Every report format lists what could not be checked.
- Scan `*.bundle.js` files, and packages named `build`, `dist` or `env`. Named pipes and broken links
  are reported, not opened.
- Redesign the HTML and PDF reports with one shared structure: scan date, executive summary,
  incomplete-scan warning, and one section per rule with every location grouped by file.
- HTML reports gain search, severity filters, expandable rules, a finding sidebar and references, and
  still work offline. PDF reports gain `Page x of y`, links from the overview to each rule, and code or
  paths of any length without clipping.
- Reject target names that are not a rule folder, and targets without rules.

## 1.0.2 (2026-12-04)

- Correct the CLI version so `tminus --version` matches the package version.
- Improve terminal and PDF scan reports with clearer summaries, grouped findings, action plans,
  upgrade-impact categories, and preserved technical evidence.

## 1.0.1 (2026-11-24)

Release maintenance update following v1.0.0.

## 1.0.0 (2026-11-21)

First release: the T-30 static scanner for Frappe/ERPNext v15 → v16.

- `tminus scan`: Python, JavaScript, Jinja print formats, `hooks.py`, SQL text and app
  packaging checks; text, JSON, HTML, PDF and SARIF reports; `--fail-on`; `--baseline` / `--write-baseline`;
  `# tminus: ignore[rule-id]` comments.
- `tminus env`: compare Python, Node, MariaDB and Redis on this machine with what v16 needs.
- 25 rules, each a YAML file with its evidence, checked against frappe, erpnext and hrms
  version-15 and version-16 source.
