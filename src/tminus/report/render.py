"""Turn a ScanResult into terminal, web and machine-readable reports."""

from __future__ import annotations

import json
import re
import textwrap
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import date
from html import escape
from itertools import groupby
from pathlib import Path
from typing import Any

from tminus import __version__
from tminus.engine.models import Finding, Rule, ScanResult
from tminus.report.html_assets import HTML_CSS, HTML_JS

SOURCE_NOT_CHECKED = [  # honest list of what is not covered yet
    "Static checks only: Python, JavaScript, Print Format templates, hooks, SQL text, packaging.",
    "Use `tminus data` separately for its available site-data and saved-script checks.",
    "Not implemented yet: migrate rehearsal and v15 vs v16 runtime comparison.",
]

DATA_NOT_CHECKED = [
    "No data was changed; run this only against a restored copy of the v15 site.",
    "Not implemented yet: migration rehearsal and v15 vs v16 runtime comparison.",
]

STAGE_ORDER = ["T-30", "T-14", "T-7", "T-3", "T-1", "T-0"]  # the countdown, earliest first
SEVERITIES = ("error", "warning", "info")
SEVERITY_HEADINGS = {
    "error": ("Errors", "ACTION REQUIRED", "These findings are likely to break on v16."),
    "warning": ("Warnings", "REVIEW REQUIRED", "These findings need a developer's review."),
    "info": (
        "Information",
        "BEHAVIOR REVIEW",
        "These findings may change behavior without an error.",
    ),
}
_COLORS = {"error": "31;1", "warning": "33;1", "info": "36;1"}
_REPORT_WIDTH = 96
SEVERITY_COLORS = {"error": "#cf222e", "warning": "#9a6700", "info": "#0969da"}  # HTML and PDF
SEVERITY_TINTS = {"error": "#ffebe9", "warning": "#fff8c5", "info": "#ddf4ff"}
NAVY = "#0f2742"
OK_COLOR = "#1a7f37"
PRIORITIES = {"error": "P1", "warning": "P2", "info": "P3"}
CATEGORY_LABELS = {
    "data": "Data safety",
    "loud": "Fails visibly",
    "quiet": "Fails when used",
    "silent": "Can change behavior",
}
CHECKLIST = [
    "Resolve all compatibility errors.",
    "Review all warnings and behavior findings.",
    "Verify application dependencies and the target environment.",
    "Restore a backup in a test environment.",
    "Perform a migration rehearsal and read the complete log.",
    "Test critical workflows as a normal user.",
    "Approve the production upgrade and rollback plan.",
]
ALERT_ITEMS = 5  # unchecked items named in the summary; the full list is in the last section
_URL = re.compile(r"https?://[^\s<]+")


def _counts_text(counts: Mapping[str, int], keys: tuple[str, ...]) -> str:
    """`2 error, 1 warning` for the keys that have findings."""
    return ", ".join(f"{counts[k]} {k}" for k in keys if counts[k])


def summarize(result: ScanResult) -> dict[str, Any]:
    """Counts of findings by severity, by stage (with severities) and by category."""
    by_stage: dict[str, Counter[str]] = {}
    for f in result.findings:
        by_stage.setdefault(f.stage, Counter())[f.severity] += 1
    return {
        "total": len(result.findings),
        "by_severity": dict(Counter(f.severity for f in result.findings)),
        "by_stage": {stage: dict(by_stage[stage]) for stage in STAGE_ORDER if stage in by_stage},
        "by_category": dict(Counter(f.category for f in result.findings)),
        "baselined": result.baselined,
        "complete": not result.incomplete,
    }


