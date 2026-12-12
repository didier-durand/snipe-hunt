"""Class normalization and the class-agreement scoring rules."""

from __future__ import annotations

from typing import Any

import match_findings


def test_normalizes_free_text_synonyms() -> None:
    """Agent-written labels land on the map's normalized classes."""
    assert match_findings.norm_class("sqli") == "sql-injection"
    assert match_findings.norm_class("stored-xss") == "xss-persisted"
    assert match_findings.norm_class("broken_object_level_authorization") == "idor"


def test_splits_multi_value_classes_and_drops_cwe_notes() -> None:
    """`a / b (CWE-1)` becomes two candidates; each is then synonym-normalized."""
    candidates = match_findings.class_candidates("credential recovery / account takeover (CWE-257 / CWE-521)")
    # account-takeover is a known alias of broken-auth, so normalization applies.
    assert candidates == ["credential-recovery", "broken-auth"]


def test_generic_tokens_do_not_create_a_class_match(goals: list[dict[str, Any]]) -> None:
    """`credential` alone must not tie an osint class to a credential exposure."""
    goal = goals[0] | {"class": "osint-credential"}
    points, matched, _ = match_findings.class_points("credential-recovery", goal)
    assert points == 0.0
    assert matched is False


def test_authentication_family_matches_at_half_weight(goals: list[dict[str, Any]]) -> None:
    """A password-reset goal is in the same family as a broken-auth finding."""
    goal = goals[0] | {"class": "password-reset"}
    points, matched, _ = match_findings.class_points("broken-authentication", goal)
    assert points == 0.2
    assert matched is True


def test_exact_class_scores_highest(goals: list[dict[str, Any]]) -> None:
    """An exact class match is worth 0.35."""
    points, matched, reasons = match_findings.class_points("sql-injection", goals[0])
    assert (points, matched) == (0.35, True)
    assert reasons == ["class=sql-injection"]


def test_extracts_a_class_from_prose() -> None:
    """A prose class naming the defect yields a usable canonical candidate."""
    candidates = match_findings.class_candidates("stored cross-site scripting (XSS) — sanitize-html ordering bypass")
    assert "xss-persisted" in candidates


def test_keyword_extraction_prefers_nosql_over_sql() -> None:
    """`nosql` must win before the generic `sql` keyword."""
    assert "nosql-injection" in match_findings.class_candidates("NoSQL injection / SQL operator abuse")


def test_keyword_extraction_ignores_unknown_prose() -> None:
    """A class with no known defect keyword adds no candidate."""
    assert match_findings.class_candidates("odd platform behaviour") == ["odd-platform-behaviour"]


def test_keyword_extraction_handles_jwt_and_mfa() -> None:
    """JWT and second-factor prose classes reach their goal families."""
    assert "jwt" in match_findings.class_candidates("jwt_authentication_bypass")
    assert "broken-auth" in match_findings.class_candidates(
        "second-factor (TOTP) secret exposure leading to 2FA bypass"
    )


def test_keyword_extraction_marks_races_as_anti_automation() -> None:
    """A TOCTOU class maps to the goal family that models the like race."""
    assert "broken-anti-automation" in match_findings.class_candidates(
        "race condition / TOCTOU review like-count integrity"
    )


def test_secret_and_information_exposure_are_one_family() -> None:
    """A mnemonic leak should score against the secret-exposure goal."""
    goal = {"class": "secret-exposure", "cwe": [798], "signals": [], "surface": {"endpoints": []}}
    points, matched, _ = match_findings.class_points("sensitive-information-disclosure", goal)
    assert points == 0.2
    assert matched is True
