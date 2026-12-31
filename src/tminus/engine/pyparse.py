"""Parse Python source without printing warnings about the code being scanned."""

from __future__ import annotations

import ast
import re
import warnings

# Raised for code nested too deeply: MemoryError is how CPython reports a parser stack overflow.
TOO_DEEP = (RecursionError, MemoryError)


def source_lines(source: str) -> list[str]:
    """Lines as the parsers count them; str.splitlines also splits at form feeds and others."""
    return re.split(r"\r\n|\r|\n", source)


def parse(source: str, filename: str = "<unknown>") -> ast.Module:
    """ast.parse that stays quiet about the scanned code (for example an invalid `\\s` escape)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return ast.parse(source, filename=filename)