def render_text(
    result: ScanResult,
    target: str,
    rules: Sequence[Rule] = (),
    app_name: str | None = None,
    color: bool = False,
) -> str:
    """Render a developer-facing checklist grouped by upgrade problem and severity."""
    titles = {rule.id: rule.title for rule in rules}
    out = [_paint("T-MINUS | Upgrade-readiness report", "1;34", color)]
    out.append(f"Target: v15 → {target}")
    if app_name:
        out.append(f"Application: {app_name}")
    label = "Tables checked" if result.check_kind == "data" else "Files scanned"
    out.extend([f"{label}: {result.files_scanned}", _divider()])
    out.extend(_overview_lines(result, color))
    for severity in SEVERITIES:
        findings = [finding for finding in result.findings if finding.severity == severity]
        if findings:
            out.extend(_rule_groups(severity, findings, titles, color))
    out.extend(_summary_lines(result))
    out.append("")
    if result.incomplete:
        out.append("Incomplete, could not be fully checked:")
        out.extend(f"  - {line}" for line in result.incomplete)
        out.append("")
    out.append("Not checked:")
    out.extend(f"  - {line}" for line in _not_checked(result))
    out.extend(f"  - skipped {line}" for line in result.limits)
    return "\n".join(out)


def _not_checked(result: ScanResult) -> list[str]:
    """Return the honest limitations for the command that produced this report."""
    return DATA_NOT_CHECKED if result.check_kind == "data" else SOURCE_NOT_CHECKED


def incomplete_text(result: ScanResult) -> str:
    """One sentence for an incomplete scan, or an empty string; shared by every report."""
    if not result.incomplete:
        return ""
    return (
        f"INCOMPLETE: {len(result.incomplete)} item(s) could not be fully checked, "
        "so problems in them are not reported."
    )


def _paint(text: str, code: str, color: bool) -> str:
    """Apply an ANSI style only when terminal color was requested."""
    return f"\033[{code}m{text}\033[0m" if color else text


def _divider() -> str:
    """Return a visual separator for terminal report sections."""
    return "─" * _REPORT_WIDTH


def _labelled_lines(label: str, text: str, indent: str = "") -> list[str]:
    """Wrap a labelled explanation without losing its label or technical content."""
    prefix = f"{indent}{label}: "
    return textwrap.wrap(
        text,
        width=_REPORT_WIDTH,
        initial_indent=prefix,
        subsequent_indent=" " * len(prefix),
        break_long_words=False,
        break_on_hyphens=False,
    ) or [prefix.rstrip()]


def _overview_lines(result: ScanResult, color: bool) -> list[str]:
    """Plain-language result and next steps before the detailed evidence."""
    counts: Counter[str] = Counter(str(f.severity) for f in result.findings)
    if not result.findings and result.incomplete:
        known = "new known" if result.baselined else "known"
        return [
            f"RESULT: {_paint('INCOMPLETE SCAN', _COLORS['warning'], color)}",
            f"No {known} issues in what was checked.",
            incomplete_text(result),
            "",
        ]
    if not result.findings:
        result_line = (
            "RESULT: no new known issues." if result.baselined else "RESULT: no known issues."
        )
        return [result_line, ""]
    if counts["error"]:
        result_line = f"RESULT: {_paint('ACTION REQUIRED', _COLORS['error'], color)}"
    elif counts["warning"]:
        result_line = f"RESULT: {_paint('REVIEW REQUIRED', _COLORS['warning'], color)}"
    else:
        result_line = f"RESULT: {_paint('BEHAVIOR REVIEW', _COLORS['info'], color)}"
    next_steps = [
        result_line,
        f"{len(result.findings)} findings: {_counts_text(counts, SEVERITIES)}",
        *([incomplete_text(result)] if result.incomplete else []),
        "",
        "Next steps",
    ]
    if counts["error"]:
        next_steps.append("  1. Resolve Errors before an upgrade rehearsal.")
    if counts["warning"]:
        next_steps.append("  2. Review Warnings before migrating.")
    if counts["info"]:
        next_steps.append("  3. Review Information findings for behavior changes.")
    next_steps.extend(
        [
            "",
            "This is a static scan. Confirm changes on a restored copy before upgrading "
            "production.",
            _divider(),
            "",
        ]
    )
    return next_steps


