"""A bad file never hides other results, and an incomplete scan never looks clean."""

import base64
import json
import os
import re
import signal
import zlib
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tminus.cli import main as cli
from tminus.cli.main import app
from tminus.engine.data_check import Database, SiteDatabase, check_site_data
from tminus.engine.loader import RuleLoadError, UnknownTargetError, load_rules, load_target
from tminus.engine.models import ScanResult
from tminus.engine.runner import scan_path

runner = CliRunner()
RULES = load_rules("v16")
STDLIB = "v16-removed-python-stdlib"
FIELDS = "v16-erpnext-removed-or-renamed-fields"
ASSET_JS = 'frappe.ui.form.on("Asset", {refresh(frm) { frm.doc.gross_purchase_amount; }});\n'
PYPROJECT = (
    '[project]\nname = "shop"\nrequires-python = ">=3.14"\n'
    '[tool.bench.frappe-dependencies]\nfrappe = ">=16.0.0,<17.0.0"\n'
)


def _app(tmp_path: Path, code: str = "import imp\n") -> Path:
    """An app repository `shop` whose package holds hooks.py and mod.py."""
    package = tmp_path / "shop" / "shop"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "hooks.py").write_text("")
    (package / "mod.py").write_text(code)
    (package.parent / "pyproject.toml").write_text(PYPROJECT)
    return package.parent


def _print_format(root: Path, text: str) -> Path:
    """Write shop/print_format/pf/pf.json and return its path."""
    folder = root / "shop" / "print_format" / "pf"
    folder.mkdir(parents=True)
    (folder / "pf.json").write_text(text)
    return folder / "pf.json"


def _files(result: ScanResult, rule_id: str = STDLIB) -> list[str]:
    """File names with a finding of one rule."""
    return [Path(f.file).name for f in result.findings if f.rule_id == rule_id]


def _scan(root: Path, *options: str) -> tuple[int, str]:
    """Run `tminus scan` and return its exit code and combined output."""
    result = runner.invoke(app, ["scan", str(root), "--target", "v16", *options])
    return result.exit_code, result.output


# ---- F-01: one bad file does not abort the scan ---------------------------------------------


def _utf16_requirements(root: Path) -> str:
    """PowerShell writes `pip freeze > requirements.txt` as UTF-16."""
    (root / "pyproject.toml").unlink()
    (root / "requirements.txt").write_bytes("requests==2.0\n".encode("utf-16"))
    return "requirements.txt"


def _latin1_pyproject(root: Path) -> str:
    """A pyproject.toml that is not UTF-8."""
    (root / "pyproject.toml").write_bytes(PYPROJECT.encode() + b"# caf\xe9\n")
    return "pyproject.toml"


def _bench_is_text(root: Path) -> str:
    """Valid TOML in which a table is a string."""
    (root / "pyproject.toml").write_text('[project]\nname = "shop"\n[tool]\nbench = "x"\n')
    return "pyproject.toml"


def _dependencies_not_a_list(root: Path) -> str:
    """Valid TOML in which project.dependencies is a number."""
    (root / "pyproject.toml").write_text('[project]\nname = "shop"\ndependencies = 3\n')
    return "pyproject.toml"


def _broken_toml(root: Path) -> str:
    """A pyproject.toml with a syntax error."""
    (root / "pyproject.toml").write_text(PYPROJECT + "broken = = 1\n")
    return "pyproject.toml"


def _package_json_list(root: Path) -> str:
    """Valid JSON that is not an object."""
    (root / "package.json").write_text("[]")
    return "package.json"


def _latin1_template(root: Path) -> str:
    """A print format template that is not UTF-8."""
    path = _print_format(root, '{"doctype": "Print Format", "name": "P", "doc_type": "Quotation"}')
    path.with_suffix(".html").write_bytes(b"caf\xe9 {{ doc.source }}")
    return "pf.html"


def _corrupt_print_format(root: Path) -> str:
    """A print format with a leftover merge conflict."""
    _print_format(root, '<<<<<<< HEAD\n{"doctype": "Print Format"}')
    return "pf.json"


def _long_concatenation(root: Path) -> str:
    """Generated Python that is too deeply nested to walk."""
    (root / "shop" / "generated.py").write_text("x = " + " + ".join(['"a"'] * 3000) + "\n")
    return "generated.py"


def _parser_overflow(root: Path) -> str:
    """Python that overflows CPython's own parser."""
    (root / "shop" / "generated.py").write_text("x = " + "-" * 20000 + "1\n")
    return "generated.py"


def _long_js_chain(root: Path) -> str:
    """A JavaScript call chain that is too deep to follow."""
    (root / "shop" / "chain.js").write_text("a" + ".b" * 5000 + "();\n")
    return "chain.js"


