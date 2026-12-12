"""Findings dossier renderer: parsing, ordering, sections and CLI."""

# pylint: disable=redefined-outer-name  # pytest injects fixtures by name

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

import render_findings as rf

NOW = datetime(2026, 12, 12, 9, 0, 0)


@pytest.fixture
def findings() -> list[dict[str, Any]]:
    """Two findings with the fields an ARTEX export carries."""
    return [
        {
            "id": "2",
            "finding_id": "2",
            "name": "Stored XSS",
            "vulnclass": "xss",
            "severity": "high",
            "status": "pending",
            "report_state": "draft",
            "summary": "Review body persisted",
            "evidence": "```\n<script>alert(1)</script>\n```",
            "report": "## Overview\nUnescaped review.\n\n## Impact\nSession theft.",
            "poe_level": 3,
            "verification_status": "unverified",
            "verification_note": "no proof traffic bound",
            "evidence_version": 1,
            "report_stale": True,
            "task_id": "4",
            "task_description": "Sweep",
            "ts": "2026-12-11T10:00:00Z",
            "assets": [{"id": "1", "type": "web", "label": "juice-shop:3000"}],
            "traffic_count": 0,
        },
        {
            "id": "1",
            "finding_id": "1",
            "vulnclass": "sql_injection",
            "severity": "critical",
            "status": "confirmed",
            "report_state": "none",
            "summary": "UNION dump",
            "evidence": "GET /rest/products/search?q=x",
            "report": "",
            "task_id": "4",
            "task_description": "Sweep",
            "ts": "2026-12-10T10:00:00Z",
            "traffic_bindings": [
                {
                    "id": 7,
                    "role": "request",
                    "note": "first probe",
                    "snapshot": {"method": "GET", "url": "http://t/rest/products/search", "status": 200},
                }
            ],
        },
    ]


def test_loads_a_plain_list_and_wrappers(tmp_path: Path, findings: list[dict[str, Any]]) -> None:
    """List, findings and data wrappers all load."""
    for payload in (findings, {"findings": findings}, {"data": findings}):
        path = tmp_path / "f.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        assert len(rf.load_export(path)) == 2


def test_rejects_wrong_shapes(tmp_path: Path) -> None:
    """A bare object or scalar is a hard error."""
    path = tmp_path / "f.json"
    path.write_text(json.dumps({"other": 1}), encoding="utf-8")
    with pytest.raises(ValueError):
        rf.load_export(path)
    path.write_text(json.dumps("nope"), encoding="utf-8")
    with pytest.raises(ValueError):
        rf.load_export(path)


def test_sort_is_severity_then_newest(findings: list[dict[str, Any]]) -> None:
    """Critical first; within a severity, the newest ts wins."""
    ordered = rf.sort_findings(findings)
    assert [f["id"] for f in ordered] == ["1", "2"]
    findings[1]["severity"] = "high"
    assert [f["id"] for f in rf.sort_findings(findings)] == ["2", "1"]


def test_title_fallbacks(findings: list[dict[str, Any]]) -> None:
    """name -> summary first sentence -> class -> Untitled."""
    assert rf.finding_title(findings[0]) == "Stored XSS"
    assert rf.finding_title({"summary": "First. Second", "id": "9"}) == "First"
    assert rf.finding_title({"vulnclass": "xss", "id": "9"}) == "xss"
    assert rf.finding_title({"id": "9"}) == "Untitled finding #9"


def test_fence_grows_past_inner_backticks() -> None:
    """Evidence containing ``` must not close the block."""
    assert rf.fence("a ``` b").startswith("````\n")


def test_shift_headings_nests_report_sections() -> None:
    """The reporter's ## sections become ### under the finding."""
    shifted = rf.shift_headings("## Overview\ntext\n###### Deep", 1)
    assert shifted.startswith("### Overview")
    assert "###### Deep" in shifted


