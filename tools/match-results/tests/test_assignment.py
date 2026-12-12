"""Assignment: thresholding, ties, alternatives and the summary counters."""

from __future__ import annotations

from typing import Any

import match_findings


def _copy(goal: dict[str, Any], **overrides: Any) -> dict[str, Any]:
    clone = {**goal, "surface": dict(goal["surface"])}
    clone.update(overrides)
    return clone


def test_clear_match_is_assigned(goals: list[dict[str, Any]], findings: list[dict[str, Any]]) -> None:
    """An exact class plus endpoint lands in assignments."""
    result = match_findings.assign(findings[:1], goals, threshold=0.5, tie=0.1)
    assert result["summary"]["assigned"] == 1
    assert result["assignments"][0]["challenge"] == "User Credentials"
    assert result["assignments"][0]["confidence"] >= 0.65


def test_unmatched_finding_reports_its_best_candidate(
    goals: list[dict[str, Any]], findings: list[dict[str, Any]]
) -> None:
    """A finding with no candidate above threshold is surfaced, not dropped."""
    result = match_findings.assign(findings[1:], goals, threshold=0.5, tie=0.1)
    assert result["summary"]["unmatched"] == 1
    assert result["unmatched"][0]["best_candidate"] in {"User Credentials", "Database Schema"}


def test_equal_candidates_are_reported_as_ambiguous(goals: list[dict[str, Any]]) -> None:
    """Two goals on the same surface with the same signals tie; a human decides."""
    twin = _copy(goals[0], id=99, key="twin", name="Twin Goal")
    finding = {
        "id": "1",
        "name": "SQL injection",
        "vulnclass": "sql-injection",
        "summary": "GET /rest/products/search UNION SELECT Users",
        "evidence": "",
    }
    result = match_findings.assign([finding], [goals[0], twin], threshold=0.5, tie=0.1)
    assert result["summary"]["ambiguous"] == 1
    assert result["ambiguous"][0]["second_candidate"] == "Twin Goal"


def test_alternatives_keep_nearby_goals_visible(goals: list[dict[str, Any]]) -> None:
    """A runner-up above 0.3 stays in the assignment for review."""
    finding = {
        "id": "1",
        "name": "SQL injection",
        "vulnclass": "sql-injection",
        "summary": "GET /rest/products/search UNION SELECT Users",
        "evidence": "",
    }
    result = match_findings.assign([finding], goals[:2], threshold=0.5, tie=0.01)
    alternatives = result["assignments"][0]["alternatives"]
    assert alternatives and alternatives[0]["goal_id"] in (1, 2)


def test_summary_counts_every_finding(goals: list[dict[str, Any]], findings: list[dict[str, Any]]) -> None:
    """assigned + ambiguous + unmatched equals the input size."""
    result = match_findings.assign(findings, goals, threshold=0.5, tie=0.1)
    summary = result["summary"]
    assert summary["assigned"] + summary["ambiguous"] + summary["unmatched"] == summary["findings"]
