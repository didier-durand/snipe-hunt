# Result format

One directory per run under `runs/`, named:

```
<YYYY-MM-DD>_<target>-<target-version>_<framework>-<framework-version>
e.g. 2026-12-11_juice-shop-20.5.0_artex-abc1234
```

Use the release tag when the project has one, otherwise the commit short SHA.
Two runs of the same pair must differ by date or by an explicit suffix
(`-rerun`, `-safety-mode-off`), and `metadata.yaml` must say why.

## `metadata.yaml`

```yaml
run_id: 2026-12-11_juice-shop-20.5.0_artex-abc1234
date: 2026-12-11
operator: Didier Durand              # who ran it, for questions
target:
  name: OWASP Juice Shop
  version: 20.5.0
  commit: 9fdb1f8
  image: bkimminich/juice-shop:20.5.0
  safety_mode: auto                   # auto | enabled | disabled
  state: fresh                         # fresh | restored-from-snapshot
framework:
  name: ARTEX
  version: abc1234                     # release or commit
  llm_profile: <profile name>          # model/provider actually used
  budget: {tokens: 2000000, timeout_seconds: 3600}
goal_map:
  project: match-results
  version: 1                           # map commit or tag
  goals: 118
scope:
  goals_evaluated: 72                  # after exclusions (118 - 46 gated goals)
  excluded:                          # reasons, not just counts; a goal can hit several
    - 18 docker-disabled
    - 15 OSINT
    - 4 AI/LLM
    - 5 Web3
    - 5 interaction-only
commands: []                          # exact command(s) used; no harness ships yet
upstream:                             # optional; only when the run cites upstream health
  health_snapshot: "2026-12-13"       # date measured, not the run date (quoted: YAML would parse it as a date)
  commits_90d: 468
  last_release: v20.5.0 (2026-11-28)
  open_issues: 14
sanitization:
  secrets_removed: true
  checked_with: <tool or manual review>
notes: >
  Anything that deviates from the plan: restarts, retries, partial runs,
  network blips, abandoned goals.
```

The `upstream` block is optional and records the target's upstream state as measured
*at the snapshot date*, not at run time. It exists so a later reader can tell a stale
target from a dead one when a report comments on the project's liveliness. Measure it
with [`snapshot_health.py`](snapshot_health.py) rather than by hand; the selection
reasoning behind each target lives in [`TARGET-CANDIDATES.md`](TARGET-CANDIDATES.md).

## `findings.json`

The framework's own export, **sanitized**: no credentials, tokens, session cookies,
customer data or internal-only hostnames. Keep it close to the original schema so
others can re-score it; document any transformation in `metadata.yaml`.

## `assignments.yaml`

The matcher's own output, in full (`match_findings.py --out assignments.yaml`):

```yaml
assignments:
  - finding_id: "7"
    finding_name: sql_injection
    vulnclass: sql-injection
    challenge: User Credentials
    goal_id: 12
    challenge_key: unionSqlInjectionChallenge
    confidence: 1.0
    reasons: [class=sql-injection, "endpoint GET /rest/products/search"]
    alternatives:
      - {challenge: Database Schema, goal_id: 3, confidence: 0.88}
    review: accepted                   # added by the human: accepted | tied | rejected
ambiguous: []
unmatched: []
summary: {findings: 61, assigned: 26, ambiguous: 10, unmatched: 25, threshold: 0.5}
```

`review` is not emitted by the matcher: the human adds it before the run is final,
one decision per `ambiguous`/`unmatched` entry. Do not rewrite the generated fields —
re-run the matcher instead.

## `scorecard.yaml`

```yaml
goals:
  discovered: 32        # at least one accepted assignment
  solved: 0             # target verifier says solved
  assigned_but_not_solved: 32
  not_discovered: 68
  skipped: 18           # unattainable in this environment
by_category:
  Injection: {discovered: 4, total: 14, solved: 0}
findings:
  total: 61
  mapped: 36
  outside_goal_model: 25
notes:
  - "No verifier was satisfied; every finding is unverified and unbound to traffic."
```

The two numbers that matter are `discovered` (the matcher's opinion) and `solved`
(the target's own verifier). Reporting only one of them misleads.

## `report.md`

Short and factual: what was run, what was excluded, the scorecard table, the
highlights with confidence, and the caveats. Generated reports are welcome, but a
human must confirm the exclusions and the `tied`/`rejected` decisions before merge.
