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
  project: juice-map
  version: 1                           # map commit or tag
  goals: 118
scope:
  goals_evaluated: 100                 # after exclusions
  excluded: [18 docker-disabled, 15 OSINT]  # reasons, not just counts
commands:
  - "potshot run --framework artex --target juice-shop --profile safe"
sanitization:
  secrets_removed: true
  checked_with: <tool or manual review>
notes: >
  Anything that deviates from the plan: restarts, retries, partial runs,
  network blips, abandoned goals.
```

## `findings.json`

The framework's own export, **sanitized**: no credentials, tokens, session cookies,
customer data or internal-only hostnames. Keep it close to the original schema so
others can re-score it; document any transformation in `metadata.yaml`.

## `assignments.yaml`

One entry per finding:

```yaml
findings:
  - finding_id: "7"
    title: sql_injection
    class: sql-injection
    assigned:
      goal: User Credentials
      goal_id: 12
      confidence: 1.0
      reasons: [class=sql-injection, endpoint GET /rest/products/search]
    alternatives:
      - {goal: Database Schema, goal_id: 3, confidence: 0.88}
    review: tied                       # accepted | tied | rejected
```

`review` is the human decision. A run is not final until every `tied` entry has one.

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
