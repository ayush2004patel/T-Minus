"""Read-only T-14 database checks for an explicitly restored Frappe site."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from xml.etree import ElementTree

from tminus.engine.models import DataCheckMatch, Finding, Rule, ScanResult
from tminus.engine.scanners.js_ast import scan_js
from tminus.engine.scanners.python_ast import scan_source

ITEM_TABLES = (
    "Sales Invoice Item",
    "Sales Order Item",
    "Delivery Note Item",
    "Quotation Item",
    "Purchase Invoice Item",
    "Purchase Order Item",
    "Supplier Quotation Item",
)
SAVED_SCRIPTS = (("Server Script", "script", "python"), ("Client Script", "script", "javascript"))


class DataCheckError(Exception):
    """A site-data check could not be started or completed safely."""


class Database(Protocol):
    """Small read-only interface used by data checks and their tests."""

    def table_exists(self, table: str) -> bool: ...

    def rows(self, query: str) -> list[tuple[str, ...]]: ...


@dataclass(frozen=True)
class SiteDatabase:
    """Run fixed SELECT statements using credentials from one site_config.json file."""

    database: str
    user: str
    password: str
    host: str
    port: int
    executable: str

    @classmethod
    def from_site(cls, site: Path) -> SiteDatabase:
        """Read the database connection details without printing secret values."""
        config_path = site / "site_config.json"
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise DataCheckError(f"site_config.json not found in {site}") from exc
        except json.JSONDecodeError as exc:
            raise DataCheckError(f"invalid site_config.json in {site}: {exc.msg}") from exc
        required = ("db_name", "db_user", "db_password")
        missing = [
            key for key in required if not isinstance(config.get(key), str) or not config[key]
        ]
        if missing:
            raise DataCheckError(f"site_config.json is missing {', '.join(missing)}")
        executable = shutil.which("mariadb") or shutil.which("mysql")
        if executable is None:
            raise DataCheckError("MariaDB client not found; install mariadb-client on this machine")
        try:
            port = int(config.get("db_port", 3306))
        except (TypeError, ValueError) as exc:
            raise DataCheckError("site_config.json has an invalid db_port") from exc
        return cls(
            database=config["db_name"],
            user=config["db_user"],
            password=config["db_password"],
            host=str(config.get("db_host", "localhost")),
            port=port,
            executable=executable,
        )

    def table_exists(self, table: str) -> bool:
        """Return whether one expected Frappe table exists in this database."""
        query = (
            "SELECT table_name FROM information_schema.tables "
            f"WHERE table_schema = DATABASE() AND table_name = {_sql_text('tab' + table)}"
        )
        return bool(self.rows(query))

    def rows(self, query: str) -> list[tuple[str, ...]]:
        """Execute one fixed read-only SELECT and parse its XML result safely."""
        if not query.lstrip().upper().startswith("SELECT"):
            raise DataCheckError("T-MINUS data checks permit SELECT statements only")
        defaults = _defaults_file(self)
        try:
            command = [
                self.executable,
                f"--defaults-extra-file={defaults}",
                "--xml",
                "--database",
                self.database,
                "--execute",
                query,
            ]
            done = subprocess.run(command, capture_output=True, text=True, check=False, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise DataCheckError("MariaDB client could not complete the read-only query") from exc
        finally:
            defaults.unlink(missing_ok=True)
        if done.returncode:
            detail = (
                done.stderr.strip().splitlines()[-1] if done.stderr.strip() else "unknown error"
            )
            raise DataCheckError(f"MariaDB read-only query failed: {detail}")
        return _parse_xml_rows(done.stdout)


def _parse_xml_rows(output: str) -> list[tuple[str, ...]]:
    """Parse MariaDB XML output without losing tabs or newlines in stored scripts."""
    try:
        root = ElementTree.fromstring(output)
    except ElementTree.ParseError as exc:
        raise DataCheckError("MariaDB returned an unreadable XML result") from exc
    return [
        tuple(field.text or "" for field in row.findall("field")) for row in root.findall("row")
    ]


def _defaults_file(database: SiteDatabase) -> Path:
    """Create a mode-600 temporary client file so passwords never enter process arguments."""
    with tempfile.NamedTemporaryFile(
        mode="w", prefix="tminus-", delete=False, encoding="utf-8"
    ) as handle:
        path = Path(handle.name)
        os.chmod(path, 0o600)
        values = {
            "user": database.user,
            "password": database.password,
            "host": database.host,
            "port": str(database.port),
        }
        handle.write("[client]\n")
        handle.writelines(f"{key}={_option_value(value)}\n" for key, value in values.items())
    return path


def _option_value(value: str) -> str:
    """Quote a MariaDB option-file value without leaking or changing it."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _sql_text(value: str) -> str:
    """Quote a fixed text value used in a generated SELECT statement."""
    return "'" + value.replace("'", "''") + "'"


def _table_name(doctype: str) -> str:
    """Return a quoted Frappe table name from rule-owned DocType text."""
    return "`tab" + doctype.replace("`", "``") + "`"