def _deep_hook_target(root: Path) -> str:
    """A hook function whose `elif` chain is too long to analyse."""
    chain = "".join(f"    elif user == {n}:\n        return True\n" for n in range(400))
    (root / "shop" / "perm.py").write_text(
        f"def check(doc, user):\n    if not user:\n        return True\n{chain}"
    )
    (root / "shop" / "hooks.py").write_text('has_permission = {"Asset": "shop.perm.check"}\n')
    return "hooks.py"


@pytest.mark.parametrize(
    "break_app",
    [
        _utf16_requirements,
        _latin1_pyproject,
        _bench_is_text,
        _dependencies_not_a_list,
        _broken_toml,
        _package_json_list,
        _latin1_template,
        _corrupt_print_format,
        _long_concatenation,
        _parser_overflow,
        _long_js_chain,
        _deep_hook_target,
    ],
)
def test_bad_file_is_reported_and_other_findings_survive(
    tmp_path: Path, break_app: Callable[[Path], str]
) -> None:
    """Each bad file is named as incomplete while mod.py is still reported."""
    root = _app(tmp_path)
    name = break_app(root)
    result = scan_path(root, RULES)
    assert "mod.py" in _files(result)
    assert any(name in note for note in result.incomplete)
    assert set(result.incomplete) <= set(result.skipped)


def test_unreadable_pyproject_is_not_called_unbounded(tmp_path: Path) -> None:
    """A file we could not read must not produce a "no frappe bound" finding."""
    root = _app(tmp_path)
    _broken_toml(root)
    assert not _files(scan_path(root, RULES), "v16-app-frappe-bound-missing")


def test_bad_template_keeps_the_rest_of_the_print_format(tmp_path: Path) -> None:
    """An unreadable .html does not stop the builder layout of the same document."""
    root = _app(tmp_path)
    layout = json.dumps([{"fieldname": "source"}])
    path = _print_format(
        root,
        json.dumps({"doctype": "Print Format", "doc_type": "Quotation", "format_data": layout}),
    )
    path.with_suffix(".html").write_bytes(b"\xe9")
    assert _files(scan_path(root, RULES), FIELDS) == ["pf.json"]


