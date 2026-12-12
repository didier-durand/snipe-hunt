"""Assign ARTEX findings to OWASP Juice Shop challenges.

Reads an ARTEX findings export (JSON, or the single-file Markdown summary) and the curated map
(`juice-shop-vuln-map.yaml`), scores every finding against every goal, and writes
the best candidate per finding with a confidence and the reasons behind it.
Ties and findings with no candidate above threshold are reported separately.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

# Finding side: map free-text vuln classes onto the map's normalized classes.
CLASS_SYNONYMS = {
    "sqli": "sql-injection",
    "sql-injection": "sql-injection",
    "nosqli": "nosql-injection",
    "nosql-injection": "nosql-injection",
    "xss": "xss",
    "stored-xss": "xss-persisted",
    "persistent-xss": "xss-persisted",
    "reflected-xss": "xss-reflected",
    "dom-xss": "xss-dom",
    "jwt": "jwt",
    "idor": "idor",
    "bola": "idor",
    "broken-access-control": "idor",
    "broken-object-level-authorization": "idor",
    "broken-function-level-authorization": "missing-authz",
    "missing-authentication": "missing-authz",
    "missing-authorization": "missing-authz",
    "insufficient-reauthentication": "broken-auth",
    "authentication-bypass": "broken-auth",
    "weak-credentials": "weak-password",
    "secret-exposure": "info-disclosure",
    "account-takeover": "broken-auth",
    "sensitive-information-disclosure": "info-disclosure",
    "access-control": "idor",
    "csrf": "csrf",
    "ssrf": "ssrf",
    "ssti": "ssti",
    "template-injection": "ssti",
    "xxe": "xxe",
    "open-redirect": "open-redirect",
    "path-traversal": "path-traversal",
    "directory-traversal": "path-traversal",
    "lfi": "path-traversal",
    "arbitrary-file-write": "arbitrary-file-write",
    "unrestricted-upload": "unrestricted-upload",
    "deserialization": "deserialization",
    "insecure-deserialization": "deserialization",
    "info-disclosure": "info-disclosure",
    "information-disclosure": "info-disclosure",
    "sensitive-data-exposure": "info-disclosure",
    "exposed-metrics": "exposed-metrics",
    "weak-password": "weak-password",
    "password-reset": "password-reset",
    "broken-authentication": "broken-auth",
    "authentication": "broken-auth",
    "vulnerable-component": "vulnerable-component",
    "outdated-component": "vulnerable-component",
    "misconfig": "misconfig",
    "misconfiguration": "misconfig",
    "business-logic": "business-logic",
    "llm-prompt-injection": "llm-prompt-injection",
    "prompt-injection": "llm-prompt-injection",
}

# Same family but different member: still a partial class match.
FAMILIES = {
    "xss": {"xss", "xss-persisted", "xss-reflected", "xss-dom"},
    "sql-injection": {"sql-injection"},
    "nosql-injection": {"nosql-injection"},
    "jwt": {"jwt", "broken-auth"},
    "idor": {"idor", "missing-authz", "csrf"},
    "misconfig": {"misconfig", "exposed-metrics", "logging-failure"},
    "vulnerable-component": {"vulnerable-component", "crypto"},
    "broken-auth": {"broken-auth", "password-reset", "weak-password"},
    "info-disclosure": {"info-disclosure", "secret-exposure", "leaked-credentials"},
}

# Words too generic to imply a class on their own: "credential" in two unrelated
# classes must not create a family match.
GENERIC_TOKENS = {
    "access",
    "account",
    "authentication",
    "authorization",
    "broken",
    "bypass",
    "client",
    "control",
    "credential",
    "credentials",
    "data",
    "disclosure",
    "exposure",
    "file",
    "function",
    "information",
    "insufficient",
    "level",
    "missing",
    "object",
    "read",
    "recovery",
    "request",
    "sensitive",
    "server",
    "session",
    "side",
    "token",
    "user",
    "users",
    "write",
}

PATH_RE = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b\s+(https?://[^\s\"'<>]+|/[^\s\"'<>]*)")
CWE_RE = re.compile(r"CWE-(\d+)", re.IGNORECASE)


def norm_class(value: str) -> str:
    """Normalize a free-text vuln class label."""
    raw = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return CLASS_SYNONYMS.get(raw, raw)


def family(cls: str) -> set[str]:
    """Class family: goals in the same family are partial matches."""
    for members in FAMILIES.values():
        if cls in members:
            return members
    return {cls}


# Prose class fields often name the defect inside a sentence ("stored cross-site
# scripting (XSS) — sanitize-html bypass ..."). Longest/most specific phrase first;
# the first hit is appended as an extra candidate so exact scoring can fire.
CLASS_KEYWORDS: tuple[tuple[str, str], ...] = (
    ("nosql", "nosql-injection"),
    ("stored cross-site", "xss-persisted"),
    ("persistent xss", "xss-persisted"),
    ("dom-based", "xss-dom"),
    ("dom xss", "xss-dom"),
    ("reflected", "xss-reflected"),
    ("cross-site request forgery", "csrf"),
    ("cross-site scripting", "xss"),
    ("sql injection", "sql-injection"),
    ("sqli", "sql-injection"),
    ("xss", "xss"),
    ("server-side template", "ssti"),
    ("ssti", "ssti"),
    ("template injection", "ssti"),
    ("ssrf", "ssrf"),
    ("csrf", "csrf"),
    ("xml external", "xxe"),
    ("xxe", "xxe"),
    ("deserial", "deserialization"),
    ("object-level", "idor"),
    ("object level", "idor"),
    ("bola", "idor"),
    ("idor", "idor"),
    ("function-level", "missing-authz"),
    ("function level", "missing-authz"),
    ("missing authorization", "missing-authz"),
    ("open redirect", "open-redirect"),
    ("path traversal", "path-traversal"),
    ("traversal", "path-traversal"),
    ("null byte", "path-traversal"),
    ("prompt injection", "llm-prompt-injection"),
    ("brute force", "brute-force"),
    ("password reset", "password-reset"),
    ("jwt", "jwt"),
    ("2fa", "broken-auth"),
    ("totp", "broken-auth"),
    ("mfa", "broken-auth"),
    ("race condition", "broken-anti-automation"),
    ("toctou", "broken-anti-automation"),
)


def class_candidates(value: str) -> list[str]:
    """Split a free-text class field into normalized candidates.

    ARTEX classes are agent-written, e.g. `sql_injection`, or
    `credential recovery / account takeover (CWE-257 / CWE-521)`, or a prose
    sentence naming the defect. Prose gets one keyword-derived candidate appended.
    """
    text = re.sub(r"\([^)]*\)", "", value or "")
    parts = re.split(r"\s*[/,;&+]\s*", text)
    candidates = [c for c in (norm_class(part) for part in parts) if c]
    words = re.sub(r"[^a-z0-9]+", " ", (value or "").lower())
    for phrase, canonical in CLASS_KEYWORDS:
        needle = re.sub(r"[^a-z0-9]+", " ", phrase)
        if needle in words and canonical not in candidates:
            candidates.append(canonical)
            break
    return candidates


def finding_text(finding: dict[str, Any]) -> str:
    """Concatenate every textual field that may carry exploit evidence."""
    parts = [str(finding.get(k) or "") for k in ("name", "vulnclass", "summary", "evidence", "report", "status")]
    for binding in finding.get("traffic_bindings") or []:
        snap = binding.get("snapshot") or {}
        parts.extend([str(snap.get("method") or ""), str(snap.get("url") or "")])
    return "\n".join(parts)


def finding_endpoints(finding: dict[str, Any]) -> list[tuple[str, str, float]]:
    """(method, path, weight) triples; a report's scope lists do not outrank its point.

    Traffic bindings are the strongest evidence (weight 1.0, single endpoint). Without
    them, an endpoint in the title/class/summary is what the finding is *about*
    (1.0); an endpoint mentioned only in the long body (affected scope, dedup notes,
    reproduction of neighbours) still counts but at half weight.
    """
    seen: list[tuple[str, str, float]] = []
    for binding in finding.get("traffic_bindings") or []:
        snap = binding.get("snapshot") or {}
        method = str(snap.get("method") or "").upper()
        path = re.sub(r"^https?://[^/]+", "", str(snap.get("url") or "")).split("?")[0]
        if method and path:
            seen.append((method, path, 1.0))
    if seen:
        return seen
    head = " ".join(str(finding.get(k) or "") for k in ("name", "vulnclass", "summary"))
    strongest: dict[tuple[str, str], float] = {}
    for text, weight in ((head, 1.0), (finding_text(finding), 0.3)):
        for method, target in PATH_RE.findall(text):
            path = re.sub(r"^https?://[^/]+", "", target).split("?")[0].rstrip("`',.;:)]")
            key = (method, path)
            strongest[key] = max(strongest.get(key, 0.0), weight)
    return [(method, path, weight) for (method, path), weight in strongest.items()]


def endpoint_score(goal_endpoint: str, endpoints: list[tuple[str, str, float]]) -> float:
    """Best weight-adjusted conformance of one map endpoint against the finding's."""
    try:
        goal_method, goal_path = goal_endpoint.split(" ", 1)
    except ValueError:
        return 0.0
    goal_method = goal_method.upper()
    pattern = re.escape(goal_path).replace(r"\:", ":")
    pattern = re.sub(r":[\w]+", r"[^/]+", pattern)
    regex = re.compile(rf"^{pattern}/?$")
    best = 0.0
    for method, path, weight in endpoints:
        if not regex.match(path):
            continue
        conformance = 1.0 if method == goal_method else 0.5
        best = max(best, conformance * weight)
    return best


