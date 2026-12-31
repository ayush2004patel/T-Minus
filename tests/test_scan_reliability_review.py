"""Regressions from the independent review of batch 1 (B-1, N-1 to N-7, O-1 to O-3)."""

import json
import os
import signal
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tminus.cli.main import app
from tminus.engine.data_check import Database, SiteDatabase, _parse_xml_rows, check_site_data
from tminus.engine.loader import load_rules
from tminus.engine.models import ScanResult
from tminus.engine.runner import scan_path

runner = CliRunner()
RULES = load_rules("v16")
STDLIB = "v16-removed-python-stdlib"
FIELDS = "v16-erpnext-removed-or-renamed-fields"
COLLISION = "v16-custom-fields-collide-with-target-fields"
ASSET_JS = 'frappe.ui.form.on("Asset", {refresh(frm) { frm.doc.gross_purchase_amount; }});\n'
PYPROJECT = (
    '[project]\nname = "shop"\nrequires-python = ">=3.14"\n'
    '[tool.bench.frappe-dependencies]\nfrappe = ">=16.0.0,<17.0.0"\n'
)
TOO_DEEP_JSON = "[" * 200_000


@pytest.fixture(autouse=True)
def no_hang() -> Iterator[None]:
    """Fail, rather than wait forever, if a named pipe is opened."""

    def stop(*_: object) -> None:
        raise AssertionError("the scan is hanging")

    previous = signal.signal(signal.SIGALRM, stop)
    signal.alarm(30)
    yield
    signal.alarm(0)
    signal.signal(signal.SIGALRM, previous)


def _app(tmp_path: Path, code: str = "import imp\n") -> Path:
    """An app repository `shop` whose package holds hooks.py and mod.py."""
    package = tmp_path / "shop" / "shop"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "hooks.py").write_text("")
    (package / "mod.py").write_text(code)
    (package.parent / "pyproject.toml").write_text(PYPROJECT)
    return package.parent


def _print_format(root: Path, **values: str) -> Path:
    """Write a Quotation print format and return the path of its JSON file."""
    path = root / "shop" / "print_format" / "pf" / "pf.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"doctype": "Print Format", "doc_type": "Quotation", **values}))
    return path


def _files(result: ScanResult, rule_id: str = STDLIB) -> list[str]:
    """File names with a finding of one rule."""
    return [Path(f.file).name for f in result.findings if f.rule_id == rule_id]


def _scan(root: Path, *options: str) -> tuple[int, str]:
    """Run `tminus scan` and return its exit code and combined output."""
    result = runner.invoke(app, ["scan", str(root), "--target", "v16", *options])
    return result.exit_code, result.output


# ---- B-1 and N-1: --target-app ----


class SiteWithCustomField(Database):
    """A site with one Custom Field, Sample.new_field, and one saved script."""

    def table_exists(self, table: str) -> bool:
        """Only these two tables exist."""
        return table in ("Custom Field", "Server Script")

    def rows(self, query: str) -> list[tuple[str, ...]]:
        """Rows of the table named in the query."""
        if "Custom Field" in query:
            return [("Sample-new_field", "Sample", "new_field")]
        return [("old", "import imp\n")]


def _doctype(source: Path, name: str, text: str | bytes | None = None) -> Path:
    """Write core/doctype/<name>/<name>.json, a valid DocType unless text is given."""
    path = source / "frappe" / "core" / "doctype" / name / f"{name}.json"
    path.parent.mkdir(parents=True)
    if text is None:
        fields = [{"fieldname": "new_field"}]
        text = json.dumps({"doctype": "DocType", "name": name.title(), "fields": fields})
    path.write_bytes(text if isinstance(text, bytes) else text.encode())
    return path


def _rule_ids(result: ScanResult) -> set[str]:
    """The rules that have findings."""
    return {f.rule_id for f in result.findings}


