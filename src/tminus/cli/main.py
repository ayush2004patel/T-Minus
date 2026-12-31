"""Command line entry point: `tminus scan <path> --target v16`."""

from __future__ import annotations

import sys
import traceback
from collections.abc import Callable
from enum import StrEnum
from functools import wraps
from pathlib import Path

import typer

from tminus import __version__
from tminus.engine.baseline import BaselineError, apply_baseline, load_baseline, write_baseline
from tminus.engine.data_check import DataCheckError, SiteDatabase, check_site_data
from tminus.engine.env_check import check_environment, format_rows, run_command
from tminus.engine.loader import RuleLoadError, UnknownTargetError, load_rules, load_target
from tminus.engine.models import SEVERITY_ORDER, ScanResult, printable
from tminus.engine.runner import scan_path
from tminus.report.files import default_report_path, open_report, write_report
from tminus.report.render import render_html, render_json, render_sarif, render_text

app = typer.Typer(help="Count down to a clean Frappe/ERPNext upgrade.", no_args_is_help=True)

EXIT_FINDINGS = 1  # findings at or above --fail-on
EXIT_USAGE = 2  # unknown target, missing path
EXIT_FAILED = 3  # could not run, or not everything could be checked


class OutputFormat(StrEnum):
    """Supported report formats."""

    text = "text"
    json = "json"
    html = "html"
    pdf = "pdf"
    sarif = "sarif"


class FailOn(StrEnum):
    """Lowest severity that makes the command fail."""

    error = "error"
    warning = "warning"
    info = "info"
    never = "never"


class ColorMode(StrEnum):
    """When the text report uses ANSI terminal colors."""

    auto = "auto"
    always = "always"
    never = "never"


def _crash_exits_3[**P](command: Callable[P, None]) -> Callable[P, None]:
    """Give an unexpected error its own exit code; Python's default, 1, means "findings"."""

    @wraps(command)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> None:
        """Run the command; the traceback is printed in full, never hidden."""
        try:
            command(*args, **kwargs)
        except (typer.Exit, typer.Abort, BrokenPipeError):  # normal ways to stop
            raise
        except Exception as exc:
            typer.echo(traceback.format_exc(), err=True)
            raise typer.Exit(EXIT_FAILED) from exc

    return wrapper


def _warn_incomplete(result: ScanResult) -> None:
    """Say on stderr that something was not checked, whatever the report format."""
    if result.incomplete:
        count = len(result.incomplete)
        typer.echo(f"incomplete: {count} item(s) could not be fully checked", err=True)
        if result.files_scanned == 0:
            typer.echo(result.incomplete[-1], err=True)


def _refuse_incomplete_baseline(result: ScanResult, path: Path) -> None:
    """Exit 3 without touching the baseline file; no report is printed, so list the causes."""
    if result.incomplete:
        typer.echo(f"baseline not written to {path}, the scan is incomplete:", err=True)
        for line in result.incomplete:
            typer.echo(f"  - {line}", err=True)
        raise typer.Exit(EXIT_FAILED)


def _report_name(path: Path) -> str:
    """Name shown in HTML and PDF reports; `tminus scan .` uses the folder's real name."""
    return printable(path.name or path.resolve().name)


def _exit_for(result: ScanResult, fail_on: FailOn) -> None:
    """Exit 3 if anything was not checked, else 1 for findings; `never` ignores only findings."""
    _warn_incomplete(result)
    if result.incomplete:  # includes a scan that checked nothing
        raise typer.Exit(EXIT_FAILED)
    if fail_on is FailOn.never:
        return
    threshold = SEVERITY_ORDER[fail_on.value]
    if any(SEVERITY_ORDER[f.severity] >= threshold for f in result.findings):
        raise typer.Exit(EXIT_FINDINGS)


