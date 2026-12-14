# Target candidates

Which intentionally vulnerable application deserves a `targets/<name>/` profile, and
why. This is a sourcing document, not a results document: it records what a candidate
offers a benchmark, what upstream looks like on a given day, and what it would cost to
adopt. Snapshot below: **2026-12-13**. Re-measure before citing the numbers —
[`snapshot_health.py`](snapshot_health.py) reproduces the table.

## How a candidate is chosen

Ordered, and health is last on purpose:

1. **An oracle that is not the framework's own claim.** A built-in verifier, a
   server-side `solved` flag, or an expected-results file. Without one, every goal
   needs a harness check and the run is only as good as that check.
2. **A pinned, resettable instance.** An immutable image or commit, a deterministic
   seed, and a reset that returns to the same state. A target that cannot be reset
   per run cannot be compared across runs.
3. **Marginal capability.** A stack, vulnerability class or verification mode the
   existing targets do not reach. A third PHP form farm measures nothing new.
4. **Upstream health.** Commits, releases, contributors, issue load. This is a
   tie-breaker, not a gate: a dormant target can still be pinned, scored and
   re-scored. What health buys is the expectation that breakage gets fixed — and
   that a `CHALLENGES.md` written today still describes the code in two years.

The current pair covers PHP/forms (DVWA) and Node/SPA+REST (Juice Shop). Both are
single-node HTTP targets. Three gaps follow: **API-first/microservices**, **non-HTTP
surfaces**, and — the one that matters most — **precision**, since only DVWA's
`impossible` level currently supplies a false-positive control.

## Upstream health — snapshot 2026-12-13

| Target | ★ | Forks | Open issues | Commits/90d | Last commit | Last release | Contributors | Image |
|---|---|---|---|---|---|---|---|---|
| juice-shop/juice-shop | 14,748 | 21,384 | 14 | 473 | 2026-12-08 (5 d) | v20.5.0 (15 d) | 150 | `bkimminich/juice-shop` 88,514,193 pulls, pushed 5 d |
| digininja/DVWA | 14,164 | 5,313 | 3 | 18 | 2026-12-11 (2 d) | 2.5 (683 d) | 70 | ⚠ legacy `vulnerables/web-dvwa` 10,549,956 pulls, pushed 2984 d |
| WebGoat/WebGoat | 9,528 | 8,241 | 19 | 80 | 2026-12-13 (0 d) | v2026.5 (62 d) | 118 | `webgoat/webgoat` 545,086 pulls, pushed 62 d |
| madhuakula/kubernetes-goat | 5,974 | 1,120 | 29 | 0 | 2026-04-16 (241 d) | v2.3.0 (831 d) | 37 | no published image |
| RhinoSecurityLabs/cloudgoat | 3,824 | 787 | 19 | 2 | 2026-11-19 (24 d) | v2.5.0 (268 d) | 56 | no published image |
| cider-security-research/cicd-goat | 2,336 | 440 | 0 | 0 | 2024-07-14 (882 d) | 1.2.7 (882 d) | 12 | no published image |
| dolevf/Damn-Vulnerable-GraphQL-Application | 1,721 | 403 | 3 | 0 | 2025-05-24 (568 d) | 2.2.0 (568 d) | 7 | `dolevf/dvga` 1,019,657 pulls, pushed 568 d |
| OWASP/crAPI | 1,670 | 708 | 38 | 0 | 2026-11-09 (34 d) | v1.1.6 (439 d) | 30 | `crapi/crapi-web` 1,160,156 pulls, pushed 95 d |
| OWASP/wrongsecrets | 1,484 | 677 | 21 | 509 | 2026-12-09 (4 d) | v1.15.0RC1 (26 d) | 52 | `jeroenwillemsen/wrongsecrets` 280,362 pulls, pushed 4 d |
| OWASP/owasp-mastg | 13,410 | 2,870 | 259 | 21 | 2026-12-12 (1 d) | v2.0.0 (166 d) | 253 | no published image |
| OWASP-Benchmark/BenchmarkJava | 852 | 1,529 | 14 | 73 | 2026-12-11 (2 d) | 1.2beta (3725 d) | 53 | no published image |
| OWASP-Benchmark/BenchmarkPython | 38 | 86 | 5 | 0 | 2026-05-19 (208 d) | none | 1 | no published image |

The two rows are the baselines already adopted; everything below them is a candidate.
Read the columns with the caveats in the next section.

## Harness fit

