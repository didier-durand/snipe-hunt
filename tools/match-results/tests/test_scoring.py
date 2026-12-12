"""Scoring: weights, the class gate, signal placement and CWE agreement."""

from __future__ import annotations

from typing import Any

import match_findings


def test_exact_class_endpoint_and_signals_reach_the_top(goals: list[dict[str, Any]]) -> None:
    """Everything agrees: a confident assignment."""
    finding = {
        "name": "SQL injection",
        "vulnclass": "sql-injection",
        "summary": "GET /rest/products/search UNION SELECT returns Users",
        "evidence": "",
        "traffic_bindings": [],
    }
    score, reasons = match_findings.score(finding, goals[0])
    assert score >= 0.9
    assert any(r.startswith("class=") for r in reasons)
    assert any(r.startswith("endpoint ") for r in reasons)


def test_endpoint_only_match_is_capped_below_the_threshold(goals: list[dict[str, Any]]) -> None:
    """An endpoint mentioned in a report is not a diagnosis without a class."""
    finding = {
        "name": "Cross-user PDF disclosure",
        "vulnclass": "information disclosure",
        "summary": "GET /rest/products/search appears in the affected scope",
        "evidence": "",
        "traffic_bindings": [],
    }
    score, _ = match_findings.score(finding, goals[0])
    assert score <= 0.45


def test_header_signals_outweigh_body_signals(goals: list[dict[str, Any]]) -> None:
    """0.08 in the header, 0.04 when the term only appears in the body."""
    header = {"name": "", "vulnclass": "", "summary": "UNION SELECT", "evidence": ""}
    body = {"name": "", "vulnclass": "", "summary": "", "evidence": "UNION SELECT"}
    head_score, _ = match_findings.score(header, goals[0])
    body_score, _ = match_findings.score(body, goals[0])
    assert head_score > body_score


def test_cwe_agreement_adds_a_small_bonus(goals: list[dict[str, Any]]) -> None:
    """A stated CWE-89 supports an SQL injection goal."""
    finding = {
        "name": "",
        "vulnclass": "",
        "summary": "CWE-89",
        "evidence": "",
        "traffic_bindings": [],
    }
    _, reasons = match_findings.score(finding, goals[0])
    assert any(r.startswith("cwe [89]") for r in reasons)


def test_score_is_capped_at_one(goals: list[dict[str, Any]]) -> None:
    """Signals cannot push a score above 1.0."""
    finding = {
        "name": "SQL injection UNION SELECT Users",
        "vulnclass": "sql-injection",
        "summary": "GET /rest/products/search UNION SELECT Users CWE-89",
        "evidence": "UNION SELECT Users",
        "traffic_bindings": [],
    }
    score, _ = match_findings.score(finding, goals[0])
    assert score == 1.0


def test_regex_signals_match_alg_none_variants() -> None:
    """`re:` signals cover quoting and spacing variants of the same payload."""
    goal = {"class": "jwt", "cwe": [347], "signals": ["re:alg[^a-z0-9]{0,6}none"], "surface": {"endpoints": []}}
    for summary in ("alg=none token accepted", '"alg": "none" accepted', "alg : none"):
        finding = {"name": "", "vulnclass": "", "summary": summary, "evidence": ""}
        points, reasons = match_findings.signal_points(finding, goal, summary.lower())
        assert points == 0.10, summary
        assert reasons == ["signal 're:alg[^a-z0-9]{0,6}none'"]


def test_invalid_regex_signal_is_ignored() -> None:
    """A broken pattern must not crash or score."""
    goal = {"class": "x", "cwe": [], "signals": ["re:unclosed("], "surface": {"endpoints": []}}
    finding = {"name": "", "vulnclass": "", "summary": "", "evidence": ""}
    assert match_findings.signal_points(finding, goal, "") == (0.0, [])
