"""Endpoint extraction and conformance scoring."""

from __future__ import annotations

from typing import Any

import match_findings


def _finding(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"name": "", "vulnclass": "", "summary": "", "evidence": ""}
    base.update(overrides)
    return base


def test_method_and_path_match_scores_one() -> None:
    """Same verb and path is a full endpoint match."""
    found = [("GET", "/rest/products/search", 1.0)]
    assert match_findings.endpoint_score("GET /rest/products/search", found) == 1.0


def test_method_mismatch_halves_the_score() -> None:
    """The path alone is worth half: the verifier observes a specific verb."""
    found = [("POST", "/rest/products/search", 1.0)]
    assert match_findings.endpoint_score("GET /rest/products/search", found) == 0.5


def test_path_parameter_matches_one_segment() -> None:
    """`:id` consumes exactly one path segment."""
    found = [("GET", "/rest/basket/6", 1.0)]
    assert match_findings.endpoint_score("GET /rest/basket/:id", found) == 1.0
    assert match_findings.endpoint_score("GET /rest/basket/:id/items", found) == 0.0


def test_query_string_is_stripped_before_matching() -> None:
    """A URL with a query string still matches its path."""
    finding = _finding(summary="GET /rest/products/search?q=x")
    endpoints = match_findings.finding_endpoints(finding)
    assert ("GET", "/rest/products/search", 1.0) in endpoints


def test_body_endpoints_carry_reduced_weight() -> None:
    """An endpoint cited only in the long body must not outrank the finding's point."""
    finding = _finding(
        name="KeePass vault",
        summary="Downloads a KeePass database",
        evidence="later scope: GET /ftp/incident-support.kdbx and POST /rest/user/login",
    )
    weights = {(m, p): w for m, p, w in match_findings.finding_endpoints(finding)}
    assert weights[("GET", "/ftp/incident-support.kdbx")] == 0.3
    assert weights[("POST", "/rest/user/login")] == 0.3


def test_traffic_bindings_are_the_strongest_source() -> None:
    """Bindings taken from the export win over text extraction."""
    finding = _finding(
        summary="no endpoint here",
        traffic_bindings=[{"snapshot": {"method": "GET", "url": "https://t/api/Users?x=1"}}],
    )
    assert match_findings.finding_endpoints(finding) == [("GET", "/api/Users", 1.0)]