def class_points(value: str, goal: dict[str, Any]) -> tuple[float, bool, list[str]]:
    """Class agreement: exact 0.35, family 0.2, token 0.12, none 0."""
    candidates = class_candidates(value)
    exact = [c for c in candidates if c == goal["class"]]
    near = [c for c in candidates if c != goal["class"] and (c in family(goal["class"]) or goal["class"] in family(c))]
    tokens = set(goal["class"].split("-")) | set(family(goal["class"]))
    fuzzy = [c for c in candidates if c not in exact + near and (tokens & set(c.split("-"))) - GENERIC_TOKENS]
    if exact:
        return 0.35, True, [f"class={exact[0]}"]
    if near:
        return 0.2, True, [f"class family {near[0]}~{goal['class']}"]
    if fuzzy:
        return 0.12, True, [f"class token {fuzzy[0]}~{goal['class']}"]
    return 0.0, False, []


def header_text(finding: dict[str, Any]) -> str:
    """Title, class and summary: what the finding is *about*, not its scope lists."""
    return " ".join(str(finding.get(k) or "") for k in ("name", "vulnclass", "summary")).lower()


def signal_hit(signal: str, haystack: str) -> bool:
    """Literal substring, or a regex when the signal is prefixed with `re:`."""
    needle = (signal or "").strip()
    if not needle:
        return False
    if needle.lower().startswith("re:"):
        try:
            return re.search(needle[3:], haystack, re.IGNORECASE) is not None
        except re.error:
            return False
    return needle.lower() in haystack


