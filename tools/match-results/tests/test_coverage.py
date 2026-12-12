"""Run coverage: tie band, per-goal rollup, report rendering and CLI exit codes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

import coverage_report


def test_band_keeps_near_scores_as_tied() -> None:
    """Goals within the band of the best score are returned together."""
    goal = {
        "id": 1,
        "name": "A",
        "class": "x",
        "cwe": [],
        "signals": [],
        "surface": {"endpoints": [], "params": []},
        "verifier": "request",
        "category": "Miscellaneous",
        "difficulty": 1,
        "tags": [],
        "constraints": {"disabled_env": [], "danger_zone": False},
    }
    tied_a = goal | {"id": 1, "name": "A"}
    tied_b = goal | {"id": 2, "name": "B"}
    finding = {"name": "", "vulnclass": "", "summary": "", "evidence": ""}
    best, tied = coverage_report.candidates(finding, [tied_a, tied_b], threshold=0.0, band=0.05)
    assert best == 0.0
    assert {g["name"] for g in tied} == {"A", "B"}


def test_collect_rolls_findings_up_per_goal(goals: list[dict[str, Any]], findings: list[dict[str, Any]]) -> None:
    """One finding can discover several tied goals; the other is unmatched."""
    data = coverage_report.collect(findings, goals, threshold=0.5, band=0.05)
    assert data["matched"] == 1
    assert data["findings"] == 2
    assert data["per_goal"]
    assert data["unmatched"][0]["best_goal"]["name"] in {"User Credentials", "Database Schema"}


def test_report_contains_the_decisions_and_the_caveat(
    goals: list[dict[str, Any]], findings: list[dict[str, Any]]
) -> None:
    """The rendered report states counts, both sections and the not-solving caveat."""
    data = coverage_report.collect(findings, goals, threshold=0.5, band=0.05)
    data.update(threshold=0.5, band=0.05)
    report = coverage_report.build_report(Path("f.json"), goals, data)
    assert "Goals discovered" in report
    assert "## Discovered goals" in report
    assert "## Goals not discovered" in report
    assert "## Findings outside the challenge model" in report
    assert "discovery, not solving" in report


def test_cli_writes_the_report(tmp_path: Path, goals: list[dict[str, Any]], findings: list[dict[str, Any]]) -> None:
    """`main` reads findings and map, writes the report, returns 0."""
    findings_path = tmp_path / "f.json"
    findings_path.write_text(__import__("json").dumps(findings), encoding="utf-8")
    map_path = tmp_path / "map.yaml"
    map_path.write_text(yaml.safe_dump({"goals": goals}), encoding="utf-8")
    out = tmp_path / "report.md"
    assert coverage_report.main(["--findings", str(findings_path), "--map", str(map_path), "--out", str(out)]) == 0
    assert "Goals discovered" in out.read_text(encoding="utf-8")


def test_cli_rejects_a_missing_findings_file(tmp_path: Path) -> None:
    """Unreadable input is a loud exit 2, not a traceback."""
    assert coverage_report.main(["--findings", str(tmp_path / "missing.json")]) == 2
