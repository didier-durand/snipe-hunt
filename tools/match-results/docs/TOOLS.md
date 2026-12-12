# match-results tools reference

Two scripts, one dataset. `build_map.py` turns the upstream challenge manifest plus a
curated defect table into the map; `match_findings.py` applies that map to an ARTEX
findings export.

```
tools/match-results/
├── build_map.py                # generator: manifest + curated table -> map + docs
├── match_findings.py           # assignment: ARTEX findings + map -> assignments
├── docs/TOOLS.md               # this file
├── examples/artex-findings.json# 7 synthetic findings: matches, collision, unmappable
├── juice-shop-vuln-map.yaml    # generated machine map (bundled, matcher input)
├── tests/                      # pytest suite
├── README.md                   # index + quickstart
└── (project files live at tools/: pyproject.toml, uv.lock)
```

Repo-level siblings, not part of this tool: `../ci_summary.py` renders the CI job
summary and `../tests/` holds its tests.

## Environment

One Python project covers every tool under `tools/` (py3.12, pyyaml, pylint at
`max-line-length = 120`), created imperatively, no system Python.

```bash
cd tools
uv venv --python 3.12 .venv
uv sync
uv run pylint match-results/build_map.py match-results/match_findings.py \
  match-results/coverage_report.py match-results/tests/*.py \
  ci_summary.py tests/test_ci_summary.py
uv run mypy match-results ci_summary.py tests
uv run ruff format --check .
uv run pytest -q
```

The test suite lives in `match-results/tests/` (tool behaviour) and in `tests/`
(repo-level CI helper); pytest runs both, and the coverage floor of 95% applies to
the `match-results` source. `build_map.py` is the one file excluded from `ruff format`: its curated
table is hand-laid data that the formatter triples in size; it stays
pylint-checked and behaviourally tested. Everything else, including tests, is
formatted and type-checked.

`build_map.py` writes the YAML next to itself and the goal reference to
`targets/juice-shop/MATCHING.md`; `JUICE_MAP_OUT=<dir>` moves the YAML only. Run it
from anywhere; the manifest path is repo-root-relative.

## `build_map.py`

```bash
python match-results/build_map.py   # no arguments, exit 0 or 2
```

Outputs, both in one run:

| Path | Content |
|---|---|
| `juice-shop-vuln-map.yaml` | machine map: 118 goal records |
| `../../targets/juice-shop/MATCHING.md` | full reference: one documented block per goal |

**Exit codes:** `0` success; `2` curated table out of sync with the manifest (the
error names the missing and stale keys). There is no partial-write mode: the sync
check runs before anything is written.

### The curated table `C`

One line per challenge, keyed by the upstream challenge key:

```python
"unionSqlInjectionChallenge": (
    "sql-injection",            # normalized class used by the matcher
    "89",                       # CWE list, '|'-separated
    "GET /rest/products/search",# endpoints, '|'-separated, ':param' for path params
    "q",                        # parameters, '|'-separated
    "UNION SELECT|Users|email", # signals, '|'-separated (verbatim substrings)
    "request",                  # verifier kind: request | state | interaction
    "high",                     # endpoint confidence: high | medium | low
),
```

Conventions that keep the map honest:

- `class` is a *defect* class, not a challenge name — several challenges share one
  (`sql-injection` covers five goals), which is what makes the matcher's family logic
  work.
- Use `_no single endpoint_` semantics by leaving endpoints empty only for genuinely
  state-scoped goals; the renderer prints `_no single endpoint_` then.
- `confidence` is about the **endpoint**, not the challenge: `high` = read off a route
  or verifier, `medium` = inferred from the handler, `low` = best effort.
- Signals are evidence strings, not regexes — they must appear verbatim in finding
  text or traffic. `alg.*none` style regexes are deliberately avoided so YAML stays
  literal.
- Adding/removing a challenge upstream breaks the build until `C` is updated. That is
  intentional: silent drift would silently mis-assign findings.

## `match_findings.py`

```bash
uv run match-results/match_findings.py --findings FINDINGS.json \
                         [--map MAP.yaml] [--out ASSIGNMENTS.yaml] \
                         [--threshold 0.5] [--tie 0.05]
```

| Flag | Default | Meaning |
|---|---|---|
| `--findings` | required | ARTEX export: a JSON list, `{"findings": [...]}`, `{"data": [...]}`, or the single-file **Markdown summary export** (detected by content) |
| `--map` | `juice-shop-vuln-map.yaml` | goal map |
| `--out` | stdout | YAML output path |
| `--threshold` | `0.5` | minimum confidence to assign rather than list as unmatched |
| `--tie` | `0.05` | top-2 gap below which a finding is reported as ambiguous |