def check_site_data(
    database: Database, rules: Iterable[Rule], target_apps: Iterable[Path] = ()
) -> ScanResult:
    """Run every available T-14 rule and scan code stored in the site database."""
    findings: list[Finding] = []
    skipped: list[str] = []
    checked = 0
    rule_list = list(rules)
    target_fields = _target_fields(target_apps)
    for rule in rule_list:
        match = rule.match
        if not isinstance(match, DataCheckMatch):
            continue
        if match.check == "invalid_item_tax_json":
            result, count, notes = _invalid_item_tax_json(database, rule)
        elif match.check == "removed_doctype_rows":
            result, count, notes = _removed_doctype_rows(database, rule, match.names)
        else:
            result, count, notes = _custom_field_collisions(database, rule, target_fields)
        findings.extend(result)
        checked += count
        skipped.extend(notes)
    script_findings, script_checked, script_skipped = _saved_scripts(database, rule_list)
    findings.extend(script_findings)
    checked += script_checked
    skipped.extend(script_skipped)
    return ScanResult(
        findings=sorted(findings, key=lambda f: (f.file, f.line, f.rule_id)),
        skipped=skipped,
        files_scanned=checked,
        check_kind="data",
    )


def _target_fields(target_apps: Iterable[Path]) -> set[tuple[str, str]]:
    """Read standard DocType field names from supplied local v16 app source folders."""
    fields: set[tuple[str, str]] = set()
    for app in target_apps:
        if not app.is_dir():
            raise DataCheckError(f"target app source folder not found: {app}")
        for path in app.rglob("*.json"):
            try:
                document = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            doctype = document.get("name") if document.get("doctype") == "DocType" else None
            definitions = document.get("fields")
            if not isinstance(doctype, str) or not isinstance(definitions, list):
                continue
            for definition in definitions:
                if isinstance(definition, dict) and isinstance(definition.get("fieldname"), str):
                    fields.add((doctype, definition["fieldname"]))
    return fields


def _custom_field_collisions(
    database: Database, rule: Rule, target_fields: set[tuple[str, str]]
) -> tuple[list[Finding], int, list[str]]:
    """Find site Custom Fields that duplicate standard fields in supplied v16 sources."""
    if not target_fields:
        return [], 0, ["database: custom-field check needs at least one --target-app v16 source"]
    if not database.table_exists("Custom Field"):
        return [], 0, ["database: tabCustom Field is not installed"]
    findings: list[Finding] = []
    query = (
        "SELECT name, dt, fieldname FROM `tabCustom Field` "
        "WHERE fieldname IS NOT NULL AND fieldname != ''"
    )
    for name, doctype, fieldname in database.rows(query):
        if (doctype, fieldname) in target_fields:
            findings.append(
                Finding.from_rule(
                    rule,
                    "database:tabCustom Field",
                    1,
                    f"{doctype}.{fieldname} ({name})",
                    f"Custom Field: {name}; target standard field: {doctype}.{fieldname}",
                )
            )
    return findings, 1, []


def _invalid_item_tax_json(database: Database, rule: Rule) -> tuple[list[Finding], int, list[str]]:
    """Find malformed non-empty item_tax_rate values in known ERPNext child tables."""
    findings: list[Finding] = []
    skipped: list[str] = []
    checked = 0
    for table in ITEM_TABLES:
        if not database.table_exists(table):
            skipped.append(f"database: tab{table} is not installed")
            continue
        checked += 1
        query = (
            f"SELECT name, parent FROM {_table_name(table)} "
            "WHERE item_tax_rate IS NOT NULL AND item_tax_rate != '' "
            "AND JSON_VALID(item_tax_rate) = 0 ORDER BY name"
        )
        for name, parent in database.rows(query):
            findings.append(
                Finding.from_rule(
                    rule,
                    f"database:tab{table}",
                    1,
                    f"item row {name} on {parent}",
                    f"record: {name}; parent: {parent}",
                )
            )
    return findings, checked, skipped


def _removed_doctype_rows(
    database: Database, rule: Rule, doctypes: dict[str, str]
) -> tuple[list[Finding], int, list[str]]:
    """Count records in removed or extracted DocTypes without making a migration claim."""
    findings: list[Finding] = []
    skipped: list[str] = []
    checked = 0
    for doctype, note in doctypes.items():
        if not database.table_exists(doctype):
            skipped.append(f"database: tab{doctype} is not present")
            continue
        checked += 1
        count = int(database.rows(f"SELECT COUNT(*) FROM {_table_name(doctype)}")[0][0])
        if count:
            findings.append(
                Finding.from_rule(
                    rule,
                    f"database:tab{doctype}",
                    1,
                    f"{count} record(s) in tab{doctype}",
                    f"records: {count}; {note}",
                )
            )
    return findings, checked, skipped


def _saved_scripts(database: Database, rules: list[Rule]) -> tuple[list[Finding], int, list[str]]:
    """Apply existing source rules to Python and JavaScript stored in the site database."""
    findings: list[Finding] = []
    skipped: list[str] = []
    checked = 0
    for doctype, field, language in SAVED_SCRIPTS:
        if not database.table_exists(doctype):
            skipped.append(f"database: tab{doctype} is not installed")
            continue
        checked += 1
        query = (
            f"SELECT name, {field} FROM {_table_name(doctype)} "
            f"WHERE {field} IS NOT NULL AND {field} != ''"
        )
        for name, source in database.rows(query):
            filename = f"database:{doctype}/{name}"
            if language == "python":
                matches = scan_source(source, filename, rules)
            else:
                matches, _ = scan_js(source.encode(), filename, rules)
            findings.extend(
                finding.model_copy(
                    update={
                        "stage": "T-14",
                        "detail": _stored_detail(finding.detail, doctype, name),
                    }
                )
                for finding in matches
            )
    return findings, checked, skipped


def _stored_detail(detail: str, doctype: str, name: str) -> str:
    """Preserve matcher context and identify the database record containing the code."""
    stored = f"stored in {doctype}: {name}"
    return f"{detail}; {stored}" if detail else stored