def _rule_groups(
    severity: str, findings: list[Finding], titles: dict[str, str], color: bool
) -> list[str]:
    """Render findings by rule so one upgrade change has one explanation and checklist."""
    heading, status, guidance = SEVERITY_HEADINGS[severity]
    out = [
        _paint(f"{heading.upper()}  {len(findings)}", _COLORS[severity], color),
        f"{guidance} Status: {status}.",
        _divider(),
    ]
    by_rule: dict[str, list[Finding]] = {}
    for finding in findings:
        by_rule.setdefault(finding.rule_id, []).append(finding)
    for number, rule_id in enumerate(sorted(by_rule), start=1):
        rule_findings = sorted(by_rule[rule_id], key=lambda f: (f.file, f.line))
        first = rule_findings[0]
        title = titles.get(rule_id, rule_id)
        location_word = "location" if len(rule_findings) == 1 else "locations"
        out.append(f"[{number}] {title} — {len(rule_findings)} {location_word}")
        out.append(
            f"    Rule: {rule_id}  |  Classification: {first.category}  |  Stage: {first.stage}"
        )
        out.extend(_labelled_lines("Risk", first.message, "    "))
        out.extend(_labelled_lines("Review", first.replacement, "    "))
        out.append("    Locations:")
        for finding in rule_findings:
            out.append(f"      {finding.file}:{finding.line}")
            out.append(f"        code: {finding.snippet}")
            if finding.detail:
                out.extend(_labelled_lines("context", finding.detail, "        "))
        out.append("")
    return out


def _summary_lines(result: ScanResult) -> list[str]:
    """The summary block at the end of the text report."""
    hidden = f" ({result.baselined} hidden by the baseline)" if result.baselined else ""
    if not result.findings:
        return [("No new findings." if result.baselined else "No findings.") + hidden]
    summary = summarize(result)
    severities = Counter(summary["by_severity"])
    lines = [_divider(), f"Summary: {_counts_text(severities, SEVERITIES)}{hidden}"]
    stages = [
        f"{stage}: {_counts_text(Counter(counts), SEVERITIES)}"
        for stage, counts in summary["by_stage"].items()
    ]
    lines.append("  Stage:    " + "; ".join(stages))
    categories = Counter(summary["by_category"])
    lines.append("  Category: " + _counts_text(categories, ("data", "loud", "quiet", "silent")))
    return lines


def render_json(result: ScanResult, target: str) -> str:
    """Machine-readable report for CI; it can also be used as a baseline."""
    payload = {
        "target": target,
        "summary": summarize(result),
        "result": result.model_dump(mode="json"),
    }
    return json.dumps(payload, indent=2)


def render_sarif(result: ScanResult, target: str, rules: Sequence[Rule], root: Path) -> str:
    """Render findings as a SARIF 2.1.0 log for code-scanning tools."""
    source_root = root.parent if root.is_file() else root
    rule_map = {rule.id: rule for rule in rules}
    payload = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "T-MINUS",
                        "informationUri": "https://github.com/kaulith/tminus",
                        "rules": [_sarif_rule(rule) for rule in rules],
                    }
                },
                "originalUriBaseIds": {"SRCROOT": {"uri": _directory_uri(source_root)}},
                "invocations": [
                    {
                        "executionSuccessful": not result.incomplete,
                        "toolExecutionNotifications": [
                            {"level": level, "message": {"text": line}}
                            for level, lines in (
                                ("error", result.incomplete),
                                ("note", result.limits),
                            )
                            for line in lines
                        ],
                    }
                ],
                "results": [
                    _sarif_result(finding, rule_map.get(finding.rule_id), source_root)
                    for finding in result.findings
                ],
            }
        ],
    }
    return json.dumps(payload, indent=2)


def _sarif_rule(rule: Rule) -> dict[str, Any]:
    """Convert a T-MINUS rule into SARIF rule metadata."""
    descriptor: dict[str, Any] = {
        "id": rule.id,
        "name": rule.id,
        "shortDescription": {"text": rule.title},
        "fullDescription": {"text": rule.message},
        "help": {"text": rule.replacement},
        "defaultConfiguration": {"level": _sarif_level(rule.severity)},
        "properties": {
            "category": rule.category,
            "stage": rule.stage,
            "fixTiming": rule.fix,
            "autofix": rule.autofix,
            "confidence": rule.confidence,
            "references": rule.references,
        },
    }
    reference = next(
        (ref for ref in rule.references if ref.startswith(("http://", "https://"))), None
    )
    if reference:
        descriptor["helpUri"] = reference
    return descriptor


