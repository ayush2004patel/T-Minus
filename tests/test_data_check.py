"""Tests for read-only T-14 data checks without a live database."""

import json
from collections.abc import Iterable
from pathlib import Path

import pytest

from tminus.engine.data_check import (
    Database,
    DataCheckError,
    SiteDatabase,
    _parse_xml_rows,
    check_site_data,
)
from tminus.engine.loader import load_rules


class FakeDatabase(Database):
    """Return fixed rows for the narrow SELECT statements made by T-14."""

    def __init__(self, tables: Iterable[str], rows: dict[str, list[tuple[str, ...]]]) -> None:
        self.tables = set(tables)
        self.result_rows = rows
        self.queries: list[str] = []

    def table_exists(self, table: str) -> bool:
        """Answer from the supplied table set."""
        return table in self.tables

    def rows(self, query: str) -> list[tuple[str, ...]]:
        """Answer by matching the table name included in the fixed query."""
        self.queries.append(query)
        for key, value in self.result_rows.items():
            if key in query:
                return value
        return []


def _target_source(tmp_path: Path) -> Path:
    """Create a minimal v16-style DocType source tree for Custom Field fixtures."""
    source = tmp_path / "frappe-v16"
    doctype = source / "frappe" / "core" / "doctype" / "sample"
    doctype.mkdir(parents=True)
    (doctype / "sample.json").write_text(
        '{"doctype": "DocType", "name": "Sample", "fields": [{"fieldname": "new_field"}]}'
    )
    return source


def test_data_rules_report_invalid_json_removed_records_and_saved_code() -> None:
    """All shipped T-14 checks produce evidence with database record locations."""
    database = FakeDatabase(
        {"Sales Invoice Item", "Blog Post", "Server Script"},
        {
            "`tabSales Invoice Item`": [("SINV-ITEM-1", "SINV-0001")],
            "`tabBlog Post`": [("2",)],
            "`tabServer Script`": [("legacy", "import imp\n")],
        },
    )
    result = check_site_data(database, load_rules("v16"))
    assert result.check_kind == "data"
    assert {finding.rule_id for finding in result.findings} >= {
        "v16-invalid-item-tax-rate-json",
        "v16-removed-doctypes-with-records",
        "v16-removed-python-stdlib",
    }
    stored = next(item for item in result.findings if item.rule_id == "v16-removed-python-stdlib")
    assert stored.stage == "T-14"
    assert stored.file == "database:Server Script/legacy"
    assert "stored in Server Script: legacy" in stored.detail


def test_clean_data_has_no_findings() -> None:
    """Existing tables with valid data must not be reported."""
    database = FakeDatabase(
        {"Sales Invoice Item", "Blog Post", "Server Script", "Client Script"},
        {
            "`tabSales Invoice Item`": [],
            "`tabBlog Post`": [("0",)],
            "`tabServer Script`": [("safe", "value = 1\n")],
            "`tabClient Script`": [("safe", "frappe.ui.form.on('ToDo', {})")],
        },
    )
    result = check_site_data(database, load_rules("v16"))
    assert result.findings == []


def test_custom_field_collision_uses_supplied_target_source(tmp_path: Path) -> None:
    """Only fields read from an explicit v16 source tree can trigger a collision finding."""
    source = _target_source(tmp_path)
    database = FakeDatabase(
        {"Custom Field"}, {"`tabCustom Field`": [("Sample-new_field", "Sample", "new_field")]}
    )
    result = check_site_data(database, load_rules("v16"), [source])
    finding = next(
        item
        for item in result.findings
        if item.rule_id == "v16-custom-fields-collide-with-target-fields"
    )
    assert finding.snippet == "Sample.new_field (Sample-new_field)"


def test_custom_field_collision_is_skipped_without_target_source() -> None:
    """T-MINUS refuses to invent target-standard fields when no v16 source was supplied."""
    result = check_site_data(FakeDatabase({"Custom Field"}, {}), load_rules("v16"))
    assert "needs at least one --target-app" in "\n".join(result.skipped)


def test_site_config_requires_connection_fields(tmp_path: Path) -> None:
    """A site configuration without DB credentials fails before a connection attempt."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "site_config.json").write_text('{"db_name": "site"}')
    with pytest.raises(DataCheckError, match="missing db_password"):
        SiteDatabase.from_site(site)


@pytest.mark.parametrize(("extra", "user"), [({}, "site"), ({"db_user": "other"}, "other")])
def test_site_config_user_defaults_to_database_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extra: dict[str, str], user: str
) -> None:
    """Frappe v15 writes no db_user and logs in with the database name."""
    monkeypatch.setattr("shutil.which", lambda name: name)
    config = {"db_name": "site", "db_password": "secret", **extra}
    (tmp_path / "site_config.json").write_text(json.dumps(config))
    assert SiteDatabase.from_site(tmp_path).user == user


def test_database_rejects_non_select_queries() -> None:
    """The database boundary refuses a write even if a future check is coded incorrectly."""
    database = SiteDatabase("db", "user", "password", "localhost", 3306, "mariadb")
    with pytest.raises(DataCheckError, match="SELECT"):
        database.rows("DELETE FROM tabUser")


def test_xml_result_parser_preserves_multiline_saved_script() -> None:
    """The MariaDB transport must not truncate a Server Script at its first newline."""
    output = """<?xml version=\"1.0\"?>
<resultset statement=\"SELECT\">
  <row><field name=\"name\">legacy</field><field name=\"script\">import imp\nvalue = 1</field></row>
</resultset>"""
    assert _parse_xml_rows(output) == [("legacy", "import imp\nvalue = 1")]


def test_every_data_rule_has_a_violation_and_a_clean_fixture(tmp_path: Path) -> None:
    """Adding a T-14 rule requires both a positive and a clean database fixture."""
    rules = load_rules("v16")
    data_rule_ids = {rule.id for rule in rules if rule.stage == "T-14"}
    source = _target_source(tmp_path)
    violating = FakeDatabase(
        {"Sales Invoice Item", "Blog Post", "Custom Field"},
        {
            "`tabSales Invoice Item`": [("SINV-ITEM-1", "SINV-0001")],
            "`tabBlog Post`": [("1",)],
            "`tabCustom Field`": [("Sample-new_field", "Sample", "new_field")],
        },
    )
    clean = FakeDatabase(
        {"Sales Invoice Item", "Blog Post", "Custom Field"},
        {
            "`tabSales Invoice Item`": [],
            "`tabBlog Post`": [("0",)],
            "`tabCustom Field`": [("Other-safe", "Other", "safe")],
        },
    )
    found = {item.rule_id for item in check_site_data(violating, rules, [source]).findings}
    assert found & data_rule_ids == data_rule_ids
    assert not (
        {item.rule_id for item in check_site_data(clean, rules, [source]).findings} & data_rule_ids
    )