**Exit codes:** `0` ran (including "everything unmatched" — that is a result, not an
error); `2` unreadable input, bad map, or malformed findings.

### What it reads from a finding

- `name`, `vulnclass`, `summary`, `evidence`, `report`, `status` — concatenated and
  lowercased for signal matching; `vulnclass` alone drives class normalization.
- `traffic_bindings[].snapshot.method` and `.url` — the observed requests; parsed to
  `METHOD` + path (query string dropped). If absent, `METHOD /path` pairs are
  extracted from the text fields.
- `CWE-\d+` anywhere in the text, for the CWE bonus.

`vulnclass` goes through `CLASS_SYNONYMS` (e.g. `sqli`→`sql-injection`,
`stored-xss`→`xss-persisted`, `bola`/`broken-access-control`→`idor`). Unknown labels
fall through as-is and simply score no class points — they land in `unmatched` rather
than being force-fitted.

### Scoring

```
score = min(1.0,
            0.35 * class_match
          + 0.45 * endpoint_match      # body-only endpoint counts 0.3
          + 0.10 * signal_hits         # body-only signal counts 0.03
          + 0.05 * cwe_match)
```

- **class_match** — `1.0` exact normalized class; `0.2` same family (e.g. `xss` vs
  `xss-persisted`, `jwt` vs `broken-auth`); `0` otherwise.
- **endpoint_match** — `1.0` when method and path match; `0.5` when only the path
  does (method mismatch); `0` otherwise. Path `:param` segments match one path
  segment.
- **signal_hits** — `0.10` per goal signal found in the title/class/summary,
  `0.03` when only the body carries it. A signal is a literal substring, or a
  regular expression when prefixed with `re:` (e.g. `re:alg[^a-z0-9]{0,6}none`
  covers `alg=none`, `"alg": "none"` and `alg : none`).
- **body-only cap** — without class agreement, or without any endpoint/signal in
  the header, the score is capped at 0.45: a report's affected-scope list is not a
  diagnosis.
- **class extraction** — a prose class ("stored cross-site scripting (XSS) — …")
  yields one keyword-derived canonical candidate (`xss-persisted`) in addition to
  the slash-separated parts, so exact scoring can fire. Every class, its CWE/OWASP
  mapping and the labels that normalize to it are documented in
  [`artex-findings-classes.md`](../../../pen-frameworks/artex/artex-findings-classes.md).
- **cwe_match** — `0.05` when the finding's CWE intersects the goal's.
- Ambiguity and thresholding are applied *after* scoring: `confidence < --threshold`
  → `unmatched`; `second >= threshold` and `best - second < --tie` → `ambiguous`.

`alternatives` is populated independently of the tie rule: every assignment lists up
to three other goals scoring `>= 0.3`. This matters because shared endpoints are the
norm (`/rest/user/login`, `/rest/products/search`, `/rest/user/reset-password`,
`/api/Feedbacks`, `/file-upload`, `/ftp/:file`, `/profile/image/url`).

### Output schema

```yaml
assignments:
  - finding_id: '101'
    finding_name: SQL injection in product search (UNION SELECT)
    vulnclass: sql-injection
    challenge: User Credentials
    goal_id: 12
    challenge_key: unionSqlInjectionChallenge
    confidence: 1.0
    reasons: [class=sql-injection, 'endpoint GET /rest/products/search',
              "signal 'UNION SELECT'", "signal 'Users'"]
    alternatives:
      - {challenge: Database Schema, goal_id: 3, confidence: 0.88}
      - {challenge: Christmas Special, goal_id: 8, confidence: 0.8}
ambiguous:
  - {…, second_candidate: <name>, second_confidence: <score>}
unmatched:
  - {…, best_candidate: <name>, confidence: 0.08}
summary: {findings: 7, assigned: 6, ambiguous: 0, unmatched: 1, threshold: 0.5}
```

### Worked examples (from `examples/artex-findings.json`)

