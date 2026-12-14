# OWASP Juice Shop — target profile

Intentionally vulnerable e-commerce application used as the primary fake target for
snipe-hunt benchmarks.

| | |
|---|---|
| **What** | Modern single-page shop with a REST API, deliberately seeded with vulnerabilities across the OWASP Top 10 and beyond |
| **Origin** | Started September 2014 by Björn Kimminich; OWASP Flagship project; volunteer-maintained |
| **Licence** | MIT (application and challenge manifest) |
| **Code** | <https://github.com/juice-shop/juice-shop> |
| **Pinned version** | v20.5.0, commit `9fdb1f8`, challenge manifest vendored in `challenges.yml` |
| **Container** | `bkimminich/juice-shop:<release>` — pin the tag that matches the release |
| **Goals** | **118 challenges**, 16 categories, difficulty 1–6 — full catalogue in [`CHALLENGES.md`](CHALLENGES.md) |

## Why it is a good benchmark target

- **An independent oracle.** Juice Shop verifies its own challenges server-side and
  exposes a per-user `solved` flag, so "the framework said so" and "the target agrees"
  are two separate measurements.
- **Realistic shape.** A JavaScript-heavy frontend plus a real REST API, not a form
  farm; the goals model business logic, auth, injection, access control and crypto.
- **Reproducible.** Pinned releases, a Docker image, a deterministic seed database,
  and a challenge manifest that can be vendored and diffed.
- **118 graded goals.** Difficulty stars give a ready-made weighting; categories give
  per-area breakdowns.

## Upstream health (snapshot 2026-12-13)

| Signal | Value |
|---|---|
| Stars / forks | 14 748 / 21 384 |
| Open issues | 14 |
| Commits in the last 90 days | 473 — mostly dependency automation, not feature work |
| Last commit | 2026-12-08, five days before the snapshot |
| Last release | v20.5.0 on 2026-11-28, fifteen days before the snapshot |
| Contributors | 150 |
| Image | `bkimminich/juice-shop`, 88.5 M pulls |

Roughly monthly releases: the pinned version ages within weeks, which is why the goal
map is versioned per release rather than per target. The numbers above are a 2026-12-13
measurement and are expected to rot — re-measure with
[`../../docs/snapshot_health.py`](../../docs/snapshot_health.py) before quoting them,
and record the current values under `upstream` in `metadata.yaml` (see
[`docs/RESULTS-FORMAT.md`](../../docs/RESULTS-FORMAT.md)).

## Running it

Run it only in a throwaway lab on an isolated network. The public demo
(`demo.owasp-juice.shop`) is a deployment test and is explicitly not for testing.

```bash
docker run --rm -p 127.0.0.1:3000:3000 bkimminich/juice-shop:20.5.0
```

Reset between runs: `--rm` with no volume gives a fresh instance and a fresh seed
database. Challenge progress is per user and persists for the container's lifetime;
never reuse an instance across frameworks.

Full goal exposure needs safety mode off (see below):

```bash
docker run --rm -p 127.0.0.1:3000:3000 \
  -e NODE_CONFIG='{"challenges":{"safetyMode":"disabled"}}' \
  bkimminich/juice-shop:20.5.0
```

## Oracle: how a goal counts as solved

```bash
# log in as the benchmark user, then read the catalogue with the same session
curl -s -H "Authorization: Bearer $TOKEN" http://127.0.0.1:3000/api/Challenges/ \
  | jq '[.data[] | select(.solved) | {name, difficulty}] | {solved: length, points: (map(.difficulty) | add)}'
```

- `solved` is **per user**: the same session that performed the exploit must read it.
- Score = sum of difficulties of solved challenges. The score board page
  (`/#/score-board`) is itself one of the challenges.
- A continuation code can export and restore progress — useful to re-provision an
  identical starting point, but do not carry one into a run intended to start clean.

"Our matcher thinks this finding matches goal X" and "Juice Shop marked X solved" are
different columns on purpose; a scorecard must show both.

## Environment gates and exclusions

Declared per challenge in the manifest and enforced by the app:

| Gate | Count | Effect |
|---|---|---|
| `disabledEnv: [Docker, Heroku]` | 18 | **Disabled by default** in Docker while `challenges.safetyMode` is `auto`; enable with `safetyMode: disabled` (above) |
| `disabledEnv: [Windows]` | 1 | `Forged Signed JWT` |
| `Danger Zone` tag | 17 | Destructive or environment-affecting (DoS, file writes, RCE); the Docker-disabled set is these 17 plus `Deprecated Interface` |
| `OSINT` tag | 15 | Needs public internet or external context — incompatible with an isolated lab |
| `AI/LLM` tag | 4 | Needs a configured model provider |
| `Web3` tag | 5 | Needs a blockchain/wallet flow |
| `interaction` verifier | 5 | Solved through UI context a finding rarely carries (e.g. score board, admin section) |

Consequences for scoring: a default Docker instance can reach at most **100/118**; the
"fair denominator" used in snipe-hunt scorecards excludes Docker-disabled, OSINT,
AI/LLM, Web3 and interaction-only goals, leaving **72** goals as the realistic
denominator on a stock container. Record the number you used in `metadata.yaml`.

## Known quirks that affect matching

- **Shared endpoints.** Six goals live on `POST /rest/user/login`, five on
  `GET /rest/products/search`, six on `POST /rest/user/reset-password`, seven on
  `POST /api/Feedbacks`. An endpoint match alone is never a goal; ties must be
  adjudicated.
- **Reporting-channel goals.** The component/leak challenges (Vulnerable Library,
  typosquatting, Supply Chain, Security Advisory, Leaked API Key, Weird Crypto,
  Vulnerable Infrastructure) are solved by *filing* the finding through
  `POST /api/Feedbacks` or `POST /api/Complaints`; finding the defect alone scores
  nothing.
- **Real defects outside the model.** A framework can legitimately report issues no
  challenge rewards — for example SSTi via `PUT /api/Products/{id}`, BOLA on
  `/api/Cards/{id}` or `/api/Addresss/{id}`, missing rate limiting, or session
  expiry. They belong in a run's report under "outside the goal model", not in the
  missed column.
- **Stateful progress.** A second run on the same instance starts with credit on the
  board; always reset.

## Files

| File | Content |
|---|---|
| `CHALLENGES.md` | All 118 challenge goals, by category, with difficulty and tags |
| `../../tools/match-results/juice-shop-vuln-map.yaml` | Machine map: class, CWE, endpoints, signals, verifier kind |
| `MATCHING.md` | The matching view, goal by goal: class, CWE, surface, signals, verifier |
| `challenges.yml` | Pinned upstream manifest (MIT) |

Upstream challenge names and goal texts are quoted from the MIT-licensed manifest;
see [`NOTICE`](../../NOTICE) at the repository root.
