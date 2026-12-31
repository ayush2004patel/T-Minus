"""Scan one client-side JavaScript file for removed fields and DocTypes."""

from __future__ import annotations

import re
from collections.abc import Iterable

from tminus.engine.js_refs import js_refs
from tminus.engine.models import Finding, Rule
from tminus.engine.pyparse import source_lines
from tminus.engine.ref_rules import apply_ref_rules

_JINJA_TAG = re.compile(rb"\{#.*?#\}|\{\{.*?\}\}|\{%.*?%\}", re.DOTALL)


def scan_js(source: bytes, filename: str, rules: Iterable[Rule]) -> tuple[list[Finding], bool]:
    """Findings for one JS file, and whether it had syntax errors (then only partly checked)."""
    fields, doctypes, has_errors = js_refs(source)
    lines = source_lines(source.decode("utf-8", "replace"))
    return apply_ref_rules(rules, fields, doctypes, filename, lines), has_errors


def _blank_tag(tag: re.Match[bytes]) -> bytes:
    """Same-sized filler for a Jinja tag: a name for {{ expression }}, else spaces."""
    first, *rest = tag.group().split(b"\n")
    filler = b"_" if first.startswith(b"{{") else b" "
    return b"\n".join([filler * len(first), *(b" " * len(line) for line in rest)])


def scan_js_template(
    source: bytes, filename: str, rules: Iterable[Rule]
) -> tuple[list[Finding], int] | None:
    """Findings for JavaScript that Frappe renders with Jinja first, and its number of tags.

    None if the code without its tags is still not valid JavaScript.
    """
    code, tags = _JINJA_TAG.subn(_blank_tag, source)
    fields, doctypes, has_errors = js_refs(code)
    if not tags or has_errors:
        return None
    lines = source_lines(source.decode("utf-8", "replace"))
    return apply_ref_rules(rules, fields, doctypes, filename, lines), tags