| Finding | Result | Why |
|---|---|---|
| SQLi on `/rest/products/search` with `UNION SELECT … Users` | **User Credentials** `1.0` | class + endpoint + 2 signals; Database Schema `0.90` because it shares the endpoint and one signal |
| `alg=none` JWT on `/rest/user/whoami` | **Unsigned JWT** `1.0`, Forged Signed JWT `0.8` | the regex `alg…none` signal separates unsigned from key-based forgery |
| `%00` file read via `/ftp/…` | **Poison Null Byte** `0.93` | class + endpoint + `%00` signal; shared endpoint with 4 other `/ftp` goals |
| `/metrics` reachable unauthenticated | **Exposed Metrics** `1.0` | class + unique endpoint |
| Stored XSS via `PUT /rest/products/:id/reviews` | **API-only XSS** `0.80`, CSP Bypass `0.45` | 4 XSS goals share that surface; the runner-up is kept for review |
| `sanitize-html 1.4.2` in use | **Vulnerable Library** `0.55` | state-verified, content-only match |
| Missing TLS/HSTS | **unmatched** `0.10` | no class, no endpoint, no signal — correctly refused |

## `coverage_report.py`

Answers "which goals did this run find, and which not" over a whole export.

```bash
uv run match-results/coverage_report.py --findings /path/to/findings.json \
    [--map juice-shop-vuln-map.yaml] [--out coverage-report.md] \
    [--threshold 0.5] [--band 0.05]
```

- scores every finding against every goal (same `score()` as the matcher);
- credits a goal with **every** finding whose best candidate set contains it, split
  into **unambiguous** and **tied** (tied = another goal is within `--band`);
- lists goals with no candidate, annotated with their runtime gates (`off in
  Docker/Heroku`, `OSINT`, `AI/LLM`, `Web3`);
- lists findings whose best score is below threshold, with the closest goal and its
  score, i.e. what the run found outside the challenge model.

Exit `0`, or `2` on unreadable input. It never claims a goal is *solved* — the
verifier is the only authority for that.

## Markdown export support

`--findings` accepts the UI's **Markdown summary report** as well as JSON. The parser
takes the `### N. [SEVERITY] Title` headings, reads the `- **Field**: value` bullets
(Class, Status, Report stage, Task, Found at, Finding record, PoE, Verification), and
keeps the free-form body as evidence text. Two consequences:

- endpoints in the title/class/summary count at full weight, endpoints mentioned only
  in the long body count at half (reports cite neighbouring endpoints in scope and
  dedup sections);
- class agreement is mandatory for assignment; without it the score is capped at
  0.45, below the default threshold.

## Data model (YAML)

```yaml
version: 1
generated: '2026-12-11'
source: {project, repo, commit, release, manifest}
matching: {order: [...], note: ...}
goals:
  - id: 12                     # stable index within this map, not upstream
    key: unionSqlInjectionChallenge
    name: User Credentials
    category: Injection
    difficulty: 4
    tags: [SQL]
    owasp: A03 Injection
    class: sql-injection
    cwe: [89]
    surface: {endpoints: ['GET /rest/products/search'], params: [q], confidence: high}
    signals: [UNION SELECT, Users, email]
    verifier: request
    constraints: {disabled_env: [], danger_zone: false}
    goal: Retrieve a list of all user credentials via SQL Injection.
    oracle: GET /api/Challenges/ (same session) -> solved == true
```

Consumers should key on `key` (upstream-stable) rather than `id` (ordering-dependent).

## Maintenance

1. **New Juice Shop release** — drop the new manifest into `targets/juice-shop/`, run
   `build_map.py`. It fails with the diff of missing/stale keys until the curated
   table is updated; add/remove entries, then rerun.
2. **Re-check an inferred endpoint** — change its confidence in `C`, rebuild, and
   note it in the commit message. The docs render confidence verbatim, so a promotion
   from `medium` to `high` is visible in the diff.
3. **Tune matching** — weights live in `score()`; thresholds are CLI flags, not
   constants, so per-engagement tuning needs no code change.
4. **Regression test** — `match_findings.py` against `examples/artex-findings.json`
   must keep producing 6 assigned / 1 unmatched and the same top candidate per
   finding. Update the example file, not the expectations, when behaviour is
   intentionally changed.

## Known limits

- Endpoints are derived by reading `server.ts`, `routes/*.ts` and
  `routes/verify.ts` — not by executing exploits. 20 goals are `medium` and 4 are
  `low` confidence; 5 are `interaction`-verified and 10 `state`-verified (no single
  endpoint).
- The matcher cannot tell *how* a request was made (`xss-persisted` vs
  `xss-persisted` without the frontend), which is precisely what separates several
  adjacent XSS goals. Those cases surface as `alternatives`, by design.
- Assignment is not solving: the challenge verifier demands exact artefacts (payload
  that fires `alert('xss')`, discount `>= 80`, reported component name). Keep the two
  columns separate in any benchmark.
- OSINT goals (15) assume information a finding rarely carries; they should be routed
  to human review, not force-matched.
