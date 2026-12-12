"""Report which Juice Shop goals an ARTEX findings export discovered.

Takes an ARTEX export (JSON or the single-file Markdown summary) and the curated
map, scores every finding, and writes a coverage report: goals with at least one
matching finding, goals with none, tied ("ambiguous") discoveries, and findings
that fall outside the Juice Shop challenge model entirely.
"""

# pylint: disable=duplicate-code  # the CLI wrapper mirrors match_findings.py on purpose
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

from match_findings import load_findings, score

from build_map import CATEGORY_ORDER


def short(text: str, limit: int = 90) -> str:
    """Trim a finding name for a table cell."""
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def candidates(finding: dict[str, Any], goals: list[dict[str, Any]],
               threshold: float, band: float) -> tuple[float, list[dict[str, Any]]]:
    """Best score and every goal tied with it inside `band` and above `threshold`."""
    scored = sorted(((score(finding, goal)[0], goal) for goal in goals),
                    key=lambda item: item[0], reverse=True)
    best = scored[0][0]
    if best < threshold:
        return best, []
    tied = [goal for value, goal in scored if value >= threshold and best - value <= band]
    return best, tied


def collect(findings: list[dict[str, Any]], goals: list[dict[str, Any]],
            threshold: float, band: float) -> dict[str, Any]:
    """Bucket findings per goal and classify every finding."""
    per_goal: dict[int, list[dict[str, Any]]] = defaultdict(list)
    unmatched: list[dict[str, Any]] = []
    matched = 0
    for finding in findings:
        best, tied = candidates(finding, goals, threshold, band)
        if not tied:
            unmatched.append({
                "finding": finding,
                "best": best,
                "best_goal": max(((score(finding, g)[0], g) for g in goals),
                                 key=lambda item: item[0])[1],
            })
            continue
        matched += 1
        names = [goal["name"] for goal in tied]
        for goal in tied:
            per_goal[goal["id"]].append({
                "id": str(finding.get("id") or "?"),
                "name": finding.get("name") or finding.get("vulnclass") or "(unnamed)",
                "confidence": best,
                "tied": len(tied) > 1,
                "tied_with": [name for name in names if name != goal["name"]],
            })
    return {"per_goal": per_goal, "unmatched": unmatched,
            "matched": matched, "findings": len(findings)}


def coverage_table(goals: list[dict[str, Any]], per_goal: dict[int, list[dict[str, Any]]]) -> str:
    """Per-category discovered/total counts."""
    rows = ["| Category | Confirmed | Tied | Total | Goals |", "| --- | --- | --- | --- | --- |"]
    for category in CATEGORY_ORDER:
        items = [g for g in goals if g["category"] == category]
        found = [g for g in items if per_goal.get(g["id"])]
        sure = [g for g in found if not any(f["tied"] for f in per_goal[g["id"]])]
        tied = len(found) - len(sure)
        names = ", ".join(g["name"] for g in found) or "—"
        rows.append(f"| **{category}** | {len(sure)} | {tied} | {len(items)} | {names} |")
    return "\n".join(rows) + "\n"


def discovered_section(goals: list[dict[str, Any]], per_goal: dict[int, list[dict[str, Any]]],
                       confidence: str = "sure") -> str:
    """Per-category goal list, filtered to unambiguous or tied discoveries."""
    out: list[str] = []
    for category in CATEGORY_ORDER:
        items = []
        for goal in goals:
            hits = per_goal.get(goal["id"]) or []
            tied = any(hit["tied"] for hit in hits)
            if goal["category"] != category or not hits:
                continue
            if (confidence == "tied") == tied:
                items.append(goal)
        if not items:
            continue
        out.append(f"### {category}\n\n")
        for goal in sorted(items, key=lambda g: -max(f['confidence'] for f in per_goal[g['id']])):
            hits = sorted(per_goal[goal["id"]], key=lambda f: -f["confidence"])
            out.append(f"- **{goal['name']}** · {'★' * goal['difficulty']} · `{goal['class']}`\n")
            for hit in hits[:4]:
                tie = ""
                if hit["tied"] and hit.get("tied_with"):
                    tie = " _(also matches " + ", ".join(hit["tied_with"][:3]) + ")_"
                out.append(f"  - finding #{hit['id']} — {short(hit['name'])} "
                           f"({hit['confidence']:.2f}){tie}\n")
        out.append("\n")
    return "".join(out)


