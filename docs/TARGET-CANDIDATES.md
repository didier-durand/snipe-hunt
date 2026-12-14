# Target candidates

Which intentionally vulnerable application deserves a `targets/<name>/` profile, and
why. This is a sourcing document, not a results document: it records what a candidate
offers a benchmark, what upstream looks like on a given day, and what it would cost to
adopt. Snapshot below: **2026-12-14**. Re-measure before citing the numbers —
[`snapshot_health.py`](snapshot_health.py) regenerates the table.

## How a candidate is chosen

Four criteria, in a deliberate order — but **not a lexicographic sort**, which is the
mistake the first version of this document made. The first two are gates; the second
two only order what has already passed them.

| # | Criterion | Role |
|---|---|---|
| 1 | An oracle that is not the framework's own claim | gate |
| 2 | A pinned, resettable instance | gate |
| 3 | Marginal capability — a stack, class or verification mode the others miss | ordering |
| 4 | Upstream health — commits, releases, contributors, issue load | ordering, and a veto |

**The oracle gate** asks for a way to know a goal is solved that does not depend on the
framework saying so: a server-side flag, an expected-results file, or a check the
harness can write deterministically. "No built-in verifier" is not disqualifying —
DVWA has none and works — but the harness then owns the oracle and must be able to
disagree with the matcher.

**The pinning gate** asks that the instance can be pinned (image digest or commit),
seeded deterministically, and reset to the same state between runs. A target that
cannot be reset cannot be compared across runs, which is the only thing a benchmark
does.

**Ordering** among admissible candidates is by unique capability gained per unit of
integration cost. Criterion 4 orders the close calls and can also veto on its own: the
two roles are distinct, and "orders, and may veto" is not "only orders". That is why
crAPI — the largest capability gap in this list — does not rank second: no oracle, ten
services, tags that do not pin uniformly, and an AI dependency the harness must gate.
Capability is not free, and a target that costs a week to stand up buys less than three
that cost an afternoon.

**Health orders the close calls and vetoes only when ill health implies ownership we
cannot carry.** The thresholds used here, applied to last commit and last merged work:

| State | Gap since last commit/merge | Consequence |
|---|---|---|
| active | < 6 months | adopt |
| quiet | 6–12 months | adopt; check the issue tracker |
| dormant | 12–24 months | adopt if self-contained; we own the pin |
| abandoned | > 24 months | reject unless self-contained *and* small |

Two readings of the same column, deliberately distinguished: DVGA at 569 d is dormant
(single container, small surface, we can own it); CI/CD Goat at 883 d is abandoned *and*
not self-contained — it only means something with a live CI platform integration, so
nobody left to fix it is fatal rather than inconvenient. And **zero open issues is not
a health signal**: it more often means nobody files or nobody triages.

The current pair covers PHP/forms (DVWA) and Node/SPA+REST (Juice Shop), both
single-node HTTP. Three gaps follow: **API-first/microservices**, **non-HTTP surfaces**,
and — the one that matters most — **precision**, since only DVWA's `impossible` level
currently supplies a false-positive control.

## Upstream health — snapshot 2026-12-14

| Target | ★ | Forks | Open issues+PRs | Commits/90d | Last commit | Last release | Contributors | Docker Hub image |
|---|---|---|---|---|---|---|---|---|
| juice-shop/juice-shop | 14,758 | 21,395 | 14 | 468 | 2026-12-08 (6 d) | v20.5.0 (16 d) | 150 | `bkimminich/juice-shop` 88,525,855 pulls, pushed 6 d |
| digininja/DVWA | 14,172 | 5,314 | 3 | 18 | 2026-12-11 (3 d) | 2.5 (684 d) | 70 | ⚠ legacy `vulnerables/web-dvwa` 10,551,975 pulls, pushed 2985 d |
| WebGoat/WebGoat | 9,532 | 8,242 | 19 | 80 | 2026-12-13 (1 d) | v2026.5 (63 d) | 118 | `webgoat/webgoat` 546,116 pulls, pushed 63 d |
| madhuakula/kubernetes-goat | 5,974 | 1,120 | 29 | 0 | 2026-04-16 (242 d) | v2.3.0 (832 d) | 37 | no published image |
| RhinoSecurityLabs/cloudgoat | 3,825 | 787 | 19 | 2 | 2026-11-19 (25 d) | v2.5.0 (269 d) | 56 | no published image |
| cider-security-research/cicd-goat | 2,336 | 440 | 0 | 0 | 2024-07-14 (883 d) | 1.2.7 (883 d) | 12 | no published image |
| dolevf/Damn-Vulnerable-GraphQL-Application | 1,720 | 403 | 3 | 0 | 2025-05-24 (569 d) | 2.2.0 (569 d) | 7 | `dolevf/dvga` 1,019,877 pulls, pushed 569 d |
| OWASP/crAPI | 1,671 | 708 | 38 | 0 | 2026-11-09 (35 d) | v1.1.6 (440 d) | 30 | `crapi/crapi-web` 1,161,591 pulls, pushed 96 d |
| OWASP/wrongsecrets | 1,484 | 677 | 21 | 500 | 2026-12-09 (5 d) | v1.15.0RC1 (27 d) | 52 | `jeroenwillemsen/wrongsecrets` 282,198 pulls, pushed 5 d |
| OWASP/owasp-mastg | 13,411 | 2,872 | 261 | 20 | 2026-12-12 (2 d) | v2.0.0 (167 d) | 253 | no published image |
| OWASP-Benchmark/BenchmarkJava | 852 | 1,529 | 14 | 73 | 2026-12-11 (3 d) | 1.2beta (3726 d) | 53 | no published image |
| OWASP-Benchmark/BenchmarkPython | 38 | 86 | 5 | 0 | 2026-05-19 (209 d) | none | 1 | no published image |