def _version_callback(value: bool) -> None:
    """Print the version and exit when --version is given."""
    if value:
        typer.echo(f"tminus {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False, "--version", callback=_version_callback, is_eager=True, help="Show version."
    ),
) -> None:
    """Root command group (keeps `scan` as a subcommand)."""


@app.command()
@_crash_exits_3
def scan(
    path: Path = typer.Argument(..., help="App folder or file to scan."),
    target: str = typer.Option(..., "--target", help="Version to check against, e.g. v16."),
    fmt: OutputFormat = typer.Option(OutputFormat.text, "--format", help="Report format."),
    fail_on: FailOn = typer.Option(FailOn.error, "--fail-on", help="Lowest severity that fails."),
    baseline: Path | None = typer.Option(
        None, "--baseline", help="Hide findings already in this baseline (or JSON report)."
    ),
    save_baseline: Path | None = typer.Option(
        None,
        "--write-baseline",
        help="Save the current findings as a baseline and exit 0. "
        "An incomplete scan writes nothing and exits 3.",
    ),
    color: ColorMode = typer.Option(
        ColorMode.auto, "--color", help="Color text output: auto, always or never."
    ),
    output: Path | None = typer.Option(
        None, "--output", help="Write the report to this file instead of the default location."
    ),
    open_saved: bool = typer.Option(
        True,
        "--open/--no-open",
        help="Open saved HTML and PDF reports (default: open).",
    ),
) -> None:
    """T-30: static scan of code for breaking changes (read-only)."""
    if baseline is not None and save_baseline is not None:
        typer.echo("use either --baseline or --write-baseline, not both", err=True)
        raise typer.Exit(EXIT_USAGE)
    try:
        rules = load_rules(target)
        result = scan_path(path, rules).printable()
    except UnknownTargetError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(EXIT_USAGE) from exc
    except FileNotFoundError as exc:
        typer.echo(f"path not found: {exc}", err=True)
        raise typer.Exit(EXIT_USAGE) from exc
    except RuleLoadError as exc:  # a broken rule file is a tool bug, not a usage error
        typer.echo(f"invalid rule: {exc}", err=True)
        raise typer.Exit(EXIT_FAILED) from exc

    if save_baseline is not None:
        _refuse_incomplete_baseline(result, save_baseline)
        count = write_baseline(result, path, save_baseline, target)
        typer.echo(f"Wrote a baseline of {count} findings to {save_baseline}")
        return
    if baseline is not None:
        try:
            result = apply_baseline(result, load_baseline(baseline, path), path)
        except BaselineError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(EXIT_USAGE) from exc

    use_color = fmt == OutputFormat.text and (
        color == ColorMode.always or (color == ColorMode.auto and sys.stdout.isatty())
    )
    report: str | bytes
    if fmt == OutputFormat.json:
        report = render_json(result, target)
    elif fmt == OutputFormat.html:
        report = render_html(result, target, rules, app_name=_report_name(path))
    elif fmt == OutputFormat.pdf:
        from tminus.report.pdf import render_pdf  # reportlab is slow to import

        report = render_pdf(result, target, rules, app_name=_report_name(path))
    elif fmt == OutputFormat.sarif:
        report = render_sarif(result, target, rules, path)
    else:
        report = render_text(result, target, rules, app_name=printable(path.name), color=use_color)
    saved_format = fmt in (OutputFormat.html, OutputFormat.pdf, OutputFormat.sarif)
    destination = output or (default_report_path(path, target, fmt.value) if saved_format else None)
    if destination is None:
        typer.echo(report, color=use_color)
    else:
        try:
            if output is None:
                destination.parent.mkdir(parents=True, exist_ok=True)
            saved = write_report(destination, report)
        except OSError as exc:
            typer.echo(f"cannot write report: {exc}", err=True)
            raise typer.Exit(EXIT_FAILED) from exc
        typer.echo(f"Report written to: {saved}")
        if open_saved and fmt in (OutputFormat.html, OutputFormat.pdf):
            try:
                open_report(saved)
            except OSError as exc:
                typer.echo(f"could not open report: {exc}", err=True)

    _exit_for(result, fail_on)