def _sarif_result(finding: Finding, rule: Rule | None, source_root: Path) -> dict[str, Any]:
    """Convert one finding into a SARIF result with its source location."""
    location = Path(finding.file)
    try:
        uri = location.resolve().relative_to(source_root.resolve()).as_posix()
        artifact: dict[str, str] = {"uri": uri, "uriBaseId": "SRCROOT"}
    except ValueError:
        artifact = {"uri": location.resolve().as_uri()}
    properties: dict[str, Any] = {
        "category": finding.category,
        "stage": finding.stage,
        "suggestedAction": finding.replacement,
        "technicalContext": finding.detail,
    }
    if rule is not None:
        properties["references"] = rule.references
    return {
        "ruleId": finding.rule_id,
        "level": _sarif_level(finding.severity),
        "message": {"text": finding.message},
        "locations": [
            {
                "physicalLocation": {
                    "artifactLocation": artifact,
                    "region": {"startLine": finding.line, "snippet": {"text": finding.snippet}},
                }
            }
        ],
        "properties": properties,
    }


def _sarif_level(severity: str) -> str:
    """Map T-MINUS severities to the SARIF severity vocabulary."""
    return {"error": "error", "warning": "warning", "info": "note"}[severity]


def _directory_uri(path: Path) -> str:
    """Return a file URI that identifies a directory as a SARIF base URI."""
    return f"{path.resolve().as_uri()}/"


def group_findings(findings: Sequence[Finding]) -> dict[str, list[tuple[str, list[Finding]]]]:
    """Findings per severity, then per rule, each sorted by location; shared by HTML and PDF."""
    grouped: dict[str, dict[str, list[Finding]]] = {severity: {} for severity in SEVERITIES}
    for finding in findings:
        grouped[finding.severity].setdefault(finding.rule_id, []).append(finding)
    return {
        severity: [
            (rule_id, sorted(group, key=lambda f: (f.file, f.line)))
            for rule_id, group in sorted(by_rule.items())
        ]
        for severity, by_rule in grouped.items()
    }


def report_metadata(
    result: ScanResult, target: str, app_name: str | None, scanned_on: date | None
) -> list[tuple[str, str]]:
    """The labelled facts at the top of the HTML and PDF reports."""
    day = scanned_on or date.today()
    data = result.check_kind == "data"
    return [
        ("Application", app_name or "application"),
        ("Target upgrade", f"v15 to {target}"),
        ("Scan date", f"{day.day} {day:%B %Y}"),
        ("Scan type", "T-14 Read-only Data Check" if data else "T-30 Static Analysis"),
        ("Tables checked" if data else "Files scanned", str(result.files_scanned)),
        ("T-MINUS version", __version__),
    ]


def report_status(result: ScanResult) -> tuple[str, str]:
    """Overall result as (color key, label); a scan with gaps never looks clean."""
    present = {finding.severity for finding in result.findings}
    for severity in SEVERITIES:
        if severity in present:
            return severity, SEVERITY_HEADINGS[severity][1]
    if result.incomplete:
        return "warning", "INCOMPLETE SCAN"
    return "ok", "NO NEW KNOWN ISSUES" if result.baselined else "NO KNOWN ISSUES"


def report_summary(result: ScanResult, target: str) -> list[str]:
    """Plain-language meaning of the result for the executive summary."""
    known = "new known" if result.baselined else "known"
    if result.findings:
        rules = len({finding.rule_id for finding in result.findings})
        lines = [
            f"The scan found {len(result.findings)} {known} compatibility finding(s) under "
            f"{rules} rule(s). They should be resolved or reviewed before upgrading to "
            f"Frappe/ERPNext {target}."
        ]
    elif result.incomplete:
        lines = [f"No {known} issues in what was checked."]
    else:
        lines = [f"No {known} compatibility issues were identified by the current rules."]
    if result.baselined:
        lines.append(f"{result.baselined} finding(s) are hidden by the baseline.")
    return lines