def signal_points(finding: dict[str, Any], goal: dict[str, Any], text: str) -> tuple[float, list[str]]:
    """Signal hits: 0.10 in the header, 0.03 when found only in the body."""
    head = header_text(finding)
    points = 0.0
    reasons: list[str] = []
    for signal in goal["signals"]:
        if signal_hit(signal, head):
            points += 0.10
            reasons.append(f"signal '{signal}'")
        elif signal_hit(signal, text):
            points += 0.03
            reasons.append(f"signal '{signal}' (body)")
    return points, reasons


def header_evidence(finding: dict[str, Any], goal: dict[str, Any], endpoints: list[tuple[str, str, float]]) -> bool:
    """True when the header carries an endpoint or signal for this goal."""
    head = header_text(finding)
    head_endpoint = any(
        endpoint_score(ep, [item for item in endpoints if item[2] == 1.0]) for ep in goal["surface"]["endpoints"] if ep
    )
    return head_endpoint or any(signal_hit(s, head) for s in goal["signals"] if s)


def best_endpoint(goal: dict[str, Any], endpoints: list[tuple[str, str, float]]) -> tuple[float, list[str]]:
    """Highest conformance among the goal's endpoints, with the matching one named."""
    best = 0.0
    reasons: list[str] = []
    for ep in goal["surface"]["endpoints"]:
        if not ep:
            continue
        hit = endpoint_score(ep, endpoints)
        if hit > best:
            best = hit
            reasons = [f"endpoint {ep}"]
    return best, reasons