def test_unexpected_error_exits_3_with_its_traceback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A programming error is neither hidden nor mistaken for findings, even with `never`."""

    def explode(*_: object) -> ScanResult:
        raise AttributeError("bug in the scanner")

    monkeypatch.setattr(cli, "scan_path", explode)
    code, output = _scan(_app(tmp_path), "--fail-on", "never")
    assert code == 3
    assert "Traceback" in output
    assert "bug in the scanner" in output


# ---- F-02: incomplete scans are visible and cannot pass a gate -------------------------------


@pytest.mark.parametrize(
    ("code", "broken", "options", "expected"),
    [
        ("import json\n", False, [], 0),  # complete, clean
        ("import imp\n", False, [], 1),  # complete, findings
        ("import json\n", True, [], 3),  # incomplete, clean
        ("import imp\n", True, [], 3),  # incomplete wins over findings
        ("import json\n", True, ["--fail-on", "warning"], 3),
        ("import imp\n", False, ["--fail-on", "never"], 0),  # only findings are ignored
        ("import json\n", True, ["--fail-on", "never"], 3),
        ("import imp\n", True, ["--fail-on", "never"], 3),
    ],
)
def test_exit_codes(
    tmp_path: Path, code: str, broken: bool, options: list[str], expected: int
) -> None:
    """An incomplete scan gives 3 whatever it found; `never` ignores only findings."""
    root = _app(tmp_path, code)
    if broken:
        (root / "shop" / "broken.py").write_text("print 'x'\n")
    exit_code, output = _scan(root, *options)
    assert exit_code == expected
    assert ("incomplete" in output.lower()) is broken


def test_baseline_does_not_hide_an_incomplete_scan(tmp_path: Path) -> None:
    """Known findings are hidden, but the unchecked file still fails the gate."""
    root = _app(tmp_path)
    baseline = tmp_path / "baseline.json"
    assert _scan(root, "--write-baseline", str(baseline))[0] == 0
    assert _scan(root, "--baseline", str(baseline))[0] == 0
    (root / "shop" / "broken.py").write_text("print 'x'\n")
    assert _scan(root, "--baseline", str(baseline))[0] == 3


@pytest.mark.parametrize("name", ["empty", "notes.txt", "only_broken"])
def test_nothing_checked_exits_3_even_with_never(tmp_path: Path, name: str) -> None:
    """A wrong path or a fully unreadable app is a failure, not a clean report."""
    path = tmp_path / name
    if name == "notes.txt":
        path.write_text("hello")
    else:
        path.mkdir()
    if name == "only_broken":
        (path / "x.py").write_text("print 'x'\n")
    for options in ([], ["--fail-on", "never"]):
        code, output = _scan(path, *options)
        assert code == 3
        assert "no known issues." not in output


def test_nothing_checked_writes_no_baseline(tmp_path: Path) -> None:
    """An empty baseline from a wrong path would be misleading."""
    (tmp_path / "empty").mkdir()
    baseline = tmp_path / "baseline.json"
    assert _scan(tmp_path / "empty", "--write-baseline", str(baseline))[0] == 3
    assert not baseline.exists()


def test_known_static_limits_are_notes_not_failures(tmp_path: Path) -> None:
    """A computed hook table is listed as not checked but the scan is complete."""
    root = _app(tmp_path, "import json\n")
    (root / "shop" / "hooks.py").write_text("doc_events = build()\n")
    result = scan_path(root, RULES)
    assert result.incomplete == []
    assert any("doc_events" in note for note in result.skipped)
    assert _scan(root)[0] == 0


def _pdf_text(data: bytes) -> str:
    """The text drawn in a reportlab PDF."""
    out = b""
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.DOTALL):
        out += zlib.decompress(base64.a85decode(b"<~" + match.group(1).strip(), adobe=True))
    return "".join(re.findall(r"\((.*?)\) Tj", out.decode("latin-1")))


def _report(root: Path, fmt: str, output: Path) -> str:
    """The text of one saved report."""
    _scan(root, "--format", fmt, "--output", str(output), "--no-open", "--fail-on", "never")
    return _pdf_text(output.read_bytes()) if fmt == "pdf" else output.read_text()


@pytest.mark.parametrize("fmt", ["text", "json", "html", "pdf", "sarif"])
@pytest.mark.parametrize("code", ["import json\n", "import imp\n"])
def test_every_format_shows_what_was_not_checked(tmp_path: Path, fmt: str, code: str) -> None:
    """Skipped, partly checked and limited files appear in each report, marked incomplete."""
    root = _app(tmp_path, code)
    assert "ncomplete" not in _report(root, fmt, tmp_path / "ok").replace('"incomplete": []', "")
    (root / "shop" / "broken.py").write_text("print 'x'\n")
    (root / "shop" / "partly.js").write_text("function ( {{{ \n")
    (root / "shop" / "hooks.py").write_text("doc_events = build()\n")
    text = _report(root, fmt, tmp_path / "bad")
    assert "broken.py" in text
    assert "partly.js" in text
    assert "doc_events" in text
    assert "Continue with a restored-site" not in text
    if fmt == "sarif":
        (invocation,) = json.loads(text)["runs"][0]["invocations"]
        assert invocation["executionSuccessful"] is False
        levels = [n["level"] for n in invocation["toolExecutionNotifications"]]
        assert sorted(levels) == ["error", "error", "note"]
    elif fmt == "json":
        payload = json.loads(text)
        assert payload["summary"]["complete"] is False
        assert len(payload["result"]["incomplete"]) == 2
    else:
        assert "incomplete" in text.lower()


# ---- F-03: source is scanned, generated files are not ----------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        "shop/public/js/shop.bundle.js",
        "shop/build/work.py",
        "shop/stock/dist/work.py",
        "shop/env/work.py",
        "shop/build/hooks_helper.js",
    ],
)
def test_source_files_are_scanned(tmp_path: Path, path: str) -> None:
    """Bundle entry points and packages named build, dist or env are source."""
    root = _app(tmp_path, "import json\n")
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(ASSET_JS if path.endswith(".js") else "import imp\n")
    rule = FIELDS if path.endswith(".js") else STDLIB
    assert _files(scan_path(root, RULES), rule) == [file.name]


@pytest.mark.parametrize(
    "path",
    [
        "build/lib/shop/mod.py",
        "dist/shop/mod.py",
        "env/lib/mod.py",
        "node_modules/x/index.js",
        "shop/node_modules/x/index.js",
        "shop/public/dist/js/shop.bundle.ABC123.js",
        "shop/public/build/x.js",
        "shop/public/js/lib.min.js",
        "shop/__pycache__/x.py",
        ".venv/x.py",
        "venv/x.py",
        ".git/x.py",
    ],
)
def test_generated_files_stay_excluded_without_noise(tmp_path: Path, path: str) -> None:
    """Dependencies, caches and build output are neither scanned nor listed."""
    root = _app(tmp_path, "import json\n")
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(ASSET_JS if path.endswith(".js") else "import imp\n")
    result = scan_path(root, RULES)
    assert result.findings == []
    assert result.skipped == []


def test_virtualenv_inside_a_package_is_excluded(tmp_path: Path) -> None:
    """`env` holding pyvenv.cfg is a virtualenv wherever it is."""
    root = _app(tmp_path, "import json\n")
    (root / "shop" / "env").mkdir()
    (root / "shop" / "env" / "pyvenv.cfg").write_text("")
    (root / "shop" / "env" / "x.py").write_text("import imp\n")
    assert scan_path(root, RULES).findings == []


# ---- files that must not be opened, folders that cannot be ------------------------------------


@pytest.fixture
def no_hang() -> Iterator[None]:
    """Fail, rather than wait forever, if a named pipe is opened."""

    def stop(*_: object) -> None:
        raise AssertionError("the scan is hanging")

    previous = signal.signal(signal.SIGALRM, stop)
    signal.alarm(30)
    yield
    signal.alarm(0)
    signal.signal(signal.SIGALRM, previous)


@pytest.mark.usefixtures("no_hang")
@pytest.mark.parametrize("name", ["x.py", "x.js", "print_format/x.json"])
def test_named_pipe_is_reported_not_opened(tmp_path: Path, name: str) -> None:
    """Opening a pipe would wait for a writer forever."""
    root = _app(tmp_path)
    pipe = root / "shop" / name
    pipe.parent.mkdir(exist_ok=True)
    os.mkfifo(pipe)
    result = scan_path(root, RULES)
    assert _files(result) == ["mod.py"]
    assert result.incomplete == [f"{pipe}: not a readable regular file"]


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read every folder")
def test_unreadable_folder_is_reported_once(tmp_path: Path) -> None:
    """A folder without read permission makes the scan incomplete."""
    root = _app(tmp_path)
    locked = root / "shop" / "locked"
    locked.mkdir()
    locked.chmod(0)
    try:
        result = scan_path(root, RULES)
    finally:
        locked.chmod(0o755)
    assert _files(result) == ["mod.py"]
    assert [n for n in result.incomplete if str(locked) in n] == result.incomplete
    assert len(result.incomplete) == 1


# ---- F-04: broken saved scripts ----------------------------------------------------------------


class ScriptDatabase(Database):
    """A site whose only tables are the saved scripts."""

    def __init__(self, server: list[tuple[str, ...]], client: list[tuple[str, ...]]) -> None:
        self.scripts = {"Server Script": server, "Client Script": client}

    def table_exists(self, table: str) -> bool:
        """Only the script tables exist."""
        return table in self.scripts

    def rows(self, query: str) -> list[tuple[str, ...]]:
        """Rows of the script table named in the query."""
        return next(rows for name, rows in self.scripts.items() if name in query)


@pytest.mark.parametrize("bad", ["print 'x'\n", "x = " + "+".join(["1"] * 3000), "\x00"])
def test_broken_server_script_does_not_stop_the_others(bad: str) -> None:
    """Scripts after a broken one, in both languages, are still checked."""
    database = ScriptDatabase(
        [("bad", bad), ("old", "import imp\n")], [("broken", "f( {{{"), ("form", ASSET_JS)]
    )
    result = check_site_data(database, RULES)
    assert {f.file for f in result.findings} == {
        "database:Server Script/old",
        "database:Client Script/form",
    }
    assert ["Server Script/bad" in n for n in result.incomplete] == [True, False]
    assert ["Client Script/broken" in n for n in result.incomplete] == [False, True]


def test_absent_tables_are_not_failures() -> None:
    """An app that is not installed is a normal note."""
    result = check_site_data(ScriptDatabase([], []), RULES)
    assert result.skipped
    assert result.incomplete == []


def test_data_command_fails_the_gate_for_a_broken_script(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`tminus data` uses the same exit codes as `tminus scan`."""
    database = ScriptDatabase([("bad", "print 'x'\n")], [])
    monkeypatch.setattr(SiteDatabase, "from_site", lambda _: database)
    command = ["data", str(tmp_path), "--target", "v16", "--restored-copy"]
    assert runner.invoke(app, command).exit_code == 3
    assert runner.invoke(app, [*command, "--fail-on", "never"]).exit_code == 3


# ---- F-05: targets -----------------------------------------------------------------------------


@pytest.mark.parametrize("target", ["", ".", "..", "../rules/v16", "v16/", "./v16", "/", "V16"])
def test_target_must_name_a_rule_folder(tmp_path: Path, target: str) -> None:
    """Only the exact name of a folder in rules/ is a target."""
    with pytest.raises(UnknownTargetError):
        load_rules(target)
    with pytest.raises(UnknownTargetError):
        load_target(target)
    result = runner.invoke(app, ["scan", str(_app(tmp_path)), "--target", target])
    assert result.exit_code == 2


def test_target_without_rules_is_an_error(tmp_path: Path) -> None:
    """A rule folder with only metadata must not give a clean scan."""
    (tmp_path / "v17").mkdir()
    (tmp_path / "v17" / "target.yaml").write_text("target: v17\n")
    with pytest.raises(RuleLoadError, match="no rules"):
        load_rules("v17", tmp_path)