@app.command()
@_crash_exits_3
def env(
    path: Path = typer.Argument(Path("."), help="Bench folder (used to read its Python version)."),
    target: str = typer.Option(..., "--target", help="Version to check against, e.g. v16."),
) -> None:
    """T-30: compare Python, Node, MariaDB and Redis on this machine with what the target needs."""
    try:
        info = load_target(target)
    except UnknownTargetError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(EXIT_USAGE) from exc
    except RuleLoadError as exc:
        typer.echo(f"invalid target file: {exc}", err=True)
        raise typer.Exit(EXIT_FAILED) from exc
    rows = check_environment(info.requirements, run_command, path if path.is_dir() else None)
    typer.echo(format_rows(rows, target))


@app.command()
@_crash_exits_3
def data(
    site: Path = typer.Argument(..., help="Restored v15 site folder containing site_config.json."),
    target: str = typer.Option(..., "--target", help="Version to check against, e.g. v16."),
    restored_copy: bool = typer.Option(
        False,
        "--restored-copy",
        help="Confirm this is a restored test copy, never a production site.",
    ),
    target_app: list[Path] | None = typer.Option(
        None,
        "--target-app",
        help="Local v16 Frappe, ERPNext, or HRMS source folder; repeat for each app.",
    ),
    fmt: OutputFormat = typer.Option(OutputFormat.text, "--format", help="Report format."),
    fail_on: FailOn = typer.Option(FailOn.error, "--fail-on", help="Lowest severity that fails."),
    output: Path | None = typer.Option(
        None, "--output", help="Write the report to this file instead of the default location."
    ),
    open_saved: bool = typer.Option(
        True, "--open/--no-open", help="Open saved HTML and PDF reports (default: open)."
    ),
) -> None:
    """T-14: read-only data checks on an explicitly restored v15 site."""
    if not restored_copy:
        typer.echo(
            "refusing to connect: pass --restored-copy only for a restored test site", err=True
        )
        raise typer.Exit(EXIT_USAGE)
    try:
        rules = load_rules(target)
        result = check_site_data(SiteDatabase.from_site(site), rules, target_app or ())
        result = result.printable()
    except UnknownTargetError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(EXIT_USAGE) from exc
    except (DataCheckError, FileNotFoundError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(EXIT_FAILED) from exc
    except RuleLoadError as exc:
        typer.echo(f"invalid rule: {exc}", err=True)
        raise typer.Exit(EXIT_FAILED) from exc

    report: str | bytes
    if fmt == OutputFormat.json:
        report = render_json(result, target)
    elif fmt == OutputFormat.html:
        report = render_html(result, target, rules, app_name=_report_name(site))
    elif fmt == OutputFormat.pdf:
        from tminus.report.pdf import render_pdf  # reportlab is slow to import

        report = render_pdf(result, target, rules, app_name=_report_name(site))
    elif fmt == OutputFormat.sarif:
        report = render_sarif(result, target, rules, site)
    else:
        report = render_text(result, target, rules, app_name=printable(site.name))
    saved_format = fmt in (OutputFormat.html, OutputFormat.pdf, OutputFormat.sarif)
    destination = output or (default_report_path(site, target, fmt.value) if saved_format else None)
    if destination is None:
        typer.echo(report)
    else:
        try:
            if output is None:
                destination.parent.mkdir(parents=True, exist_ok=True)
            saved = write_report(destination, report)
        except OSError as exc:
            typer.echo(f"cannot write report: {exc}", err=True)
            raise typer.Exit(EXIT_FAILED) from exc
        typer.echo(f"Report written to: {saved}")
        if open_saved and fmt in (OutputFormat.html, OutputFormat.pdf):
            try:
                open_report(saved)
            except OSError as exc:
                typer.echo(f"could not open report: {exc}", err=True)

    _exit_for(result, fail_on)