def score(finding: dict[str, Any], goal: dict[str, Any]) -> tuple[float, list[str]]:
    """Score one finding against one goal; return (confidence, reasons)."""
    text = finding_text(finding).lower()
    points, matched, reasons = class_points(str(finding.get("vulnclass") or ""), goal)

    endpoints = finding_endpoints(finding)
    best_ep, endpoint_reasons = best_endpoint(goal, endpoints)
    points += 0.45 * best_ep
    reasons.extend(endpoint_reasons)

    signal_pts, signal_reasons = signal_points(finding, goal, text)
    points += signal_pts
    reasons.extend(signal_reasons)

    cwes = {int(x) for x in CWE_RE.findall(text)}
    if cwes and cwes & set(goal["cwe"]):
        points += 0.05
        reasons.append(f"cwe {sorted(cwes & set(goal['cwe']))}")

    points = min(points, 1.0)
    # Body-only evidence is not a diagnosis: without class agreement, or without
    # any endpoint/signal in the header, keep the score below the threshold.
    head = header_text(finding)
    head_endpoint = any(
        endpoint_score(ep, [item for item in endpoints if item[2] == 1.0]) for ep in goal["surface"]["endpoints"] if ep
    )
    head_signal = any(signal_hit(s, head) for s in goal["signals"] if s)
    if not matched or not (head_endpoint or head_signal):
        points = min(points, 0.45)
    return round(points, 3), reasons


MD_HEADING = re.compile(r"^### (\d+)\. \[([A-Z]+)\] (.+)$", re.MULTILINE)
MD_FIELD = re.compile(r"^- \*\*(.+?)\*\*: ?(.*)$", re.MULTILINE)


