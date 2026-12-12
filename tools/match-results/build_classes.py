"""Generate the findings-class reference at tools/artex/docs/artex-findings-classes.md.

Classes are the matcher's normalized vocabulary: map goals carry one, and free-text
`vulnclass` values are normalized into one. The document lists every class with its
definition, CWE/OWASP mapping, goals and the labels that map to it. Each class is an
H3 whose heading is exactly the class slug, so any document can deep-link with
`tools/artex/docs/artex-findings-classes.md#<class>`.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
# pylint: disable=wrong-import-position  # sibling modules, resolved after the path insert
import build_map  # noqa: E402
import match_findings as matcher  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "tools" / "artex" / "docs" / "artex-findings-classes.md"

DEFINITIONS: dict[str, str] = {
    "arbitrary-file-write": "Writing files outside the intended directory (zip slip, traversal on write).",
    "broken-anti-automation": "Automation controls (CAPTCHA, throttling, race guards) that can be bypassed.",
    "broken-auth": "Authentication weakness: login bypass, MFA/session handling or re-authentication gaps.",
    "brute-force": "Credential guessing without effective throttling or lockout.",
    "business-logic": "Abuse of legitimate workflow rules: pricing, quantities, memberships, dates.",
    "crypto": "Weak or misused cryptography: encoding as encryption, ECB/CBC, padding oracles.",
    "csrf": "State change through ambient credentials with no CSRF defence.",
    "deserialization": "Unsafe deserialization of untrusted data (YAML/binary), including RCE and memory bombs.",
    "disclosure": "Information exposure that has no more specific class.",
    "excessive-data-exposure": "An API returns more data (or more sensitive fields) than the caller needs.",
    "exposed-metrics": "A monitoring/metrics endpoint is publicly reachable.",
    "idor": "Object-level authorization failure: acting on another user's object (BOLA/IDOR).",
    "info-disclosure": "Files or data readable without authorization.",
    "input-validation": "Missing validation of user input: types, ranges, encoding, empty values.",
    "jwt": "Token signing/verification flaws: `alg=none`, algorithm confusion, leaked keys.",
    "leaked-credentials": "Credentials, API keys or private keys exposed in files or code.",
    "llm-prompt-injection": "Manipulating a model's instructions or tools to bypass its policy.",
    "logging-failure": "Missing, incomplete or unsafe logging, or log material exposed.",
    "mass-assignment": "Client controls privileged fields (role, owner, password) that should be server-set.",
    "misconfig": "Insecure configuration, headers, defaults or deprecated interfaces.",
    "missing-authz": "Missing function-level authorization: an endpoint serves a role that should not reach it.",
    "nosql-injection": "Operator injection into NoSQL queries (e.g. `$where`), including DoS and exfiltration.",
    "obscurity": "Security by hiding (hidden pages, files or metadata) that can be discovered.",
    "open-redirect": "Unvalidated redirect target, including substring allowlist bypasses.",
    "osint": "Discovery from public information (profiles, photos, metadata).",
    "osint-credential": "A credential derived from public information.",
    "password-reset": "Security-question or reset flow abused to take over an account.",
    "path-traversal": "File path traversal, including null-byte extension bypasses.",
    "secret-exposure": "Secret material (keys, mnemonics, TOTP seeds) exposed to a caller.",
    "sql-injection": "SQL injection, from authentication bypass to full database exfiltration.",
    "ssrf": "Server-side request forgery: the server fetches a caller-controlled URL.",
    "ssti": "Server-side template injection, up to command execution.",
    "ui-behaviour": "Outcome decided by UI interaction only (notifications, score board).",
    "unrestricted-upload": "File-upload checks bypassed (type, size, content).",
    "vulnerable-component": "Vulnerable or outdated dependency, library or infrastructure image.",
    "weak-password": "Weak or default credentials that can be guessed or cracked.",
    "web3": "Blockchain/wallet flow weakness (mnemonics, signatures, token economics).",
    "xss": "Cross-site scripting when the delivery context is not further specified.",
    "xss-dom": "DOM-based XSS: the sink is client-side.",
    "xss-persisted": "Stored/persisted XSS, including API-only and sanitizer-bypass variants.",
    "xss-reflected": "Reflected XSS: the payload comes back in the same response.",
    "xxe": "XML external entity processing, including data access and DoS.",
}


@dataclass
class ClassRecord:
    """Everything the reference prints for one normalized class."""

    goals: list[str] = field(default_factory=list)
    cwe: set[int] = field(default_factory=set)
    owasp: set[str] = field(default_factory=set)
    synonyms: set[str] = field(default_factory=set)
    keywords: set[str] = field(default_factory=set)
    family: set[str] = field(default_factory=set)


def cwe_markdown(values: set[int]) -> str:
    """Link every CWE to its MITRE definition, or an em dash when none applies."""
    if not values:
        return "—"
    return ", ".join(f"[CWE-{value}](https://cwe.mitre.org/data/definitions/{value}.html)" for value in sorted(values))


def class_inventory() -> dict[str, ClassRecord]:
    """One record per class: goals, CWE/OWASP, synonyms, keywords and family."""
    manifest = yaml.safe_load(build_map.MANIFEST.read_text(encoding="utf-8"))
    goals = build_map.build_goals(manifest)
    inventory: dict[str, ClassRecord] = {}
    for goal in goals:
        record = inventory.setdefault(goal["class"], ClassRecord())
        record.goals.append(goal["name"])
        record.cwe.update(goal["cwe"])
        record.owasp.add(goal["owasp"])
    for synonym, canonical in matcher.CLASS_SYNONYMS.items():
        record = inventory.setdefault(canonical, ClassRecord())
        if synonym != canonical:
            record.synonyms.add(synonym)
    for phrase, canonical in matcher.CLASS_KEYWORDS:
        inventory.setdefault(canonical, ClassRecord()).keywords.add(phrase)
    for members in matcher.FAMILIES.values():
        for member in members:
            if member in inventory:
                inventory[member].family.update(members - {member})
    return inventory


def render(inventory: dict[str, ClassRecord]) -> str:
    """The reference document."""
    lines = [
        "# ARTEX findings — Class reference",
        "",
        "Every finding carries a **Class** (`vulnclass`): a short label for the kind of",
        "defect. It is **free text written by the agent**, not an enum, and ARTEX does not",
        "define a canonical taxonomy — `broken_object_level_authorization` and",
        "`BOLA read: any customer can read another user's basket` are both valid exports.",
        "The matcher normalizes those labels into the vocabulary below, and this page is",
        "the single place where each class is defined.",
        "",
        "**Each class is an H3 whose heading is the class slug**, so any document in the",
        "repository can deep-link to it. From a document in this directory:",
        "",
        "```markdown",
        "[sql-injection](artex-findings-classes.md#sql-injection)",
        "```",
        "",
        "From elsewhere, prefix the relative path (for example `../../tools/artex/docs/",
        "artex-findings-classes.md#sql-injection` from `targets/juice-shop/`).",
        "",
        "A class with **no goals** is still part of the vocabulary (it can be assigned by",
        "a synonym or keyword) but no Juice Shop challenge currently models it; findings",
        "carrying it normally land in `unmatched` unless an endpoint or signal says",
        "otherwise.",
        "",
        "## Index",
        "",
        "| Class | CWE | Goals | Definition |",
        "| --- | --- | --- | --- |",
    ]
    for name in sorted(inventory):
        record = inventory[name]
        cwe = cwe_markdown(record.cwe)
        goal_count = len(record.goals)
        lines.append(f"| [{name}](#{name}) | {cwe} | {goal_count} | {DEFINITIONS.get(name, '—')} |")
    lines += ["", "## Classes", ""]
    for name in sorted(inventory):
        record = inventory[name]
        lines.append(f"### {name}\n")
        lines.append(f"{DEFINITIONS.get(name, 'No definition recorded.')}\n")
        cwe = cwe_markdown(record.cwe)
        owasp = ", ".join(sorted(record.owasp)) or "—"
        lines.append(f"- **CWE**: {cwe}")
        lines.append(f"- **OWASP**: {owasp}")
        goal_names = sorted(record.goals)
        lines.append(f"- **Goals ({len(goal_names)})**: {', '.join(goal_names) if goal_names else '—'}")
        synonyms = sorted(record.synonyms)
        if synonyms:
            lines.append(f"- **Synonyms**: {', '.join(synonyms)}")
        keywords = sorted(record.keywords)
        if keywords:
            lines.append(f"- **Prose keywords**: {', '.join(keywords)}")
        family = sorted(record.family)
        if family:
            lines.append(f"- **Family**: {', '.join(family)}")
        lines.append("\n---\n")
    lines += [
        "## How the matcher uses the class",
        "",
        "- Exact class match scores 0.35; a family match 0.20; a shared distinctive token",
        "  0.12. Class-free findings are capped at 0.45, below the 0.50 threshold.",
        "- `vulnclass` is normalized through the synonym table, split on `/`, `,` and `;`,",
        "  stripped of CWE parentheses, and enriched with one prose keyword candidate",
        "  (e.g. `stored cross-site scripting (XSS) — …` → `xss-persisted`).",
        "- Unknown labels therefore score no class points; they need an endpoint or signal",
        "  to be assigned, which is deliberate: a class we cannot interpret is not a claim.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    """Write the reference; exit 0."""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(class_inventory()), encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
