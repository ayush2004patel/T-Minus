"""CLI tests: exit codes and output formats."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tminus.cli.main import app

runner = CliRunner()


def _project(tmp_path: Path, code: str) -> Path:
    """Create a one-file app folder for a CLI run."""
    (tmp_path / "mod.py").write_text(code)
    return tmp_path


def test_version() -> None:
    """--version prints and exits 0."""
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "tminus" in result.output


def test_clean_project_exits_0(tmp_path: Path) -> None:
    """No findings means exit code 0."""
    result = runner.invoke(
        app, ["scan", str(_project(tmp_path, "import json\n")), "--target", "v16"]
    )
    assert result.exit_code == 0


def test_finding_exits_1(tmp_path: Path) -> None:
    """An error finding means exit code 1."""
    result = runner.invoke(
        app, ["scan", str(_project(tmp_path, "import imp\n")), "--target", "v16"]
    )
    assert result.exit_code == 1
    assert "v16-removed-python-stdlib" in result.output


def test_fail_on_never(tmp_path: Path) -> None:
    """--fail-on never always exits 0."""
    args = [
        "scan",
        str(_project(tmp_path, "import imp\n")),
        "--target",
        "v16",
        "--fail-on",
        "never",
    ]
    assert runner.invoke(app, args).exit_code == 0


def test_unknown_target_exits_2(tmp_path: Path) -> None:
    """An unknown target is a usage error."""
    result = runner.invoke(app, ["scan", str(tmp_path), "--target", "v99"])
    assert result.exit_code == 2


def test_missing_path_exits_2(tmp_path: Path) -> None:
    """A missing path is a usage error."""
    result = runner.invoke(app, ["scan", str(tmp_path / "nope"), "--target", "v16"])
    assert result.exit_code == 2


def test_json_format(tmp_path: Path) -> None:
    """--format json prints valid JSON with the finding."""
    args = ["scan", str(_project(tmp_path, "import imp\n")), "--target", "v16", "--format", "json"]
    result = runner.invoke(app, args)
    data = json.loads(result.output)
    assert data["target"] == "v16"
    assert data["result"]["findings"][0]["rule_id"] == "v16-removed-python-stdlib"


def test_html_format_uses_the_default_report_location(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """HTML reports save and open from a named default location."""
    output = tmp_path / "my_app-tminus-v16-report.html"
    opened: list[Path] = []
    monkeypatch.setattr("tminus.cli.main.default_report_path", lambda *_: output)
    monkeypatch.setattr("tminus.cli.main.open_report", opened.append)
    app_path = tmp_path / "my_app"
    app_path.mkdir()
    (app_path / "mod.py").write_text("import imp\n")
    args = ["scan", str(app_path), "--target", "v16", "--format", "html"]
    result = runner.invoke(app, args)
    assert result.exit_code == 1
    assert f"Report written to: {output}" in result.output
    assert "v16-removed-python-stdlib" in output.read_text()
    assert opened == [output]


def test_output_writes_html_instead_of_printing_it(tmp_path: Path) -> None:
    """--output writes an HTML report and prints its location for the user."""
    output = tmp_path / "report.html"
    args = [
        "scan",
        str(_project(tmp_path, "import imp\n")),
        "--target",
        "v16",
        "--format",
        "html",
        "--output",
        str(output),
        "--no-open",
    ]
    result = runner.invoke(app, args)
    assert result.exit_code == 1
    assert f"Report written to: {output}" in result.output
    assert output.read_text().startswith("<!doctype html>")


def test_pdf_uses_the_default_report_location(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PDF reports save and open from a named default location."""
    output = tmp_path / "my_app-tminus-v16-report.pdf"
    opened: list[Path] = []
    monkeypatch.setattr("tminus.cli.main.default_report_path", lambda *_: output)
    monkeypatch.setattr("tminus.cli.main.open_report", opened.append)
    app_path = tmp_path / "my_app"
    app_path.mkdir()
    (app_path / "mod.py").write_text("import imp\n")
    result = runner.invoke(app, ["scan", str(app_path), "--target", "v16", "--format", "pdf"])
    assert result.exit_code == 1
    assert f"Report written to: {output}" in result.output
    assert output.read_bytes().startswith(b"%PDF")
    assert opened == [output]


def test_pdf_output_writes_a_pdf_file(tmp_path: Path) -> None:
    """--format pdf writes a portable PDF report at the requested location."""
    output = tmp_path / "report.pdf"
    args = [
        "scan",
        str(_project(tmp_path, "import imp\n")),
        "--target",
        "v16",
        "--format",
        "pdf",
        "--output",
        str(output),
        "--no-open",
    ]
    result = runner.invoke(app, args)
    assert result.exit_code == 1
    assert output.read_bytes().startswith(b"%PDF")


def test_no_open_keeps_an_html_report_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--no-open is available for scripts that should only save a report."""
    output = tmp_path / "report.html"
    opened: list[Path] = []
    monkeypatch.setattr("tminus.cli.main.open_report", opened.append)
    args = [
        "scan",
        str(_project(tmp_path, "import imp\n")),
        "--target",
        "v16",
        "--format",
        "html",
        "--output",
        str(output),
        "--no-open",
    ]
    assert runner.invoke(app, args).exit_code == 1
    assert opened == []


def test_sarif_uses_the_default_report_location(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SARIF reports save to a machine-readable default location."""
    output = tmp_path / "my_app-tminus-v16-report.sarif"
    monkeypatch.setattr("tminus.cli.main.default_report_path", lambda *_: output)
    app_path = tmp_path / "my_app"
    app_path.mkdir()
    (app_path / "mod.py").write_text("import imp\n")
    result = runner.invoke(app, ["scan", str(app_path), "--target", "v16", "--format", "sarif"])
    assert result.exit_code == 1
    assert f"Report written to: {output}" in result.output
    assert json.loads(output.read_text())["version"] == "2.1.0"


def test_color_always_adds_ansi_codes(tmp_path: Path) -> None:
    """--color always emits terminal colors even when the output is captured."""
    args = [
        "scan",
        str(_project(tmp_path, "import imp\n")),
        "--target",
        "v16",
        "--color",
        "always",
    ]
    result = runner.invoke(app, args)
    assert "\033[" in result.output


def test_syntax_error_file_is_listed_not_crashing(tmp_path: Path) -> None:
    """An unparsable file is reported, and nothing having been checked is a failure."""
    result = runner.invoke(app, ["scan", str(_project(tmp_path, "def (:\n")), "--target", "v16"])
    assert result.exit_code == 3
    assert "syntax error" in result.output


def test_data_refuses_a_site_without_explicit_restored_copy(tmp_path: Path) -> None:
    """T-14 never connects unless the operator confirms this is a restored test site."""
    result = runner.invoke(app, ["data", str(tmp_path), "--target", "v16"])
    assert result.exit_code == 2
    assert "--restored-copy" in result.output