def missing_section(goals: list[dict[str, Any]], per_goal: dict[int, list[dict[str, Any]]]) -> str:
    """Goals with no matching finding, grouped by category, with runtime gates."""
    out: list[str] = []
    for category in CATEGORY_ORDER:
        items = [g for g in goals if g["category"] == category and not per_goal.get(g["id"])]
        if not items:
            continue
        out.append(f"### {category} ({len(items)})\n\n")
        for goal in sorted(items, key=lambda g: (g["difficulty"], g["name"])):
            flags = []
            if goal["constraints"]["disabled_env"]:
                flags.append("off in " + "/".join(goal["constraints"]["disabled_env"]))
            flags.extend(t for t in goal["tags"] if t in ("OSINT", "AI/LLM", "Web3", "Danger Zone"))
            note = f" — _{', '.join(flags)}_" if flags else ""
            out.append(f"- **{goal['name']}** · {'★' * goal['difficulty']} · `{goal['class']}`{note}\n")
        out.append("\n")
    return "".join(out)


def unmatched_section(unmatched: list[dict[str, Any]]) -> str:
    """Findings that map to no goal above threshold."""
    rows = ["| # | Finding | Class | Best candidate | Score |", "| --- | --- | --- | --- | --- |"]
    for item in sorted(unmatched, key=lambda u: -u["best"]):
        finding = item["finding"]
        rows.append(
            f"| {finding.get('id', '?')} | {short(str(finding.get('name') or ''), 70)} "
            f"| {short(str(finding.get('vulnclass') or ''), 38)} "
            f"| {item['best_goal']['name']} | {item['best']:.2f} |"
        )
    return "\n".join(rows) + "\n"


def build_report(path: Path, goals: list[dict[str, Any]], data: dict[str, Any]) -> str:
    """Assemble the Markdown coverage report."""
    per_goal = data["per_goal"]
    discovered = [g for g in goals if per_goal.get(g["id"])]
    sure = [g for g in discovered
            if not any(f["tied"] for f in per_goal[g["id"]])]
    tied_goals = [g for g in discovered if g not in sure]
    return f"""# ARTEX run vs Juice Shop goal map

Coverage report for `{path.name}`, scored against `juice-shop-vuln-map.yaml`
({len(goals)} goals, upstream v20.5.0).

- **Findings exported:** {data['findings']}
- **Findings that matched a goal:** {data['matched']} ({data['findings'] - data['matched']} outside the challenge model)
- **Goals discovered:** **{len(discovered)} / {len(goals)}** — {len(sure)} unambiguous,
  {len(tied_goals)} tied with a second goal (review those)
- **Threshold:** {data['threshold']} · tie band: {data['band']}

**This is discovery, not solving.** An assignment says a finding describes the same
defect; the challenge verifier demands its exact artefact (a payload that fires
`alert('xss')`, a forged coupon ≥ 80 %, a component name filed through feedback).
The export records every finding as `Unverified` with no bound traffic evidence, so
nothing here should be read as "solved".

## Coverage by category

{coverage_table(goals, per_goal)}
## Discovered goals — unambiguous ({len(sure)})

{discovered_section(goals, per_goal, confidence="sure")}
## Tied discoveries — review ({len(tied_goals)})

{discovered_section(goals, per_goal, confidence="tied")}
## Goals not discovered ({len(goals) - len(discovered)})

{missing_section(goals, per_goal)}
## Findings outside the challenge model ({len(data['unmatched'])})

{unmatched_section(data['unmatched'])}
## Method and limits

- Class agreement is required for an assignment; without it a finding is capped
  below threshold even when an endpoint matches, because reports cite neighbouring
  endpoints (affected scope, dedup notes) all the time.
- Ties are goals within `--band` of the best score: a UNION dump legitimately
  discovers both **Database Schema** and **User Credentials**, so both are credited
  and marked `tied`.
- Goals tagged `off in Docker` are unattainable in the default container: 18 goals
  carry `disabledEnv: [Docker, Heroku]` (safety mode), so the ceiling for this run
  is 100/118 regardless of the framework.
- OSINT, AI/LLM and Web3 goals need context a finding rarely carries; absence is
  not evidence of failure.
- Endpoints come from the verifiers and route table of Juice Shop v20.5.0; a
  finding on an endpoint no goal observes is legitimately unmatched.
"""


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--findings", type=Path, required=True)
    bundled = Path(__file__).resolve().parent / "juice-shop-vuln-map.yaml"
    parser.add_argument("--map", type=Path,
                        default=bundled if bundled.exists() else Path("juice-shop-vuln-map.yaml"))
    parser.add_argument("--out", type=Path, default=Path("coverage-report.md"))
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--band", type=float, default=0.05)
    args = parser.parse_args(argv)
    try:
        goals = yaml.safe_load(args.map.read_text(encoding="utf-8"))["goals"]
        findings = load_findings(args.findings)
    except (OSError, ValueError, KeyError, yaml.YAMLError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    data = collect(findings, goals, args.threshold, args.band)
    data.update(threshold=args.threshold, band=args.band)
    args.out.write_text(build_report(args.findings, goals, data), encoding="utf-8")
    discovered = sum(1 for g in goals if data["per_goal"].get(g["id"]))
    print(f"wrote {args.out}: {discovered}/{len(goals)} goals discovered, "
          f"{data['matched']}/{data['findings']} findings matched", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