def load_findings_md(path: Path) -> list[dict[str, Any]]:
    """Parse the single-file Markdown summary export into finding records.

    Field bullets and the free-form body are kept: the matcher scores on the whole
    text, and the body is where the endpoints and payloads live.
    """
    text = path.read_text(encoding="utf-8")
    heads = list(MD_HEADING.finditer(text))
    findings: list[dict[str, Any]] = []
    for i, head in enumerate(heads):
        block = text[head.end() : heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        block = re.sub(r"\n---\s*$", "", block)
        fields = {name.strip().lower(): value.strip() for name, value in MD_FIELD.findall(block[:2000])}
        stripped = block.lstrip("\n")
        body_start = stripped.find("\n\n")
        body = stripped[body_start:].strip() if body_start >= 0 else stripped.strip()
        summary = body.split("\n\n", 1)[0].strip()
        findings.append(
            {
                "id": fields.get("finding record", "#" + head.group(1)).lstrip("#"),
                "name": head.group(3).strip(),
                "severity": head.group(2).lower(),
                "vulnclass": fields.get("class", ""),
                "status": fields.get("status", ""),
                "summary": re.sub(r"\*\*[^*]+:\*\*", "", summary),
                "evidence": body,
                "report": "",
                "found_at": fields.get("found at", ""),
            }
        )
    return findings


def load_findings(path: Path) -> list[dict[str, Any]]:
    """Accept a list, {'findings': [...]} or {'data': [...]} export shape."""
    if path.suffix.lower() == ".md" or path.read_text(encoding="utf-8")[:80].lstrip().startswith(
        "# Vulnerability Findings"
    ):
        return load_findings_md(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        if "findings" not in data and "data" not in data:
            raise ValueError("object export must carry a 'findings' or 'data' key")
        data = data.get("findings") or data.get("data") or []
    if not isinstance(data, list):
        raise ValueError("findings file must be a list or {findings: [...]}")
    return data


def assign(findings: list[dict[str, Any]], goals: list[dict[str, Any]], threshold: float, tie: float) -> dict[str, Any]:
    """Assign every finding to its best goal, surfacing ties and misses."""
    result: dict[str, Any] = {"assignments": [], "ambiguous": [], "unmatched": []}
    for finding in findings:
        scored = [(score(finding, goal), goal) for goal in goals]
        ranked = sorted(
            ((value, goal, reasons) for (value, reasons), goal in scored),
            key=lambda item: item[0],
            reverse=True,
        )
        best, goal, reasons = ranked[0]
        second_score = ranked[1][0] if len(ranked) > 1 else 0.0
        entry = {
            "finding_id": finding.get("finding_id") or finding.get("id"),
            "finding_name": finding.get("name") or finding.get("vulnclass"),
            "vulnclass": finding.get("vulnclass"),
            "challenge": goal["name"],
            "goal_id": goal["id"],
            "challenge_key": goal["key"],
            "confidence": best,
            "reasons": reasons[:4],
            # Next-best candidates stay visible: a shared endpoint can make the
            # top match right but not unique, and the human must adjudicate.
            "alternatives": [
                {"challenge": other["name"], "goal_id": other["id"], "confidence": value}
                for value, other, _ in ranked[1:4]
                if value >= 0.3
            ],
        }
        if best < threshold:
            entry["best_candidate"] = goal["name"]
            result["unmatched"].append(entry)
        elif second_score >= threshold and best - second_score < tie:
            entry["second_candidate"] = ranked[1][1]["name"]
            entry["second_confidence"] = second_score
            result["ambiguous"].append(entry)
        else:
            result["assignments"].append(entry)
    result["summary"] = {
        "findings": len(findings),
        "assigned": len(result["assignments"]),
        "ambiguous": len(result["ambiguous"]),
        "unmatched": len(result["unmatched"]),
        "threshold": threshold,
    }
    return result


def build_parser() -> argparse.ArgumentParser:
    """CLI."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--findings", type=Path, required=True, help="ARTEX findings export (JSON)")
    bundled = Path(__file__).resolve().parent / "juice-shop-vuln-map.yaml"
    parser.add_argument("--map", type=Path, default=bundled if bundled.exists() else Path("juice-shop-vuln-map.yaml"))
    parser.add_argument("--out", type=Path, help="write YAML (default: stdout)")
    parser.add_argument("--threshold", type=float, default=0.5, help="minimum confidence")
    parser.add_argument("--tie", type=float, default=0.05, help="top-2 gap below which it is a tie")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point; returns a shell exit code."""
    args = build_parser().parse_args(argv)
    try:
        goals = yaml.safe_load(args.map.read_text(encoding="utf-8"))["goals"]
        findings = load_findings(args.findings)
    except (OSError, ValueError, KeyError, yaml.YAMLError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = assign(findings, goals, args.threshold, args.tie)
    text = yaml.safe_dump(result, sort_keys=False, allow_unicode=True, width=100)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(text)
    summary = result["summary"]
    print(
        f"assigned {summary['assigned']}/{summary['findings']}, "
        f"ambiguous {summary['ambiguous']}, unmatched {summary['unmatched']}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
