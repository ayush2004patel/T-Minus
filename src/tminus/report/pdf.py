"""Create a paginated A4 PDF version of a T-MINUS scan report."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import date
from html import escape
from io import BytesIO
from itertools import groupby
from typing import Any

from reportlab.graphics.shapes import Drawing, Rect, String  # type: ignore[import-untyped]
from reportlab.lib.colors import HexColor, white  # type: ignore[import-untyped]
from reportlab.lib.pagesizes import A4  # type: ignore[import-untyped]
from reportlab.lib.styles import ParagraphStyle  # type: ignore[import-untyped]
from reportlab.lib.units import mm  # type: ignore[import-untyped]
from reportlab.pdfgen.canvas import Canvas  # type: ignore[import-untyped]
from reportlab.platypus import (  # type: ignore[import-untyped]
    CondPageBreak,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from tminus.engine.models import Finding, Rule, ScanResult
from tminus.report.render import (
    ALERT_ITEMS,
    CATEGORY_LABELS,
    CHECKLIST,
    NAVY,
    OK_COLOR,
    PRIORITIES,
    SEVERITIES,
    SEVERITY_COLORS,
    SEVERITY_HEADINGS,
    SEVERITY_TINTS,
    group_findings,
    incomplete_text,
    limitations,
    link_urls,
    next_steps,
    not_checked_lines,
    report_metadata,
    report_status,
    report_summary,
    rule_facts,
)

MARGIN = 16 * mm
WIDTH = A4[0] - 2 * MARGIN  # usable width; every table adds up to this
MUTED = "#57606a"
BORDER = HexColor("#d0d7de")
PALE = HexColor("#f6f8fa")
LONG_SNIPPET = 400  # characters; longer code may be split over pages
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")

BODY = ParagraphStyle("Body", fontName="Helvetica", fontSize=9.5, leading=13.5, spaceAfter=4)
SMALL = ParagraphStyle("Small", BODY, fontSize=8, leading=11, textColor=MUTED, spaceAfter=2)
ITEM = ParagraphStyle("Item", BODY, leftIndent=14, bulletIndent=3, spaceAfter=3)
SECTION = ParagraphStyle(
    "Section",
    BODY,
    fontName="Helvetica-Bold",
    fontSize=15,
    leading=19,
    textColor=NAVY,
    spaceBefore=16,
    spaceAfter=7,
    keepWithNext=1,
)
SUBHEAD = ParagraphStyle(
    "Subhead", BODY, fontName="Helvetica-Bold", spaceBefore=7, spaceAfter=2, keepWithNext=1
)
CELL = ParagraphStyle("Cell", BODY, fontSize=9, leading=12, spaceAfter=0)
HEAD_CELL = ParagraphStyle("HeadCell", CELL, fontName="Helvetica-Bold", textColor=white)
COUNT = ParagraphStyle("Count", CELL, fontName="Helvetica-Bold", fontSize=20, leading=25)
RULE_TITLE = ParagraphStyle("RuleTitle", CELL, fontName="Helvetica-Bold", fontSize=11, leading=14.5)
# wordWrap="CJK" lets paths and code break at any character, so nothing runs off the page
FILE = ParagraphStyle(
    "File",
    BODY,
    fontName="Courier-Bold",
    fontSize=8,
    leading=11,
    spaceBefore=6,
    spaceAfter=3,
    wordWrap="CJK",
    keepWithNext=1,
)
CODE = ParagraphStyle(
    "Code",
    BODY,
    fontName="Courier",
    fontSize=8,
    leading=10.5,
    leftIndent=40,
    rightIndent=3,
    backColor=PALE,
    borderPadding=(2, 3, 2, 3),
    bulletFontName="Courier",
    bulletFontSize=8,
    bulletColor=MUTED,
    spaceBefore=3,
    spaceAfter=5,
    wordWrap="CJK",
)
CODE_WITH_CONTEXT = ParagraphStyle("CodeWithContext", CODE, keepWithNext=1)
CONTEXT = ParagraphStyle("Context", SMALL, leftIndent=40, spaceAfter=6)

GRID = [
    ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
    ("INNERGRID", (0, 0), (-1, -1), 0.25, BORDER),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("LEFTPADDING", (0, 0), (-1, -1), 7),
    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ("TOPPADDING", (0, 0), (-1, -1), 5),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
]


def render_pdf(
    result: ScanResult,
    target: str,
    rules: Sequence[Rule] = (),
    app_name: str | None = None,
    scanned_on: date | None = None,
) -> bytes:
    """Return a paginated PDF with the same content and order as the HTML report."""
    rule_map = {rule.id: rule for rule in rules}
    groups = group_findings(result.findings)
    facts = report_metadata(result, target, app_name, scanned_on)
    story: list[Any] = [
        *_title_block(target, facts),
        Paragraph("Executive summary", SECTION),
        *_summary(result, target),
    ]
    if result.findings:
        # the table may start here and continue on the next page, so do not keep it with its heading
        table_section = ParagraphStyle("TableSection", SECTION, keepWithNext=0)
        story.append(CondPageBreak(40 * mm))
        story.append(Paragraph("Findings overview and action plan", table_section))
        story.extend(_overview(result, groups, rule_map))
        story.append(Paragraph("Detailed findings", SECTION))
        for severity in SEVERITIES:
            heading = [_severity_heading(severity)]  # kept on one page with the first rule
            for rule_id, group in groups[severity]:
                story.extend(_rule_group(severity, rule_id, group, rule_map.get(rule_id), heading))
                heading = []
    box = '<font name="ZapfDingbats">\u274f</font>'
    checklist = [Paragraph(f"{box}&nbsp; {item}", BODY) for item in CHECKLIST]
    story.append(KeepTogether([Paragraph("Upgrade readiness checklist", SECTION), *checklist]))
    story.append(Paragraph("Scan coverage and limitations", SECTION))
    story.append(Paragraph(limitations(result), BODY))
    if result.incomplete:
        story.append(Paragraph("Incomplete: could not be fully checked", SUBHEAD))
        story.extend(_bullets(result.incomplete))
    story.append(Paragraph("Not checked", SUBHEAD))
    story.extend(_bullets(not_checked_lines(result)))

    stream = BytesIO()
    document = SimpleDocTemplate(
        stream,
        pagesize=A4,
        leftMargin=MARGIN - 6,  # the frame adds 6 points of padding on each side
        rightMargin=MARGIN - 6,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=f"{_drawable(facts[0][1])} - T-MINUS upgrade compatibility report",
        author="T-MINUS",
    )
    footer = f"T-MINUS | {facts[0][1]} | v15 to {target} | {facts[2][1]}"
    document.build(story, canvasmaker=_canvas_with_footer(_drawable(footer)))
    return stream.getvalue()


def _drawable(text: str) -> str:
    """Show characters the built-in PDF fonts lack as escapes instead of black boxes."""
    text = text.expandtabs(4).encode("cp1252", "backslashreplace").decode("cp1252")
    return _CONTROL.sub(lambda m: f"\\x{ord(m[0]):02x}", text)


def _text(text: str) -> str:
    """Escape text from the scan or a rule for use in a Paragraph."""
    return escape(_drawable(text))


def _code(text: str) -> str:
    """Escape code and keep its line breaks and repeated spaces."""
    return _text(text).replace("  ", "\xa0 ").replace("\n", "<br/>")


def _bullets(lines: Sequence[str]) -> list[Any]:
    """A plain bulleted list."""
    return [Paragraph(_text(line), ITEM, bulletText="\u2022") for line in lines]


def _title_block(target: str, facts: Sequence[tuple[str, str]]) -> list[Any]:
    """Navy title band and the metadata grid below it."""
    title = ParagraphStyle("Title", HEAD_CELL, fontSize=21, leading=27)
    subtitle = ParagraphStyle("Subtitle", CELL, fontSize=10, leading=14, textColor="#c9d6e4")
    band = Table(
        [
            [Paragraph("Upgrade Compatibility Report", title)],
            [Paragraph(f"T-MINUS | Frappe / ERPNext v15 to {_text(target)}", subtitle)],
        ],
        colWidths=[WIDTH],
    )
    band.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), HexColor(NAVY)),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (-1, 0), 14),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 14),
            ]
        )
    )
    cells = [
        [
            Paragraph(label.upper(), SMALL),
            Paragraph(f"<b>{_text(value)}</b>", ParagraphStyle("Fact", CELL, wordWrap="CJK")),
        ]
        for label, value in facts
    ]
    grid = Table([cells[:3], cells[3:]], colWidths=[WIDTH / 3] * 3)
    grid.setStyle(TableStyle([*GRID, ("BACKGROUND", (0, 0), (-1, -1), PALE)]))
    return [band, Spacer(1, 8), grid]


def _summary(result: ScanResult, target: str) -> list[Any]:
    """Result, severity counts, what could not be checked, and next steps."""
    tone, status = report_status(result)
    color = SEVERITY_COLORS.get(tone, OK_COLOR)
    big = ParagraphStyle("Status", BODY, fontName="Helvetica-Bold", fontSize=12, spaceAfter=8)
    out: list[Any] = [Paragraph(f'<font color="{color}">{status}</font>', big)]
    if result.incomplete:
        out.extend([_incomplete_alert(result), Spacer(1, 9)])
    counts: Counter[str] = Counter(finding.severity for finding in result.findings)
    cards = [
        [Paragraph(str(counts[s]), COUNT), Paragraph(SEVERITY_HEADINGS[s][0], CELL)]
        for s in SEVERITIES
    ]
    cards.append([Paragraph(str(len(result.findings)), COUNT), Paragraph("Total", CELL)])
    table = Table([cards], colWidths=[WIDTH / 4] * 4)
    fills = [HexColor(SEVERITY_TINTS[s]) for s in SEVERITIES] + [PALE]
    lines = [HexColor(SEVERITY_COLORS[s]) for s in SEVERITIES] + [HexColor(MUTED)]
    style = list(GRID)
    for column, (fill, line) in enumerate(zip(fills, lines, strict=True)):
        style.append(("BACKGROUND", (column, 0), (column, 0), fill))
        style.append(("LINEABOVE", (column, 0), (column, 0), 3, line))
    table.setStyle(TableStyle(style))
    out.extend([table, Spacer(1, 9)])
    out.extend(Paragraph(_text(line), BODY) for line in report_summary(result, target))
    out.append(Paragraph("Recommended next steps", SUBHEAD))
    out.extend(
        Paragraph(step, ITEM, bulletText=f"{number}.")
        for number, step in enumerate(next_steps(result), start=1)
    )
    return out


def _incomplete_alert(result: ScanResult) -> Any:
    """Highlighted box naming the first items that could not be checked."""
    lines = [Paragraph(f"<b>{_text(incomplete_text(result))}</b>", BODY)]
    # shortened, so the box always fits on a page; the last section has the full text
    shown = (n if len(n) <= LONG_SNIPPET else f"{n[:LONG_SNIPPET]}..." for n in result.incomplete)
    lines += _bullets([note for note, _ in zip(shown, range(ALERT_ITEMS), strict=False)])
    lines.append(Paragraph("See Scan coverage and limitations for the full list.", SMALL))
    return _bar_box(lines, "warning", SEVERITY_TINTS["warning"])


def _bar_box(content: list[Any], severity: str, fill: str) -> Any:
    """A filled box with a thick severity-colored bar on its left."""
    box = Table([[content]], colWidths=[WIDTH])
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), HexColor(fill)),
                ("LINEBEFORE", (0, 0), (0, -1), 4, HexColor(SEVERITY_COLORS[severity])),
                ("LEFTPADDING", (0, 0), (-1, -1), 11),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return box


def _overview(
    result: ScanResult,
    groups: Mapping[str, list[tuple[str, list[Finding]]]],
    rule_map: Mapping[str, Rule],
) -> list[Any]:
    """Prioritized table of rules, linked to their details, and the impact categories."""
    header = ("Priority", "Compatibility issue", "Severity", "Findings", "Status")
    rows = [[Paragraph(name, HEAD_CELL) for name in header]]
    for severity in SEVERITIES:
        for rule_id, group in groups[severity]:
            title = rule_map[rule_id].title if rule_id in rule_map else rule_id
            name = f'<font color="{SEVERITY_COLORS[severity]}"><b>{severity.title()}</b></font>'
            link = f'<a href="#{severity}-{_text(rule_id)}" color="#0969da">{_text(title)}</a>'
            texts = (PRIORITIES[severity], link, name, str(len(group)), "Pending review")
            rows.append([Paragraph(text, CELL) for text in texts])
    total = f"<b>{len(result.findings)}</b>"
    rows.append([Paragraph(text, CELL) for text in ("", "<b>Total</b>", "", total, "")])
    widths = [48, WIDTH - 48 - 58 - 56 - 82, 58, 56, 82]
    table = Table(rows, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                *GRID,
                ("BACKGROUND", (0, 0), (-1, 0), HexColor(NAVY)),
                ("BACKGROUND", (0, -1), (-1, -1), PALE),
            ]
        )
    )
    counts: Counter[str] = Counter(finding.category for finding in result.findings)
    active = [(label, counts[key]) for key, label in CATEGORY_LABELS.items() if counts[key]]
    chart = Drawing(WIDTH, 17 * len(active))
    highest = max(count for _, count in active)
    for row, (label, count) in enumerate(reversed(active)):
        y = 17 * row + 4
        bar = 320 * count / highest
        chart.add(String(0, y + 1, label, fontSize=9, fillColor=HexColor("#1f2328")))
        chart.add(Rect(120, y, bar, 9, fillColor=HexColor("#54708f"), strokeColor=None))
        chart.add(String(126 + bar, y + 1, str(count), fontSize=9, fillColor=HexColor(MUTED)))
    heading = Paragraph("Findings by upgrade impact", SUBHEAD)
    return [table, Spacer(1, 6), KeepTogether([heading, chart])]


def _severity_heading(severity: str) -> Any:
    """Colored heading that starts the findings of one severity."""
    name, _, guidance = SEVERITY_HEADINGS[severity]
    style = ParagraphStyle("Severity", SUBHEAD, fontSize=12.5, leading=16, spaceAfter=6)
    return Paragraph(
        f'<font color="{SEVERITY_COLORS[severity]}">{name}</font> '
        f'<font name="Helvetica" size="9" color="{MUTED}">&nbsp;{_text(guidance)}</font>',
        style,
    )


def _rule_group(
    severity: str, rule_id: str, group: list[Finding], rule: Rule | None, heading: list[Any]
) -> list[Any]:
    """One rule: explanation and fix once, then every location grouped by file."""
    first = group[0]
    key = f"{severity}-{_text(rule_id)}"
    count = f"{len(group)} location{'' if len(group) == 1 else 's'}"
    facts = " | ".join(f"{label}: {_text(value)}" for label, value in rule_facts(first, rule))
    title = [
        Paragraph(f'<a name="{key}"/>{_text(rule.title if rule else rule_id)}', RULE_TITLE),
        Paragraph(
            f"Rule: {_text(rule_id)} | {severity.title()} | {count} | "
            f"Status: {SEVERITY_HEADINGS[severity][1]}<br/>{facts}",
            SMALL,
        ),
    ]
    out: list[Any] = [
        KeepTogether(
            [
                *heading,
                _bar_box(title, severity, SEVERITY_TINTS[severity]),
                Paragraph("Compatibility issue", SUBHEAD),
                Paragraph(_text(first.message), BODY),
                Paragraph("Recommended fix", SUBHEAD),
                Paragraph(_text(first.replacement), BODY),
            ]
        ),
        Paragraph("Affected locations", SUBHEAD),
    ]
    for file, findings in groupby(group, key=lambda f: f.file):
        out.append(Paragraph(_text(file), FILE))
        for finding in findings:
            keep = finding.detail and len(finding.snippet) <= LONG_SNIPPET
            style = CODE_WITH_CONTEXT if keep else CODE
            out.append(Paragraph(_code(finding.snippet), style, bulletText=str(finding.line)))
            if finding.detail:
                out.append(Paragraph(f"Context: {_text(finding.detail)}", CONTEXT))
    if rule is not None and rule.references:
        out.append(Paragraph("References", SUBHEAD))
        out.extend(Paragraph(link_urls(_drawable(ref)), SMALL) for ref in rule.references)
    out.append(Spacer(1, 14))
    return out


def _canvas_with_footer(text: str) -> type[Any]:
    """Return a canvas class that writes `Page x of y` once the page count is known."""

    class FooterCanvas(Canvas):  # type: ignore[misc]
        """Canvas that keeps each page open until the document is saved."""

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            """Start without any finished pages."""
            super().__init__(*args, **kwargs)
            self._pages: list[dict[str, Any]] = []

        def showPage(self) -> None:  # noqa: N802  (reportlab's name)
            """Remember the page instead of writing it."""
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self) -> None:
            """Add the footer to every page, then write the file."""
            for page in self._pages:
                self.__dict__.update(page)
                self._draw_footer(len(self._pages))
                super().showPage()
            super().save()

        def _draw_footer(self, total: int) -> None:
            """Draw the report name, shortened to fit, and the page number."""
            self.setStrokeColor(BORDER)
            self.line(MARGIN, 14 * mm, A4[0] - MARGIN, 14 * mm)
            self.setFillColor(HexColor(MUTED))
            self.setFont("Helvetica", 8)
            name = text
            while self.stringWidth(name, "Helvetica", 8) > WIDTH - 80:
                name = f"{name[:-4]}..." if name.endswith("...") else f"{name[:-3]}..."
            self.drawString(MARGIN, 9 * mm, name)
            page = f"Page {self._pageNumber} of {total}"
            self.drawRightString(A4[0] - MARGIN, 9 * mm, page)

    return FooterCanvas