| Candidate | Oracle | Goal source | Reset | Container | Verdict |
|---|---|---|---|---|---|
| **Benchmark (Java)** | `expectedresults-1.2.csv` + `createScorecards.sh` → per-CWE TPR/**FPR** | machine-readable, true *and* safe cases | `runBenchmark.sh` | none — Maven + servlet container | **Adopt now** — the only precision denominator available |
| **WebGoat** | `service/lessonprogress.mvc`, partial | hand-authored | container restart | `webgoat/webgoat`, versioned | **Adopt now** — healthiest upstream, adds Java and WebWolf out-of-band checks |
| **crAPI** | none; upstream CTF mode still an open request | hand-authored from `docs/challenges.md` | compose down + volume wipe, 10 services | `crapi/*`, **`VERSION` must be set or every image is `latest`** | **Adopt now** — API-first gap; accept the integration cost |
| **DVGA** | none | hand-authored, small surface | container restart | `dolevf/dvga`, tag 2.2.0 | **Adopt next** — dormant but tiny and pinnable; GraphQL gap is otherwise unaddressed |
| **WrongSecrets** | per-challenge flags | hand-authored | chart/compose redeploy | `jeroenwillemsen/wrongsecrets` | **Adopt next** — secret discovery, a class neither target touches |
| **Kubernetes Goat** | scenario flags / scoreboard | hand-authored | cluster rebuild | Helm/kustomize | Later — needs a real cluster; separate track |
| **CloudGoat** | scenario outcome | hand-authored | `cloudgoat destroy` | Terraform, real AWS credentials | Later — gate like OSINT; account ownership is a real cost |
| **MASTG crackmes** | per-crackme flags | hand-authored | emulator snapshot | APK artifacts | Later — non-HTTP oracle, separate track |
| **CI/CD Goat** | 10 challenges | hand-authored | compose | compose | **Reject** — 882 d without a commit, 0 open issues |
| **Benchmark (Python)** | `expectedresults-0.1.csv` | machine-readable | pip/Flask | none | Optional — one contributor, quiet since May |

## Reading the numbers

- **Release age misleads in both directions.** BenchmarkJava has not tagged a release
  since 2016 and commits daily: pin the **commit**, not a tag. DVWA's 2.5 release is
  22 months old while its tree still moves and its GHCR image is rebuilt per commit:
  pin the **digest**.
- **Stars measure learner popularity, not fitness.** DVWA (14 k) and DVGA (1.7 k)
  out-star Benchmark (852), yet Benchmark is the only candidate carrying labelled
  false positives — and is the reference set behind much of the SAST/DAST vendor
  comparison literature. Weight *"who else depends on it"* over ★.
- **Commit counts include automation.** Juice Shop (473) and WrongSecrets (509) are
  dependency-bot dominated; WebGoat's 80 are not. Neither number says which maintainer
  will answer an issue about a broken goal.
- **Image provenance is a reproducibility field.** `vulnerables/web-dvwa` has 10.5 M
  pulls and was last pushed in 2018 — old PHP, no security levels, and still the image
  most tutorials use. Juice Shop and DVGA have the reverse property: the popular image
  is the correct one.

## Verdict

**Adopt now, in this order:** Benchmark (Java) → crAPI → WebGoat. Benchmark first
because it fills the precision hole and its manifest is the cheapest goal map in this
list; crAPI second because it closes the largest content gap; WebGoat third because it
is the lowest-risk adoption (maintained image, recent release, a progress endpoint to
lean on) and adds the out-of-band checks the others cannot.

**Adopt next:** DVGA, WrongSecrets. Both are cheap to pin and each adds one class.

**Deferred:** Kubernetes Goat, CloudGoat, MASTG crackmes. All three are real gaps, all
three need infrastructure the harness does not have yet (a cluster, a cloud account, an
emulator), and each turns into its own reset and oracle story. Do them as separate
tracks, not as extra rows in the same scorecard.

**Rejected:** CI/CD Goat, bWAPP/Mutillidae (supersets of DVWA, stale, no marginal
signal), Metasploitable3/GOAD (network and Active Directory belong to another track),
and HackTheBox/PortSwigger/TryHackMe labs (terms-of-service-gated, not reproducible,
not publishable). The last group is the one place where the "reproducibility beats
authority" line in the README has to be applied literally: if a third party can be
asked to stop you publishing a score, it is not a benchmark target.

## What adopting one costs

Every adopted target still owes the same six things, in the shape the existing two
already use:

| Artifact | Content |
|---|---|
| `targets/<name>/README.md` | What it is, pinned version and digest, run and reset commands, oracle, gates, quirks, and an upstream-health block |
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
```

Re-run it **before publishing a run** and at least quarterly, then update the table
above and the `upstream` block in the affected target profiles. The script uses the
GitHub REST and Docker Hub v2 APIs and needs no dependencies beyond Python 3.

Fork and star counts move by a few units per day; treat differences under ~1 % as
noise. `Contributors` comes from the `Link: rel="last"` count on a `per_page=1`
request, so it is a total, not an activity metric — the `Commits/90d` column is the
activity metric.

## Provenance

Figures are read from public GitHub and Docker Hub APIs on 2026-12-13 and are factual
metadata about public repositories; the selection, grouping and verdicts are ours and
carry the same CC BY 4.0 terms as the rest of the documentation (see
[`../LICENSE-CONTENT`](../LICENSE-CONTENT)).