def test_ordinary_json_in_target_source_is_ignored(tmp_path: Path) -> None:
    """Frappe and ERPNext ship lists such as test_records.json next to their DocTypes."""
    path = _doctype(tmp_path, "sample")
    (path.parent / "test_records.json").write_text("[]")
    (tmp_path / "frappe" / "word.json").write_text('"text"')
    (tmp_path / "package.json").write_text("{}")
    result = check_site_data(SiteWithCustomField(), RULES, [tmp_path])
    assert _rule_ids(result) == {COLLISION, STDLIB}
    assert result.incomplete == []
    assert not any(".json" in note for note in result.skipped)


BAD_JSON: list[str | bytes] = ["<<<<<<< HEAD\n{}", b'{"a": "\xe9"}', TOO_DEEP_JSON]


@pytest.mark.parametrize(
    "text",
    [
        *BAD_JSON,
        "[]",
        "{}",
        '{"doctype": "DocType", "name": "Broken"}',
        '{"doctype": "DocType", "name": "Broken", "fields": [3]}',
    ],
    ids=["conflict", "latin1", "deep", "list", "not-doctype", "no-fields", "bad-field"],
)
def test_unusable_target_doctype_is_incomplete(tmp_path: Path, text: str | bytes) -> None:
    """A broken DocType could hide a collision; the other results are kept."""
    _doctype(tmp_path, "sample")
    bad = _doctype(tmp_path, "broken", text)
    result = check_site_data(SiteWithCustomField(), RULES, [tmp_path])
    assert _rule_ids(result) == {COLLISION, STDLIB}
    assert [str(bad) in note for note in result.incomplete] == [True]


@pytest.mark.parametrize("text", BAD_JSON, ids=["conflict", "latin1", "deep"])
def test_unreadable_other_target_json_is_only_a_note(tmp_path: Path, text: str | bytes) -> None:
    """JSON that is not where DocTypes live is listed without failing the check."""
    _doctype(tmp_path, "sample")
    other = tmp_path / "frappe" / "other.json"
    other.write_bytes(text if isinstance(text, bytes) else text.encode())
    result = check_site_data(SiteWithCustomField(), RULES, [tmp_path])
    assert _rule_ids(result) == {COLLISION, STDLIB}
    assert result.incomplete == []
    assert any(str(other) in note for note in result.skipped)


def test_target_pipe_and_broken_link_are_reported_not_opened(tmp_path: Path) -> None:
    """Neither a named pipe nor a dangling link stops the check."""
    _doctype(tmp_path, "sample")
    pipe, link = _doctype(tmp_path, "pipe"), _doctype(tmp_path, "link")
    pipe.unlink()
    os.mkfifo(pipe)
    link.unlink()
    link.symlink_to("missing")
    result = check_site_data(SiteWithCustomField(), RULES, [tmp_path])
    assert COLLISION in _rule_ids(result)
    assert len(result.incomplete) == 2
    assert all("not a readable regular file" in note for note in result.incomplete)


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read every file")
def test_target_doctype_without_permission_is_incomplete(tmp_path: Path) -> None:
    """A DocType file that cannot be opened is named."""
    _doctype(tmp_path, "sample")
    locked = _doctype(tmp_path, "locked")
    locked.chmod(0)
    result = check_site_data(SiteWithCustomField(), RULES, [tmp_path])
    assert COLLISION in _rule_ids(result)
    assert [str(locked) in note for note in result.incomplete] == [True]


def test_each_target_app_must_contain_doctypes(tmp_path: Path) -> None:
    """A wrong folder is named, even when another target app is fine."""
    good, wrong = tmp_path / "good", tmp_path / "wrong"
    _doctype(good, "sample")
    wrong.mkdir()
    (wrong / "package.json").write_text("{}")
    result = check_site_data(SiteWithCustomField(), RULES, [good, wrong])
    assert COLLISION in _rule_ids(result)
    assert [str(wrong) in note for note in result.incomplete] == [True]
    alone = check_site_data(SiteWithCustomField(), RULES, [wrong])
    assert alone.incomplete
    assert not any("needs at least one --target-app" in note for note in alone.skipped)


