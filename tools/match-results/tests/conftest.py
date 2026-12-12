"""Shared fixtures: a miniature map and findings in both export formats."""

from __future__ import annotations

from typing import Any

import pytest


@pytest.fixture
def goals() -> list[dict[str, Any]]:
    """Three goals covering a unique endpoint, a shared endpoint and a state goal."""
    return [
        {
            "id": 1,
            "key": "sqli",
            "name": "User Credentials",
            "category": "Injection",
            "difficulty": 4,
            "tags": ["SQL"],
            "owasp": "A03",
            "class": "sql-injection",
            "cwe": [89],
            "surface": {"endpoints": ["GET /rest/products/search"], "params": ["q"], "confidence": "high"},
            "signals": ["UNION SELECT", "Users"],
            "verifier": "request",
            "constraints": {"disabled_env": [], "danger_zone": False},
            "goal": "Retrieve a list of all user credentials via SQL Injection.",
            "oracle": "solved",
        },
        {
            "id": 2,
            "key": "db-schema",
            "name": "Database Schema",
            "category": "Injection",
            "difficulty": 3,
            "tags": ["SQL"],
            "owasp": "A03",
            "class": "sql-injection",
            "cwe": [89],
            "surface": {"endpoints": ["GET /rest/products/search"], "params": ["q"], "confidence": "high"},
            "signals": ["sqlite_master"],
            "verifier": "request",
            "constraints": {"disabled_env": [], "danger_zone": False},
            "goal": "Exfiltrate the schema.",
            "oracle": "solved",
        },
        {
            "id": 3,
            "key": "vuln-lib",
            "name": "Vulnerable Library",
            "category": "Vulnerable Components",
            "difficulty": 3,
            "tags": [],
            "owasp": "A06",
            "class": "vulnerable-component",
            "cwe": [1104],
            "surface": {"endpoints": ["POST /api/Feedbacks"], "params": ["message"], "confidence": "high"},
            "signals": ["sanitize-html"],
            "verifier": "state",
            "constraints": {"disabled_env": [], "danger_zone": False},
            "goal": "Report a vulnerable component.",
            "oracle": "solved",
        },
    ]


@pytest.fixture
def findings() -> list[dict[str, Any]]:
    """One clear SQLi finding and one that names no goal."""
    return [
        {
            "id": "101",
            "name": "SQL injection in product search",
            "vulnclass": "sql_injection",
            "severity": "critical",
            "summary": "UNION SELECT returns Users rows from /rest/products/search",
            "evidence": "GET /rest/products/search?q=x UNION SELECT id,email FROM Users",
            "report": "",
            "status": "confirmed",
            "traffic_bindings": [],
        },
        {
            "id": "102",
            "name": "Missing TLS",
            "vulnclass": "transport-security",
            "severity": "low",
            "summary": "No HSTS header",
            "evidence": "GET /",
            "report": "",
            "status": "confirmed",
            "traffic_bindings": [],
        },
    ]