def test_metadata_includes_quality_and_assets(findings: list[dict[str, Any]]) -> None:
    """PoE, verification, staleness, assets and bindings are rendered."""
    text = rf.metadata_bullets(findings[0])
    assert "- **Proof-of-exploit level**: 3" in text
    assert "unverified — no proof traffic bound" in text
    assert "Evidence version**: 1 (stale" in text
    assert "web juice-shop:3000" in text


def test_traffic_bindings_are_listed(findings: list[dict[str, Any]]) -> None:
    """Bindings show method, URL, status and note."""
    text = rf.bindings_block(findings[1])
    assert "role request" in text
    assert "`GET http://t/rest/products/search`" in text
    assert "first probe" in text


def test_render_contains_summary_index_and_findings(findings: list[dict[str, Any]]) -> None:
    """The full document has a summary table, an index and one section each."""
    text = rf.render(findings, "f.json", "My title", NOW)
    assert text.startswith("# My title")
    assert "| Critical | 1 |" in text
    assert "## Index" in text
    assert "## 1. [CRITICAL] UNION dump" in text
    assert "**Detailed report**" not in text.split("## 1.")[1].split("## 2.")[0]
    assert "### Overview" in text


def test_empty_export_is_explicit() -> None:
    """No findings prints a sentence, not an empty shell."""
    text = rf.render([], "f.json", "T", NOW)
    assert "_No findings in this export._" in text


def test_severity_filter(findings: list[dict[str, Any]]) -> None:
    """The filter keeps only the requested severities."""
    assert [f["id"] for f in rf.filter_severity(findings, ["critical"])] == ["1"]
    assert len(rf.filter_severity(findings, [])) == 2


def test_safe_filename_and_split(tmp_path: Path, findings: list[dict[str, Any]]) -> None:
    """Split files are named by severity, title and id."""
    written = rf.write_split(findings, tmp_path / "out")
    assert len(written) == 2
    assert written[0].name == "critical_UNION_dump_1.md"


def test_cli_writes_file_and_split(tmp_path: Path, findings: list[dict[str, Any]]) -> None:
    """CLI --out and --split both work and report to stderr."""
    src = tmp_path / "f.json"
    src.write_text(json.dumps(findings), encoding="utf-8")
    out = tmp_path / "r.md"
    assert rf.main(["--input", str(src), "--out", str(out), "--split", str(tmp_path / "s")]) == 0
    assert out.exists() and "## Summary" in out.read_text(encoding="utf-8")
    assert len(list((tmp_path / "s").glob("*.md"))) == 2


def test_cli_errors_exit_two(tmp_path: Path) -> None:
    """Missing or malformed input is a handled exit 2."""
    assert rf.main(["--input", str(tmp_path / "missing.json")]) == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{nope", encoding="utf-8")
    assert rf.main(["--input", str(bad)]) == 2


def test_slug_matches_github_conventions() -> None:
    """Punctuation is dropped, spaces become hyphens, duplicates get a suffix."""
    assert rf.github_slug("1. Scoreboard") == "1-scoreboard"
    assert rf.github_slug("Findings — High") == "findings--high"
    assert rf.github_slug("🚀 Features") == "-features"
    slugger = rf.Slugger()
    assert slugger.slug("Same") == "same"
    assert slugger.slug("Same") == "same-1"


def test_index_links_resolve_to_the_detail_sections() -> None:
    """Every index link points at a heading slug in the same document."""
    findings = [{"id": str(i), "name": f"Finding {i}", "severity": "low", "summary": "x"} for i in range(1, 3)]
    text = rf.render(findings, "f.json", "T", NOW)
    refs = re.findall(r"\]\(#([^)]+)\)", text)
    heads = re.findall(r"^## (.+)$", text, re.M)
    slugger = rf.Slugger()
    anchors = {slugger.slug(head) for head in heads}
    assert refs and all(ref in anchors for ref in refs)
