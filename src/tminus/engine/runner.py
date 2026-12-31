"""Walk a path and run the scanners over it."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from tminus.engine.models import Finding, Rule, ScanResult
from tminus.engine.paths import find_files, is_regular_file
from tminus.engine.pyparse import TOO_DEEP
from tminus.engine.scanners.hooks import scan_hooks
from tminus.engine.scanners.js_ast import scan_js, scan_js_template
from tminus.engine.scanners.packaging import scan_packaging
from tminus.engine.scanners.print_format import scan_print_formats
from tminus.engine.scanners.python_ast import scan_source


def iter_python_files(root: Path, failures: list[str] | None = None) -> Iterator[Path]:
    """Yield .py files under root, skipping build and environment folders."""
    if root.is_file():
        if root.suffix == ".py":
            yield root
        return
    for path in find_files(root, "*.py", failures):
        if is_regular_file(path, failures):
            yield path


def iter_js_files(root: Path, failures: list[str] | None = None) -> Iterator[Path]:
    """Yield .js files under root, skipping build folders and minified files.

    `*.bundle.js` is a Frappe source entry point; its built copy is in the skipped public/dist.
    """
    candidates = [root] if root.is_file() else find_files(root, "*.js", failures)
    for path in candidates:
        if path.suffix != ".js" or path.name.endswith(".min.js"):
            continue
        if is_regular_file(path, failures):
            yield path


def scan_path(root: Path, rules: list[Rule]) -> ScanResult:
    """Scan a file or folder; files that cannot be read or parsed make the result incomplete."""
    if not root.exists():
        raise FileNotFoundError(str(root))
    findings: list[Finding] = []
    notes: list[str] = []  # known limits of the analysis
    failures: list[str] = []  # files that should have been checked but were not
    count = 0
    for path in iter_python_files(root, failures):  # pass 1: per-file rules
        try:
            source = path.read_text(encoding="utf-8")
            findings.extend(scan_source(source, str(path), rules))
            count += 1
        except (UnicodeDecodeError, OSError) as exc:  # unreadable file
            failures.append(f"{path}: cannot read ({exc.__class__.__name__})")
        except SyntaxError as exc:  # not valid Python for this interpreter
            failures.append(f"{path}: syntax error at line {exc.lineno}")
        except TOO_DEEP:
            failures.append(f"{path}: too deeply nested to check")
    hook_findings, hook_notes = scan_hooks(root, rules, failures)  # pass 2: hook rules
    findings.extend(hook_findings)
    notes.extend(hook_notes)

    for js_path in iter_js_files(root, failures):  # pass 3: client-side JavaScript
        try:
            code = js_path.read_bytes()
            js_findings, has_errors = scan_js(code, str(js_path), rules)
            template = scan_js_template(code, str(js_path), rules) if has_errors else None
        except OSError as exc:
            failures.append(f"{js_path}: cannot read ({exc.__class__.__name__})")
            continue
        except TOO_DEEP:
            failures.append(f"{js_path}: too deeply nested to check")
            continue
        findings.extend(js_findings)
        count += 1
        if template is not None:  # all JavaScript was checked, the expressions in it were not
            template_findings, tags = template
            findings.extend(f for f in template_findings if f not in js_findings)
            notes.append(f"{js_path}: Jinja template, {tags} Jinja tag(s) in it not checked")
        elif has_errors:  # tree-sitter still returns a partial tree
            failures.append(f"{js_path}: JavaScript syntax errors, only partly checked")

    # pass 4: print formats
    pf_findings, pf_notes, pf_count = scan_print_formats(root, rules, failures)
    findings.extend(pf_findings)
    notes.extend(pf_notes)

    # pass 5: app packaging
    pkg_findings, pkg_notes, pkg_count = scan_packaging(root, rules, failures)
    findings.extend(pkg_findings)
    notes.extend(pkg_notes)
    count += pf_count + pkg_count
    if count == 0:  # wrong path, unsupported file type, or nothing could be read
        failures.append(f"{root}: nothing was checked, no readable source file found")
    return ScanResult(
        findings=findings, skipped=failures + notes, incomplete=failures, files_scanned=count
    )
