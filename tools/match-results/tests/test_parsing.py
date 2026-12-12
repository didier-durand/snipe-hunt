"""Export loading: JSON shapes and the single-file Markdown summary."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import match_findings


def test_loads_a_plain_json_list(tmp_path: Path) -> None:
    """A list export is read as-is."""
    path = tmp_path / "f.json"
    path.write_text(json.dumps([{"id": "1", "name": "x"}]), encoding="utf-8")
    assert match_findings.load_findings(path)[0]["name"] == "x"


def test_loads_json_under_findings_key(tmp_path: Path) -> None:
    """The {'findings': [...]} wrapper is accepted."""
    path = tmp_path / "f.json"
    path.write_text(json.dumps({"findings": [{"id": "1"}]}), encoding="utf-8")
    assert len(match_findings.load_findings(path)) == 1


def test_loads_json_under_data_key(tmp_path: Path) -> None:
    """The {'data': [...]} wrapper is accepted."""
    path = tmp_path / "f.json"
    path.write_text(json.dumps({"data": [{"id": "1"}, {"id": "2"}]}), encoding="utf-8")
    assert len(match_findings.load_findings(path)) == 2


def test_parses_the_markdown_summary_export(tmp_path: Path) -> None:
    """A Markdown export yields one finding per heading, with fields and body."""
    path = tmp_path / "findings.md"
    path.write_text(
        "# Vulnerability Findings Summary Report\n\n"
        "### 1. [CRITICAL] SQL injection\n\n"
        "- **Class**: sql_injection\n"
        "- **Status**: confirmed\n"
        "- **Finding record**: #7\n\n"
        "The q parameter is injectable.\n\n**Evidence:**\n\n```\nGET /rest/products/search?q=x\n```\n",
        encoding="utf-8",
    )
    parsed = match_findings.load_findings(path)
    assert len(parsed) == 1
    finding = parsed[0]
    assert finding["id"] == "7"
    assert finding["vulnclass"] == "sql_injection"
    assert finding["summary"].startswith("The q parameter")
    assert "GET /rest/products/search" in finding["evidence"]


def test_rejects_a_non_list_payload(tmp_path: Path) -> None:
    """A JSON object without findings/data is a hard error, not an empty list."""
    path = tmp_path / "f.json"
    path.write_text(json.dumps({"other": 1}), encoding="utf-8")
    with pytest.raises(ValueError):
        match_findings.load_findings(path)