def next_steps(result: ScanResult) -> list[str]:
    """Recommended actions that fit the result, most urgent first."""
    present = {finding.severity for finding in result.findings}
    steps = []
    if result.incomplete:
        steps.append("Resolve the items that could not be checked, then scan again.")
    if "error" in present:
        steps.append("Resolve Errors before an upgrade rehearsal.")
    if "warning" in present:
        steps.append("Review Warnings before migrating.")
    if "info" in present:
        steps.append("Review Information findings for behavior changes.")
    if present:
        steps.append(
            "Perform a migration rehearsal on a restored copy before upgrading production."
        )
    elif not result.incomplete:
        steps.append(
            "Continue with a restored-site migration rehearsal; do not treat this scan as a "
            "final upgrade approval."
        )
    return steps


def limitations(result: ScanResult) -> str:
    """State the limits of a source scan or a database data check accurately."""
    if result.check_kind == "data":
        return (
            "This report used read-only SELECT queries against a restored database. It does not "
            "change data, run migration patches, prove data survival, or validate runtime business "
            "behavior. A clean report does not guarantee a successful upgrade."
        )
    return (
        "This report is based on static source-code analysis. It does not validate live database "
        "records, database-stored scripts, migration execution, or runtime business behavior. A "
        "clean report does not guarantee a successful upgrade."
    )


def not_checked_lines(result: ScanResult) -> list[str]:
    """Everything outside this scan: general limits first, then those found in this app."""
    return [*_not_checked(result), *(f"Skipped: {line}" for line in result.limits)]


def rule_facts(first: Finding, rule: Rule | None) -> list[tuple[str, str]]:
    """Short classification of one rule group, from its findings and the rule file."""
    facts = [
        ("Upgrade impact", f"{CATEGORY_LABELS[first.category]} ({first.category})"),
        ("Stage", first.stage),
    ]
    if rule is not None:
        timing = "before the upgrade" if rule.fix == "before" else "together with the upgrade"
        facts += [("Fix", timing), ("Confidence", rule.confidence)]
    return facts


def link_urls(text: str) -> str:
    """Escape text for HTML or PDF markup and make the URLs in it clickable."""
    return _URL.sub(lambda m: f'<a href="{m[0]}">{m[0]}</a>', escape(text))


def render_html(
    result: ScanResult,
    target: str,
    rules: Sequence[Rule] = (),
    app_name: str | None = None,
    scanned_on: date | None = None,
) -> str:
    """Render a self-contained report with search, filters and one section per rule."""
    rule_map = {rule.id: rule for rule in rules}
    groups = group_findings(result.findings)
    facts = report_metadata(result, target, app_name, scanned_on)
    colors = {"navy": NAVY, "ok": OK_COLOR, **SEVERITY_COLORS}
    colors |= {f"{severity}-tint": tint for severity, tint in SEVERITY_TINTS.items()}
    variables = " ".join(f"--{name}: {value};" for name, value in colors.items())
    out = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{escape(facts[0][1])} — T-MINUS upgrade compatibility report</title>",
        f'<style>:root {{ {variables} }}{HTML_CSS}</style></head><body><div class="page">',
        '<header class="title"><h1>Upgrade Compatibility Report</h1>',
        f"<p>T-MINUS · Frappe / ERPNext v15 to {escape(target)}</p></header>",
        f'<div class="layout{" with-nav" if result.findings else ""}">',
        *(_html_nav(groups, rule_map) if result.findings else []),
        '<main><section class="panel metadata">',
        *(f"<p><strong>{label}:</strong> {escape(value)}</p>" for label, value in facts),
        "</section>",
        *_html_summary(result, target),
    ]
    if result.findings:
        out.extend(_html_overview(result, groups, rule_map))
        out.extend(_html_details(groups, rule_map))
    out.append('<section class="panel" id="checklist"><h2>Upgrade readiness checklist</h2>')
    out.append('<ul class="checklist">')
    out.extend(f'<li><label><input type="checkbox"> {item}</label></li>' for item in CHECKLIST)
    out.append('</ul></section><section class="panel" id="coverage">')
    out.append(f"<h2>Scan coverage and limitations</h2><p>{limitations(result)}</p>")
    if result.incomplete:
        out.append("<h3>Incomplete: could not be fully checked</h3><ul>")
        out.extend(f"<li>{escape(note)}</li>" for note in result.incomplete)
        out.append("</ul>")
    out.append("<h3>Not checked</h3><ul>")
    out.extend(f"<li>{escape(note)}</li>" for note in not_checked_lines(result))
    out.append(f"</ul></section></main></div></div><script>{HTML_JS}</script></body></html>")
    return "\n".join(out)