def test_data_exits_3_for_an_unusable_target_app(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The requested collision check did not run, so the command cannot succeed."""
    monkeypatch.setattr(SiteDatabase, "from_site", lambda _: SiteWithCustomField())
    command = ["data", str(tmp_path), "--target", "v16", "--restored-copy", "--fail-on", "never"]
    assert runner.invoke(app, command).exit_code == 0
    assert runner.invoke(app, [*command, "--target-app", str(tmp_path)]).exit_code == 3


# ---- N-2: baselines ----


@pytest.mark.parametrize("existing", [True, False])
def test_incomplete_scan_never_writes_a_baseline(tmp_path: Path, existing: bool) -> None:
    """The baseline file is left exactly as it was, and the bad file is named."""
    root = _app(tmp_path)
    baseline = tmp_path / "baseline.json"
    if existing:
        assert _scan(root, "--write-baseline", str(baseline))[0] == 0
    before = baseline.read_bytes() if existing else None
    (root / "shop" / "broken.py").write_text("print 'x'\n")
    for options in ([], ["--fail-on", "never"]):
        code, output = _scan(root, "--write-baseline", str(baseline), *options)
        assert code == 3
        assert "baseline not written" in output
        assert "broken.py" in output
        assert (baseline.read_bytes() if baseline.exists() else None) == before


# ---- N-3: counting ----


def test_unreadable_packaging_is_not_counted(tmp_path: Path) -> None:
    """An app in which nothing could be read has zero files scanned."""
    root = tmp_path / "app"
    (root / "shop").mkdir(parents=True)
    (root / "shop" / "hooks.py").write_text("def (\n")
    (root / "pyproject.toml").write_text("x = = 1\n")
    result = scan_path(root, RULES)
    assert result.files_scanned == 0
    assert any("nothing was checked" in note for note in result.incomplete)
    (root / "requirements.txt").write_text("requests\n")
    assert scan_path(root, RULES).files_scanned == 1


# ---- N-4: control characters in saved scripts ----


@pytest.mark.parametrize(
    "text", ["\x00", "\x01", "\x08", "\x0b", "\x0c", "\x1f", "\ufffe", "\ue000", "\ue000000b", "😀"]
)
def test_xml_rows_keep_every_character(text: str) -> None:
    """Characters that XML forbids survive, and so does the escape character itself."""
    value = f"a = 1{text}b"
    xml = f'<resultset><row><field name="x">{value}</field><field>&lt;</field></row></resultset>'
    assert _parse_xml_rows(xml) == [(value, "<")]


def test_control_character_does_not_shift_the_reported_line() -> None:
    """Only real newlines count as lines, for Python and for JavaScript."""

    class Scripts(SiteWithCustomField):
        """Two scripts with a vertical tab and a form feed before the finding."""

        def table_exists(self, table: str) -> bool:
            """Only the script tables exist."""
            return table in ("Server Script", "Client Script")

        def rows(self, query: str) -> list[tuple[str, ...]]:
            """The Python or the JavaScript script."""
            if "Client" in query:
                return [("js", "// a\x0bb\x0cc\n" + ASSET_JS)]
            return [("py", "# a\x0bb\x0cc\nimport imp\n")]

    result = check_site_data(Scripts(), RULES)
    assert result.incomplete == []
    assert [(f.line, f.snippet) for f in result.findings] == [
        (2, ASSET_JS.strip()),
        (2, "import imp"),
    ]


# ---- N-5: text that cannot be encoded ----


@pytest.mark.parametrize("fmt", ["text", "json", "html", "pdf", "sarif"])
@pytest.mark.parametrize("code", ["import imp\n", "print 'x'\n"])
def test_undecodable_file_name_is_reported(tmp_path: Path, fmt: str, code: str) -> None:
    """A Latin-1 file name with a finding or a failure does not lose the report."""
    root = _app(tmp_path)
    (root / "shop" / os.fsdecode(b"caf\xe9.py")).write_text(code)
    report = tmp_path / "report"
    exit_code, output = _scan(root, "--format", fmt, "--output", str(report), "--no-open")
    assert exit_code == (3 if "print" in code else 1), output
    if fmt != "pdf":
        text = report.read_text()
        assert "caf" in text
        assert "mod.py" in text
    if fmt == "text":
        assert "udce9" in _scan(root)[1]


def test_undecodable_file_name_works_with_baselines(tmp_path: Path) -> None:
    """The finding is hidden by a baseline and by a JSON report."""
    root = _app(tmp_path)
    (root / "shop" / os.fsdecode(b"caf\xe9.py")).write_text("import imp\n")
    baseline, report = tmp_path / "baseline.json", tmp_path / "report.json"
    assert _scan(root, "--write-baseline", str(baseline))[0] == 0
    assert _scan(root, "--format", "json", "--output", str(report))[0] == 1
    assert _scan(root, "--baseline", str(baseline))[0] == 0
    assert _scan(root, "--baseline", str(report))[0] == 0


def test_lone_surrogate_in_a_template_is_checked(tmp_path: Path) -> None:
    """Half an emoji in one expression does not lose the other expressions or files."""
    root = _app(tmp_path)
    _print_format(root, name="\ud83d", html="{{ '\ud83d' }}\n{{ doc.source }}")
    result = scan_path(root, RULES)
    assert _files(result) == ["mod.py"]
    assert _files(result, FIELDS) == ["pf.json"]
    assert result.incomplete == []
    assert _scan(root)[0] == 1


# ---- N-6: Jinja in JavaScript ----


@pytest.mark.parametrize(
    ("before", "tags"),
    [
        ("let a = {{ value | tojson }};\n", 1),
        ("{% if show %}\nrun();\n{% endif %}\n", 2),
        ("{# note\nmore #}\nlet a = {{ f(\n  x\n) }};\n", 2),
        ("{% if x -%}{{ x }}{%- endif %}\n", 3),
        ('{% include "shop/public/js/a.js" %}\n', 1),
    ],
)
def test_jinja_javascript_is_checked_and_its_tags_are_listed(
    tmp_path: Path, before: str, tags: int
) -> None:
    """The JavaScript is fully checked on its original lines; the tags are a known limit."""
    root = _app(tmp_path, "import json\n")
    (root / "shop" / "page.js").write_text(before + ASSET_JS)
    result = scan_path(root, RULES)
    assert [(f.line, f.snippet) for f in result.findings] == [
        (before.count("\n") + 1, ASSET_JS.strip())
    ]
    assert result.incomplete == []
    assert any(f"page.js: Jinja template, {tags} Jinja tag(s)" in n for n in result.limits)


@pytest.mark.parametrize(
    "code",
    [
        "function ( {{{ \n",
        "let a = {{ value }};\nfunction ( {\n",
        "let a = {{ value ;\n",
        "let a = {% if x %}1{% else %}2{% endif %};\n",  # the two branches cannot be combined
    ],
)
def test_malformed_javascript_stays_incomplete(tmp_path: Path, code: str) -> None:
    """Jinja tags do not excuse other syntax errors, and findings are kept."""
    root = _app(tmp_path, "import json\n")
    (root / "shop" / "page.js").write_text(ASSET_JS + code)
    result = scan_path(root, RULES)
    assert _files(result, FIELDS) == ["page.js"]
    assert len(result.incomplete) == 1
    assert "JavaScript syntax errors" in result.incomplete[0]


def test_valid_javascript_with_double_braces_has_no_jinja_note(tmp_path: Path) -> None:
    """Text that looks like Jinja inside valid JavaScript is not treated as a template."""
    root = _app(tmp_path, "import json\n")
    (root / "shop" / "page.js").write_text('let a = "{{ name }}"; {{ let b = 1; }}\n')
    assert scan_path(root, RULES).skipped == []


def test_jinja_in_a_client_script_is_a_syntax_error() -> None:
    """Frappe does not render saved Client Scripts, so Jinja in them is broken code."""

    class Scripts(SiteWithCustomField):
        """One Client Script with a Jinja tag."""

        def table_exists(self, table: str) -> bool:
            """Only Client Script exists."""
            return table == "Client Script"

        def rows(self, query: str) -> list[tuple[str, ...]]:
            """The script."""
            return [("js", "let a = {{ value }};\n")]

    assert len(check_site_data(Scripts(), RULES).incomplete) == 1


# ---- N-7: top-level packages ----


@pytest.mark.parametrize("name", ["build", "dist", "env"])
def test_top_level_package_with_an_output_name_is_scanned(tmp_path: Path, name: str) -> None:
    """`build/__init__.py` marks source, but a virtualenv is still excluded."""
    package = tmp_path / "repo" / name
    package.mkdir(parents=True)
    (package.parent / "setup.py").write_text("")
    (package / "mod.py").write_text("import imp\n")
    assert _files(scan_path(package.parent, RULES)) == []
    (package / "__init__.py").write_text("")
    assert _files(scan_path(package.parent, RULES)) == ["mod.py"]
    (package / "pyvenv.cfg").write_text("")
    assert _files(scan_path(package.parent, RULES)) == []


# ---- O-1: files that are not regular files ----


@pytest.mark.parametrize(
    "name",
    ["pyproject.toml", "setup.py", "requirements.txt", "package.json", "shop/hooks.py", "pf.html"],
)
@pytest.mark.parametrize("make", [os.mkfifo, lambda path: path.symlink_to("missing")])
def test_non_regular_file_is_incomplete(
    tmp_path: Path, name: str, make: Callable[[Path], None]
) -> None:
    """Each relevant pipe or dangling link is named once and never opened."""
    root = _app(tmp_path)
    if name == "requirements.txt":
        (root / "pyproject.toml").unlink()
    path = _print_format(root).with_suffix(".html") if name == "pf.html" else root / name
    path.unlink(missing_ok=True)
    make(path)
    result = scan_path(root, RULES)
    assert "mod.py" in _files(result)
    assert [str(path) in note for note in result.incomplete] == [True]
    assert not _files(result, "v16-app-frappe-bound-missing") or name == "requirements.txt"


# ---- O-2: one broken template does not hide another ----


@pytest.mark.parametrize("layout", [TOO_DEEP_JSON, "{not json"])
def test_broken_layout_keeps_html_findings(tmp_path: Path, layout: str) -> None:
    """Findings of the .html file survive a layout that cannot be read."""
    root = _app(tmp_path)
    path = _print_format(root, format_data=layout)
    path.with_suffix(".html").write_text("{{ doc.source }}\n")
    result = scan_path(root, RULES)
    assert _files(result, FIELDS) == ["pf.html"]
    assert [str(path) in note for note in result.incomplete] == [True]


def test_too_deep_template_keeps_the_other_templates(tmp_path: Path) -> None:
    """One Custom HTML block that cannot be analysed does not hide its neighbours."""
    root = _app(tmp_path)
    deep = "{{ " + "+".join(["1"] * 5000) + " }}"
    blocks = [deep, "{{ doc.source }}"]
    layout = json.dumps([{"fieldtype": "Custom HTML", "options": b} for b in blocks])
    path = _print_format(root, format_data=layout)
    path.with_suffix(".html").write_text("{{ doc.source }}\n")
    result = scan_path(root, RULES)
    assert sorted(_files(result, FIELDS)) == ["pf.html", "pf.json"]
    assert len(result.incomplete) == 1


# ---- O-3: behaviour that no test protected ----


def test_hook_target_that_overflows_the_parser(tmp_path: Path) -> None:
    """The hooks pass parses the target again and must not stop the scan."""
    root = _app(tmp_path)
    (root / "shop" / "deep.py").write_text("x = " + "-" * 20000 + "1\n")
    (root / "shop" / "hooks.py").write_text('has_permission = {"Asset": "shop.deep.check"}\n')
    result = scan_path(root, RULES)
    assert "mod.py" in _files(result)
    assert any("deep.py" in note for note in result.incomplete)


def test_site_without_known_tables_exits_3(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An empty or wrong database is not a clean site, whatever the threshold."""

    class Empty(SiteWithCustomField):
        """A database without Frappe tables."""

        def table_exists(self, table: str) -> bool:
            """No table exists."""
            return False

    monkeypatch.setattr(SiteDatabase, "from_site", lambda _: Empty())
    command = ["data", str(tmp_path), "--target", "v16", "--restored-copy"]
    for options in ([], ["--fail-on", "never"]):
        result = runner.invoke(app, [*command, *options])
        assert result.exit_code == 3
        assert "nothing was checked" in result.output
