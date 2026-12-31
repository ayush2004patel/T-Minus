"""Tests for the structure of the HTML and PDF reports."""

from __future__ import annotations

import base64
import re
import zlib
from datetime import date

import pytest

from tminus.engine.loader import load_rules
from tminus.engine.models import Finding, ScanResult
from tminus.report.pdf import render_pdf
from tminus.report.render import render_html

RULES = load_rules("v16")
RULE = next(rule for rule in RULES if rule.id == "v16-removed-python-stdlib")
DAY = date(2026, 1, 2)


def _finding(file: str, line: int, snippet: str = "import imp", detail: str = "") -> Finding:
    """One finding of the removed-stdlib rule."""
    return Finding.from_rule(RULE, file, line, snippet, detail)


def _pdf_text(data: bytes) -> str:
    """The text drawn in a reportlab PDF, without the breaks between lines."""
    out = b""
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.DOTALL):
        out += zlib.decompress(base64.a85decode(b"<~" + match.group(1).strip(), adobe=True))
    return "".join(re.findall(r"\((.*?)\) Tj", out.decode("latin-1")))


def _render(fmt: str, result: ScanResult) -> str:
    """The text of one report format."""
    if fmt == "html":
        return render_html(result, "v16", RULES, "shop", DAY)
    return _pdf_text(render_pdf(result, "v16", RULES, "shop", DAY))


@pytest.mark.parametrize("fmt", ["html", "pdf"])
def test_rule_is_explained_once_with_every_location(fmt: str) -> None:
    """Findings of one rule share the explanation; each file, line and snippet is listed."""
    findings = [_finding(f"mod_{n}.py", 700 + n, f"import imp{n}", f"note{n}") for n in range(4)]
    note = "broken.py: bad"
    text = _render(fmt, ScanResult(findings=findings, skipped=[note], incomplete=[note]))
    assert "2 January 2026" in text
    assert "INCOMPLETE: 1 item" in text
    assert text.count("Recommended fix") == 1
    assert text.count("Python removed this standard library module") == 1
    for n in range(4):
        for part in (f"mod_{n}.py", str(700 + n), f"import imp{n}", f"note{n}"):
            assert part in text


def test_html_report_loads_nothing_from_the_network() -> None:
    """The page has no linked scripts, styles, images or fonts."""
    html = render_html(ScanResult(findings=[_finding("a.py", 1)]), "v16", RULES)
    assert not re.search(r"<link|<img|<iframe|\ssrc=|@import|url\(", html)


def test_pdf_splits_text_longer_than_a_page() -> None:
    """Very long code, context, paths and notes are split over pages, complete and numbered."""
    findings = [_finding("dir/" * 200 + "a.py", 1, "x" * 20_000, "y" * 9_000)]
    notes = ["z" * 9_000]
    result = ScanResult(findings=findings, skipped=notes, incomplete=notes)
    text = _pdf_text(render_pdf(result, "v16", RULES, "n" * 300, DAY))
    assert text.count("x") >= 20_000
    assert text.count("y") >= 9_000
    assert text.count("z") >= 9_000
    pages = [int(total) for total in re.findall(r"Page \d+ of (\d+)", text)]
    assert pages == [len(pages)] * len(pages)
    assert len(pages) > 5


def test_pdf_shows_characters_its_fonts_lack_as_escapes() -> None:
    """Text outside the built-in fonts and control characters stay readable."""
    text = _pdf_text(render_pdf(ScanResult(findings=[_finding("a.py", 1, "'₹' \x00")]), "v16"))
    assert "u20b9" in text
    assert "x00" in text