def _title(rule_id: str, rule_map: Mapping[str, Rule]) -> str:
    """Escaped rule title, or the id when the rule is not known."""
    return escape(rule_map[rule_id].title if rule_id in rule_map else rule_id)


def _html_nav(
    groups: Mapping[str, list[tuple[str, list[Finding]]]], rule_map: Mapping[str, Rule]
) -> list[str]:
    """Sidebar with the report sections and one link per rule."""
    out = [
        '<nav aria-label="Report"><a href="#summary">Executive summary</a>',
        '<a href="#overview">Findings overview</a>',
    ]
    for severity in SEVERITIES:
        out.extend(
            f'<a class="finding {severity}" href="#{severity}-{escape(rule_id)}">'
            f"{_title(rule_id, rule_map)} ({len(group)})</a>"
            for rule_id, group in groups[severity]
        )
    out.append('<a href="#checklist">Readiness checklist</a>')
    out.append('<a href="#coverage">Scan coverage</a></nav>')
    return out


def _html_summary(result: ScanResult, target: str) -> list[str]:
    """Result, severity counts, what could not be checked, and next steps."""
    tone, status = report_status(result)
    counts: Counter[str] = Counter(finding.severity for finding in result.findings)
    out = [
        '<section class="panel" id="summary"><h2>Executive summary</h2>',
        f'<p class="status {tone}">{status}</p>',
    ]
    if result.incomplete:
        out.append(f'<div class="alert" role="alert"><b>{escape(incomplete_text(result))}</b><ul>')
        out.extend(f"<li>{escape(note)}</li>" for note in result.incomplete[:ALERT_ITEMS])
        out.append('</ul><a href="#coverage">See everything that was not checked</a></div>')
    out.append('<div class="counts">')
    out.extend(
        f'<div class="count {severity}"><b>{counts[severity]}</b>{SEVERITY_HEADINGS[severity][0]}'
        "</div>"
        for severity in SEVERITIES
    )
    out.append(f'<div class="count"><b>{len(result.findings)}</b>Total</div></div>')
    out.extend(f"<p>{escape(line)}</p>" for line in report_summary(result, target))
    out.append("<h3>Recommended next steps</h3><ol>")
    out.extend(f"<li>{step}</li>" for step in next_steps(result))
    out.append("</ol></section>")
    return out


def _html_overview(
    result: ScanResult,
    groups: Mapping[str, list[tuple[str, list[Finding]]]],
    rule_map: Mapping[str, Rule],
) -> list[str]:
    """Prioritized table of rules, linked to their details, and the impact categories."""
    out = [
        '<section class="panel" id="overview"><h2>Findings overview and action plan</h2>',
        '<div class="table"><table><thead><tr><th>Priority</th><th>Compatibility issue</th>'
        '<th>Severity</th><th class="number">Findings</th><th>Status</th></tr></thead><tbody>',
    ]
    for severity in SEVERITIES:
        out.extend(
            f'<tr><td>{PRIORITIES[severity]}</td><td><a href="#{severity}-{escape(rule_id)}">'
            f"{_title(rule_id, rule_map)}</a></td>"
            f'<td><span class="pill {severity}">{severity.title()}</span></td>'
            f'<td class="number">{len(group)}</td><td>Pending review</td></tr>'
            for rule_id, group in groups[severity]
        )
    out.append("</tbody></table></div><h3>Findings by upgrade impact</h3>")
    categories: Counter[str] = Counter(finding.category for finding in result.findings)
    highest = max(categories.values())
    out.extend(
        f'<div class="bar"><span>{label}</span>'
        f'<i style="width:{100 * categories[key] / highest:.0f}%"></i>'
        f"<span>{categories[key]}</span></div>"
        for key, label in CATEGORY_LABELS.items()
        if categories[key]
    )
    out.append("</section>")
    return out