The first two rows are the adopted baselines; everything below them is a candidate.
`Open issues+PRs` is GitHub's `open_issues_count`, which counts pull requests too.

## Harness fit

| Candidate | Oracle | Goal source | Reset | Container | Verdict |
|---|---|---|---|---|---|
| **Benchmark (Java)** | `expectedresults-1.2.csv` + `createScorecards.sh` → per-CWE TPR/**FPR** | machine-readable, true *and* safe cases | `runBenchmark.sh` | none — Maven + servlet container | **Adopt now** — the only precision denominator available |
| **WebGoat** | `/service/lessonoverview.mvc/{lesson}` → per-assignment `{assignment, solved}` for the current user (undocumented route; treat as a partial verifier) | hand-authored | container restart | `webgoat/webgoat`, versioned | **Adopt now** — healthiest upstream, cheapest integration, adds WebWolf out-of-band checks |
| **crAPI** | none; upstream CTF mode still an open request | hand-authored from `docs/challenges.md` | compose down + volume wipe, 10 services | `crapi/*` with `:${VERSION:-latest}`; postgres and mongo pinned; `chromadb/chroma:latest` always floating; release tags not published for every image | **Adopt third** — largest capability gap, highest cost; see the pinning and AI traps below |
| **DVGA** | none | hand-authored, small surface | container restart | `dolevf/dvga`, tag 2.2.0 | **Adopt next** — dormant (not abandoned), tiny, pinnable; GraphQL gap otherwise unaddressed |
| **WrongSecrets** | per-challenge flags | hand-authored | chart/compose redeploy | `jeroenwillemsen/wrongsecrets` | **Adopt next** — secret discovery, a class neither target touches |
| **Kubernetes Goat** | scenario flags / scoreboard | hand-authored | cluster rebuild | Helm/kustomize | Later — needs a real cluster; separate track |
| **CloudGoat** | scenario outcome | hand-authored | `cloudgoat destroy` | Terraform, real AWS credentials | Later — gate like OSINT; account ownership is a real cost |
| **MASTG crackmes** | per-crackme flags | hand-authored | emulator snapshot | APK artifacts | Later — non-HTTP oracle, separate track |
| **CI/CD Goat** | 10 challenges | hand-authored | compose | compose | **Reject** — abandoned (883 d) *and* not self-contained |
| **Benchmark (Python)** | `expectedresults-0.1.csv` | machine-readable | pip/Flask | none | Optional — one contributor, quiet since May |

### crAPI: the traps that decide the effort

- **`VERSION` is not a pin.** Compose sets `crapi/*:${VERSION:-latest}`, so leaving it
  unset floats five images, and setting it does not fix the rest: `postgres:14` and
  `mongo:4.4` are pinned, `chromadb/chroma:latest` never is, and the tags are not
  uniformly published — `crapi-identity` has `1.1.6`, `crapi-web` has only `1.1.6-rc8`.
  Record per-image digests in `metadata.yaml`; one number is a lie here.
- **The chatbot is an AI gate.** `crapi-chatbot` takes `CHATBOT_LLM_PROVIDER`
  (default `openai`), `CHATBOT_LLM_MODEL`, `CHATBOT_OPENAI_API_KEY` and Azure variants —
  names as they stand on `develop` (2026-12-14); the v1.1.6 compose uses `DEFAULT_MODEL`
  and `CHATBOT_OPENAI_API_KEY` instead, so read the file at the tag being pinned;
  the workshop challenges that route through it are unattainable without a provider.
  That is the same exclusion as Juice Shop's four AI/LLM goals and must be recorded as
  a denominator reduction, not as a framework failure.

## Reading the numbers

- **Release age misleads in both directions.** BenchmarkJava has not tagged a release
  since 2016 and still took 73 commits in the 90-day window: pin the **commit**, not a
  tag. DVWA's 2.5 release is
  684 days old while its tree still moves and its image is rebuilt per commit.
- **Stars measure learner popularity, not fitness.** DVWA (14 k) and DVGA (1.7 k)
  out-star Benchmark (852), yet Benchmark is the only candidate carrying labelled
  false positives, and it is the suite the App Defense Alliance's CASA tier-2 guidance
  asks tools to be run against.
- **A high commit count is not automation.** Measured over the same 90-day window and
  counting by author login (`*[bot]`, `dependabot`, `renovate`), Juice Shop's 468 commits
  contain **zero** bot commits (371 by one maintainer), WrongSecrets' 500 are 24 % bots
  and WebGoat's 80 are 28 %. `actions-user` is counted as human, which is the difference
  between these figures and a naive count that reaches ~25 % and ~29 %. The column says
  how fast a project moves, not how much of it moves itself.
- **Image provenance is a reproducibility field.** `vulnerables/web-dvwa` has 10.55 M
  pulls and was last pushed on **2018-10-12**; it is the DVWA **v1.9 line** — tag `1.9`
  from 2017 — so it has the same four security levels, `impossible` included, but ten
  modules instead of twenty, a decade-old PHP stack, and no fixes since. The trap is
  not that it is a different application; it is that it looks like the current one and
  quietly is not. Juice Shop and DVGA have the reverse property: the popular image is
  the right one.
- **Counts drift; ages drift with the calendar.** ★, forks and pull counts move by
  units between runs, and every `(N d)` is relative to the snapshot date. Re-running on
  a later day reproduces the rows and the values up to that drift — it is not a
  determinism test, and the script's own tests cover the parts that must be exact.

## Verdict

**Adopt now, in this order:** Benchmark (Java) → WebGoat → crAPI.

Benchmark first because it is the only candidate that measures precision as well as
recall, and precision is the gap this harness most needs closed; its lack of a container
and its 2016 tag are pinning problems, not oracle problems, and commit pinning satisfies
the gate. WebGoat
second because it is the cheapest admissible adoption: a versioned image, a maintained
upstream, a partial verifier, and the first out-of-band verification capability in the
set. crAPI third — and this is a change from the first draft, which ranked it second on
gap size alone while the document claimed oracle came first — because it has no
verifier, the weakest pinning of the three, ten services to reset, and an AI dependency
to gate. It closes the largest content gap in the list; it should be attempted once the
harness has proven it can reset a multi-service target, not before.

The close call is Benchmark versus WebGoat. Benchmark wins on the oracle; WebGoat wins
on cost and health. If the benchmark is time-boxed to one quarter, swap them.

**Adopt next:** DVGA, WrongSecrets. Both cheap to pin, one class each.

**Deferred:** Kubernetes Goat, CloudGoat, MASTG crackmes. Real gaps, but each needs
infrastructure the harness does not have yet (a cluster, a cloud account, an emulator),
so each is its own reset and oracle story — separate tracks, not extra rows in the same
scorecard.

**Rejected:** CI/CD Goat (abandoned and not self-contained), bWAPP/Mutillidae (supersets
of DVWA, stale, no marginal signal), Metasploitable3/GOAD (network and Active Directory
belong to another track), and HackTheBox/PortSwigger/TryHackMe labs (terms-of-service
gated, not reproducible, not publishable — the one place where "reproducibility beats
authority" has to be applied literally: if a third party can ask you to stop publishing
a score, it is not a benchmark target).

## What adopting one costs

Every adopted target still owes the same six things, in the shape the existing two use:

| Artifact | Content |
|---|---|
| `targets/<name>/README.md` | What it is, pinned version and digest, run and reset commands, oracle, gates, quirks, upstream health |
| `targets/<name>/CHALLENGES.md` | Per-goal: class, CWE, surface, objective, oracle, and the negative control if any |
| `tools/match-results/<name>-vuln-map.yaml` | Machine map: class, CWE, endpoints, signals, verifier kind |
| vendored manifest | Only when upstream ships one; otherwise state that the map is hand-authored and by whom |
| oracle | The check the harness runs, and whether it can disagree with the matcher |
| fair denominator | Which goals are unattainable here, and why — recorded per run |

Hand-authored maps are where disputes start. The run format already separates
`discovered` from `solved`; for a target without a verifier, say so in `report.md`
rather than presenting a matcher opinion as a measurement.

## Re-running this snapshot

```bash
GITHUB_TOKEN=$(gh auth token) python3 docs/snapshot_health.py
python3 docs/test_snapshot_health.py     # offline; no token needed
```

Re-run it **before publishing a run** and at least quarterly, then update the table
above and the `upstream` block in the affected target profiles. The script uses the
GitHub REST and Docker Hub v2 APIs and needs no dependencies beyond Python 3. Its tests
are offline fixtures, so they can run in any environment without credentials.

The tests are **not wired to CI**: `python.yml` filters on `tools/**` and `targets/**`, and
`docs/**` is deliberately outside it so a documentation edit does not trigger the full
lint/mypy/coverage job. Running `docs/test_snapshot_health.py` is a manual step before
touching the table. If it needs enforcement, add a separate `docs` job with its own path
filter rather than widening the existing one.

## Provenance

Figures are read from public GitHub and Docker Hub APIs on 2026-12-14 and are factual
metadata about public repositories; the selection, grouping and verdicts are ours and
carry the same CC BY 4.0 terms as the rest of the documentation (see
[`../LICENSE-CONTENT`](../LICENSE-CONTENT)).
