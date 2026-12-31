"""Create a structured PDF version of a T-MINUS scan report."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from html import escape
from io import BytesIO

from tminus.engine.models import Finding, Rule, ScanResult
from tminus.report.render import incomplete_text

SEVERITIES = ("error", "warning", "info")
HEADINGS = {
    "error": ("Errors", "ACTION REQUIRED", "#cf222e"),
    "warning": ("Warnings", "REVIEW REQUIRED", "#9a6700"),
    "info": ("Information", "BEHAVIOR REVIEW", "#0969da"),
}
CATEGORY_LABELS = {
    "data": "Data safety",
    "loud": "Fails visibly",
    "quiet": "Fails when used",
    "silent": "Can change behavior",
}
CATEGORY_COLORS = {
    "data": "#8250df",
    "loud": "#cf222e",
    "quiet": "#9a6700",
    "silent": "#0969da",
}


def render_pdf(
    result: ScanResult, target: str, rules: Sequence[Rule] = (), app_name: str | None = None
) -> bytes:
    """Return a paginated, stakeholder-friendly PDF with all scan evidence."""
    from reportlab.lib import colors  # type: ignore[import-untyped]
    from reportlab.lib.enums import TA_CENTER  # type: ignore[import-untyped]
    from reportlab.lib.pagesizes import A4  # type: ignore[import-untyped]
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # type: ignore[import-untyped]
    from reportlab.lib.units import mm  # type: ignore[import-untyped]
    from reportlab.platypus import (  # type: ignore[import-untyped]
        HRFlowable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0f2742")
    body = ParagraphStyle("TMBody", parent=styles["BodyText"], fontSize=9, leading=13, spaceAfter=6)
    title = ParagraphStyle(
        "TMTitle", parent=styles["Title"], textColor=navy, fontSize=25, leading=29
    )
    subtitle = ParagraphStyle(
        "TMSubtitle", parent=body, textColor=colors.HexColor("#57606a"), fontSize=12
    )
    section = ParagraphStyle(
        "TMSection",
        parent=styles["Heading2"],
        textColor=navy,
        fontSize=16,
        leading=20,
        spaceBefore=16,
    )
    rule = ParagraphStyle(
        "TMRule", parent=styles["Heading3"], textColor=navy, fontSize=12, leading=15
    )
    label = ParagraphStyle("TMLabel", parent=body, textColor=colors.HexColor("#57606a"), fontSize=8)
    centered = ParagraphStyle("TMCentred", parent=body, alignment=TA_CENTER, fontSize=9, leading=12)
    count = ParagraphStyle("TMCount", parent=centered, fontSize=18, leading=22, textColor=navy)
    code = ParagraphStyle(
        "TMCode",
        parent=body,
        backColor=colors.HexColor("#f6f8fa"),
        borderColor=colors.HexColor("#d0d7de"),
        borderWidth=0.5,
        borderPadding=6,
        fontName="Courier",
        fontSize=7.5,
        leading=10,
        wordWrap="CJK",
    )
    location_code = ParagraphStyle(
        "TMLocationCode", parent=code, fontSize=7, leading=9, borderWidth=0
    )
    stream = BytesIO()
    document = SimpleDocTemplate(
        stream,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title="T-MINUS upgrade readiness report",
        author="T-MINUS",
    )
    titles = {item.id: item.title for item in rules}
    rule_map = {item.id: item for item in rules}
    name = app_name or "application"
    counts: Counter[str] = Counter(str(item.severity) for item in result.findings)
    overall = "error" if counts["error"] else "warning" if counts["warning"] else "info"
    story: list[object] = [
        Paragraph("T-MINUS", title),
        Paragraph("Frappe / ERPNext Upgrade Readiness Report", subtitle),
        Spacer(1, 5),
        HRFlowable(width="100%", thickness=2, color=navy),
        Spacer(1, 8),
        _metadata_table(target, name, result.files_scanned, result.check_kind, label, body),
        Paragraph("1. Executive Summary", section),
        *_executive_summary(result, counts, overall, body, centered, count),
        Paragraph("2. Findings Overview", section),
        *_overview_table(result.findings, titles, body, centered),
        *_category_chart(result.findings, body),
        Paragraph("3. Detailed Findings", section),
    ]
    for severity in SEVERITIES:
        findings = [item for item in result.findings if item.severity == severity]
        if findings:
            story.extend(
                _groups(
                    severity,
                    findings,
                    titles,
                    rule_map,
                    section,
                    rule,
                    body,
                    label,
                    code,
                    location_code,
                )
            )
    story.extend(
        [
            Paragraph("4. Recommended Action Plan", section),
            *_action_plan(result.findings, titles, body, centered),
            Paragraph("5. Upgrade Readiness Checklist", section),
            Paragraph(
                "&#9744; Resolve all compatibility errors.<br/>"
                "&#9744; Review all warnings and behavior findings.<br/>"
                "&#9744; Verify application dependencies and the target environment.<br/>"
                "&#9744; Restore a backup in a test environment.<br/>"
                "&#9744; Perform a migration rehearsal and read the complete log.<br/>"
                "&#9744; Test critical workflows as a normal user.<br/>"
                "&#9744; Approve the production upgrade and rollback plan.",
                body,
            ),
            Paragraph("6. Scan Limitations", section),
            Paragraph(
                _limitations(result.check_kind),
                body,
            ),
            *_not_checked(result, body),
        ]
    )
    document.build(story, onFirstPage=_footer(name), onLaterPages=_footer(name))
    return stream.getvalue()


def _metadata_table(
    target: str, name: str, files_scanned: int, check_kind: str, label: object, body: object
) -> object:
    """Build the metadata table shown below the PDF title."""
    from reportlab.lib import colors
    from reportlab.platypus import Paragraph, Table, TableStyle

    rows = [
        [
            Paragraph("TARGET", label),
            Paragraph("APPLICATION", label),
            Paragraph("SCAN TYPE", label),
        ],
        [
            Paragraph(f"v15 to {escape(target)}", body),
            Paragraph(escape(name), body),
            Paragraph(
                "T-14 Read-only Data Check" if check_kind == "data" else "T-30 Static Analysis",
                body,
            ),
        ],
        [Paragraph("TABLES CHECKED" if check_kind == "data" else "FILES SCANNED", label), "", ""],
        [Paragraph(str(files_scanned), body), "", ""],
    ]
    table = Table(rows, colWidths=[60 * 2.83, 60 * 2.83, 60 * 2.83])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f6f8fa")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#d0d7de")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d0d7de")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("SPAN", (0, 2), (2, 2)),
                ("SPAN", (0, 3), (2, 3)),
            ]
        )
    )
    return table


def _limitations(check_kind: str) -> str:
    """State the limits of a source scan or a database data check accurately."""
    if check_kind == "data":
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


def _not_checked(result: ScanResult, body: object) -> list[object]:
    """List what this scan could not check, failures first."""
    from reportlab.platypus import Paragraph

    lines = [("Incomplete", line) for line in result.incomplete]
    lines += [("Not checked", line) for line in result.limits]
    return [Paragraph(f"<b>{label}:</b> {escape(line)}", body) for label, line in lines]


def _executive_summary(
    result: ScanResult,
    counts: Counter[str],
    overall: str,
    body: object,
    centered: object,
    count: object,
) -> list[object]:
    """Build the result statement and severity-count cards."""
    from reportlab.lib import colors
    from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

    _, status, color = HEADINGS[overall]
    result_text = (
        "No known compatibility findings were identified by the current rules."
        if not result.findings
        else "The application contains known compatibility risks that should be resolved before "
        "upgrading to Frappe/ERPNext v16."
    )
    action_text = (
        "Continue with a restored-site migration rehearsal; do not treat this scan as a final "
        "upgrade approval."
        if not result.findings
        else "Resolve all errors, then perform a migration rehearsal in a restored test "
        "environment before proceeding with a production upgrade."
    )
    if result.incomplete and not result.findings:
        status, color = "INCOMPLETE SCAN", HEADINGS["warning"][2]
        action_text = "Resolve the items listed under Scan Limitations, then scan again."
    cards = [
        [
            Paragraph("ERRORS", centered),
            Paragraph("WARNINGS", centered),
            Paragraph("INFORMATION", centered),
            Paragraph("TOTAL", centered),
        ],
        [
            Paragraph(str(counts["error"]), count),
            Paragraph(str(counts["warning"]), count),
            Paragraph(str(counts["info"]), count),
            Paragraph(str(len(result.findings)), count),
        ],
    ]
    table = Table(cards, colWidths=[45 * 2.83] * 4)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#ffebe9")),
                ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#fff8c5")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#ddf4ff")),
                ("BACKGROUND", (3, 0), (3, -1), colors.HexColor("#f6f8fa")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#d0d7de")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d0d7de")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return [
        Paragraph(f'<font color="{color}"><b>{status}</b></font>', body),
        Spacer(1, 4),
        table,
        Spacer(1, 9),
        Paragraph(result_text, body),
        *([Paragraph(incomplete_text(result), body)] if result.incomplete else []),
        Paragraph(f"<b>Recommended action:</b> {action_text}", body),
    ]


def _overview_table(
    findings: list[Finding], titles: dict[str, str], body: object, centered: object
) -> list[object]:
    """Build the factual per-rule overview table."""
    from reportlab.lib import colors
    from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

    groups = _group_findings(findings)
    rows: list[list[object]] = [
        [
            Paragraph("Compatibility issue", body),
            Paragraph("Severity", body),
            Paragraph("Occurrences", body),
        ]
    ]
    for severity in SEVERITIES:
        for rule_id, group in groups[severity]:
            rows.append(
                [
                    Paragraph(escape(titles.get(rule_id, rule_id)), body),
                    Paragraph(escape(severity.title()), centered),
                    Paragraph(str(len(group)), centered),
                ]
            )
    rows.append(
        [Paragraph("<b>Total</b>", body), "", Paragraph(f"<b>{len(findings)}</b>", centered)]
    )
    table = Table(rows, colWidths=[115 * 2.83, 35 * 2.83, 30 * 2.83], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2742")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#f6f8fa")),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d0d7de")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return [table, Spacer(1, 9)]


def _category_chart(findings: list[Finding], body: object) -> list[object]:
    """Build a compact horizontal bar chart from actual finding categories."""
    from reportlab.graphics.shapes import Drawing, Rect, String  # type: ignore[import-untyped]
    from reportlab.lib import colors
    from reportlab.platypus import Paragraph, Spacer

    counts = Counter(str(item.category) for item in findings)
    active = [category for category in CATEGORY_LABELS if counts[category]]
    if not active:
        return []
    drawing = Drawing(500, 28 * len(active) + 12)
    highest = max(counts[category] for category in active)
    for index, category in enumerate(active):
        y = drawing.height - 28 * (index + 1)
        width = 260 * counts[category] / highest
        drawing.add(
            String(
                0,
                y + 6,
                CATEGORY_LABELS[category],
                fontSize=8,
                fillColor=colors.HexColor("#57606a"),
            )
        )
        drawing.add(
            Rect(
                140,
                y + 2,
                width,
                12,
                fillColor=colors.HexColor(CATEGORY_COLORS[category]),
                strokeColor=None,
            )
        )
        drawing.add(
            String(
                408,
                y + 6,
                str(counts[category]),
                fontSize=8,
                fillColor=colors.HexColor("#1f2328"),
            )
        )
    return [Paragraph("<b>Findings by upgrade-impact category</b>", body), drawing, Spacer(1, 5)]


def _groups(
    severity: str,
    findings: list[Finding],
    titles: dict[str, str],
    rule_map: dict[str, Rule],
    section: object,
    rule: object,
    body: object,
    label: object,
    code: object,
    location_code: object,
) -> list[object]:
    """Build readable, evidence-preserving cards grouped by rule."""
    from reportlab.lib import colors
    from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, Spacer, Table, TableStyle

    name, status, color = HEADINGS[severity]
    out: list[object] = [Paragraph(f'<font color="{color}">{name}</font>', section)]
    for number, (rule_id, group) in enumerate(_group_findings(findings)[severity], start=1):
        first = group[0]
        rule_data = rule_map.get(rule_id)
        properties = [
            [
                Paragraph("SEVERITY", label),
                Paragraph("UPGRADE IMPACT", label),
                Paragraph("OCCURRENCES", label),
            ],
            [
                Paragraph(escape(severity.title()), body),
                Paragraph(escape(CATEGORY_LABELS[first.category]), body),
                Paragraph(str(len(group)), body),
            ],
        ]
        card = Table(properties, colWidths=[50 * 2.83, 70 * 2.83, 45 * 2.83])
        card.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f6f8fa")),
                    ("BOX", (0, 0), (-1, -1), 0.25, colors.HexColor("#d0d7de")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d0d7de")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        out.append(
            KeepTogether(
                [
                    Paragraph(
                        f'<font color="{color}"><b>Finding {number:02d}</b></font> - '
                        f"{escape(titles.get(rule_id, rule_id))}",
                        rule,
                    ),
                    Paragraph(
                        f"<b>Rule:</b> {escape(rule_id)} &nbsp;&nbsp; <b>Status:</b> {status}",
                        label,
                    ),
                    card,
                    Spacer(1, 5),
                ]
            )
        )
        out.extend(
            [
                Paragraph("<b>What is the problem?</b>", body),
                Paragraph(escape(first.message), body),
                Paragraph("<b>Recommended review</b>", body),
                Paragraph(escape(first.replacement), body),
                Paragraph("<b>Affected code</b>", body),
                Paragraph(escape(first.snippet), code),
                Paragraph("<b>Affected locations</b>", body),
                _location_table(group, label, location_code),
            ]
        )
        if rule_data and rule_data.references:
            references = "<br/>".join(escape(reference) for reference in rule_data.references)
            out.append(Paragraph(f"<b>References</b><br/>{references}", label))
        out.extend(
            [
                Spacer(1, 7),
                HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#d0d7de")),
                Spacer(1, 5),
            ]
        )
    return out


def _location_table(group: list[Finding], label: object, code: object) -> object:
    """Build the all-locations table for a single rule group."""
    from reportlab.lib import colors
    from reportlab.platypus import Paragraph, Table, TableStyle

    rows: list[list[object]] = [
        [
            Paragraph("FILE", label),
            Paragraph("LINE", label),
            Paragraph("CODE / TECHNICAL CONTEXT", label),
        ]
    ]
    for finding in group:
        content = escape(finding.snippet)
        if finding.detail:
            content += f"<br/><font color='#57606a'>Context: {escape(finding.detail)}</font>"
        rows.append(
            [
                Paragraph(escape(finding.file), code),
                Paragraph(str(finding.line), code),
                Paragraph(content, code),
            ]
        )
    table = Table(rows, colWidths=[60 * 2.83, 18 * 2.83, 87 * 2.83], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f6f8fa")),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d0d7de")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _action_plan(
    findings: list[Finding], titles: dict[str, str], body: object, centered: object
) -> list[object]:
    """Build a prioritized action table from the actual grouped findings."""
    from reportlab.lib import colors
    from reportlab.platypus import Paragraph, Table, TableStyle

    priorities = {"error": "P1", "warning": "P2", "info": "P3"}
    rows: list[list[object]] = [
        [
            Paragraph("PRIORITY", body),
            Paragraph("ACTION", body),
            Paragraph("FINDINGS", body),
            Paragraph("STATUS", body),
        ]
    ]
    for severity in SEVERITIES:
        for rule_id, group in _group_findings(findings)[severity]:
            rows.append(
                [
                    Paragraph(priorities[severity], centered),
                    Paragraph(escape(titles.get(rule_id, rule_id)), body),
                    Paragraph(str(len(group)), centered),
                    Paragraph("Pending review", centered),
                ]
            )
    if len(rows) == 1:
        rows.append(
            [
                Paragraph("-", centered),
                Paragraph("No rule findings", body),
                Paragraph("0", centered),
                Paragraph("Complete", centered),
            ]
        )
    table = Table(rows, colWidths=[25 * 2.83, 100 * 2.83, 25 * 2.83, 35 * 2.83], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2742")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d0d7de")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return [table]


def _group_findings(findings: list[Finding]) -> dict[str, list[tuple[str, list[Finding]]]]:
    """Return findings grouped by severity then rule in a stable order."""
    grouped: dict[str, dict[str, list[Finding]]] = {severity: {} for severity in SEVERITIES}
    for finding in findings:
        grouped[finding.severity].setdefault(finding.rule_id, []).append(finding)
    return {
        severity: [
            (rule_id, sorted(group, key=lambda item: (item.file, item.line)))
            for rule_id, group in sorted(grouped[severity].items())
        ]
        for severity in SEVERITIES
    }


def _footer(app_name: str) -> Callable[[object, object], None]:
    """Return a footer callback with the application name and page number."""

    def draw(canvas: object, document: object) -> None:
        """Draw one footer on each PDF page."""
        from reportlab.lib import colors
        from reportlab.lib.units import mm

        canvas.setStrokeColor(colors.HexColor("#d0d7de"))  # type: ignore[attr-defined]
        canvas.line(15 * mm, 13 * mm, 195 * mm, 13 * mm)  # type: ignore[attr-defined]
        canvas.setFillColor(colors.HexColor("#57606a"))  # type: ignore[attr-defined]
        canvas.setFont("Helvetica", 8)  # type: ignore[attr-defined]
        canvas.drawString(15 * mm, 8 * mm, f"T-MINUS - {app_name}")  # type: ignore[attr-defined]
        canvas.drawRightString(195 * mm, 8 * mm, f"Page {document.page}")  # type: ignore[attr-defined]

    return draw