def _html_details(
    groups: Mapping[str, list[tuple[str, list[Finding]]]], rule_map: Mapping[str, Rule]
) -> list[str]:
    """Search toolbar and one expandable section per rule; errors start open."""
    out = [
        '<h2 id="findings">Detailed findings</h2>',
        '<div class="toolbar" role="search" hidden>',
        '<input type="search" id="search" placeholder="Search rules, files or code" '
        'aria-label="Search findings">',
    ]
    out.extend(
        f'<label><input type="checkbox" value="{severity}" checked> '
        f'<span class="pill {severity}">{SEVERITY_HEADINGS[severity][0]} '
        f"{sum(len(group) for _, group in groups[severity])}</span></label>"
        for severity in SEVERITIES
    )
    out.extend(
        f'<button type="button" id="{name.split()[0].lower()}">{name}</button>'
        for name in ("Previous", "Next", "Expand all", "Collapse all")
    )
    out.append('<p id="shown" aria-live="polite"></p></div>')
    out.append(
        '<p class="panel" id="no-match" hidden>No findings match the search and filters.</p>'
    )
    for severity in SEVERITIES:
        if groups[severity]:
            heading, _, guidance = SEVERITY_HEADINGS[severity]
            out.append(
                f'<div class="severity" data-severity="{severity}"><h2>{heading}</h2>'
                f'<p class="note">{escape(guidance)}</p></div>'
            )
        for rule_id, group in groups[severity]:
            out.extend(_html_rule(severity, rule_id, group, rule_map))
    return out


def _html_rule(
    severity: str, rule_id: str, group: list[Finding], rule_map: Mapping[str, Rule]
) -> list[str]:
    """One rule: explanation and fix once, then every location grouped by file."""
    first = group[0]
    rule = rule_map.get(rule_id)
    status = SEVERITY_HEADINGS[severity][1]
    facts = " · ".join(f"{label}: {escape(value)}" for label, value in rule_facts(first, rule))
    count = f"{len(group)} location{'' if len(group) == 1 else 's'}"
    out = [
        f'<details class="rule {severity}" id="{severity}-{escape(rule_id)}" '
        f'data-severity="{severity}" data-count="{len(group)}"'
        f"{' open' if severity == 'error' else ''}>",
        f'<summary><span class="pill {severity}">{severity.title()}</span>'
        f"<h3>{_title(rule_id, rule_map)}</h3> "
        f'<span class="where">{count}</span></summary><div class="body">',
        f'<div class="about"><p class="meta">Rule: <code>{escape(rule_id)}</code> · '
        f"Status: {status} · {facts}</p>",
        f"<h4>Compatibility issue</h4><p>{escape(first.message)}</p>",
        f'<div class="fix"><h4>Recommended fix</h4><p>{escape(first.replacement)}</p></div></div>',
        "<h4>Affected locations</h4>",
    ]
    for file, findings in groupby(group, key=lambda f: f.file):
        out.append(f'<div class="file"><p><code>{escape(file)}</code></p><ol>')
        for finding in findings:
            context = (
                f'<p class="context">Context: {escape(finding.detail)}</p>'
                if finding.detail
                else ""
            )
            out.append(
                f'<li><span class="line">{finding.line}</span>'
                f"<div><pre>{escape(finding.snippet)}</pre>{context}</div></li>"
            )
        out.append("</ol></div>")
    if rule is not None and rule.references:
        out.append('<div class="about"><h4>References</h4><ul class="meta">')
        out.extend(f"<li>{link_urls(reference)}</li>" for reference in rule.references)
        out.append("</ul></div>")
    out.append("</div></details>")
    return out
