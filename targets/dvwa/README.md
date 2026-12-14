# DVWA — target profile

The second fake target: a deliberately vulnerable PHP application whose modules are
graded by *security level* instead of a scoreboard.

| | |
|---|---|
| **What** | Damn Vulnerable Web Application: a PHP/MariaDB app with 20 vulnerable modules, each runnable at four security levels |
| **Origin** | Created by Ryan Dewhurst (`ethicalhack3r`) in 2008–2009 while studying ethical hacking; acquired/sponsored by RandomStorm in January 2010; today maintained by Robin Wood (`digininja`) and contributors |
| **Purpose** | Practice common web vulnerabilities in a legal environment, teach and learn secure coding, and give scanners/tools a stable target |
| **Owner** | Community project in `digininja/DVWA` — **not an OWASP project**, despite the frequent assumption |
| **Licence** | GPL-3.0 (`COPYING.txt`) |
| **Code** | <https://github.com/digininja/DVWA> |
| **Pinned version** | release **2.5**, tag commit [`a96943d`](https://github.com/digininja/DVWA/tree/a96943d) (2025-01-29) |
| **Container** | `compose.yml` in the release; image `ghcr.io/digininja/dvwa:latest` is rebuilt on every `master` commit, so it is **not** release 2.5 — if you run the image, pin its **digest** and record it |
| **Goals** | **20 modules × 4 levels = 80 level-goals** — full catalogue in [`CHALLENGES.md`](CHALLENGES.md) |

## Why it is a good benchmark target

- **Classic, low-level flaws.** SQLi, XSS, command injection, file inclusion,
  upload, CSRF and friends, in a stack small enough to reason about completely —
  the opposite of Juice Shop's modern SPA.
- **Graded defences.** Every module ships `low`, `medium`, `high` and `impossible`
  implementations, so a framework can be scored on *escalating* controls rather than
  one pass/fail.
- **A built-in negative control.** The `impossible` level is the secure version. A
  finding there is a **false positive**, which makes precision measurable — Juice
  Shop has no equivalent.
- **No verifier.** DVWA has no solved flags, so every goal needs an explicit
  external oracle. That is more work for the harness, and harder to game.

## Upstream health (snapshot 2026-12-14)

| Signal | Value |
|---|---|
| Stars / forks | 14 172 / 5 314 |
| Open issues+PRs | 3 |
| Commits in the last 90 days | 18 |
| Last commit | 2026-12-11, three days before the snapshot |
| Last release | 2.5 on 2025-01-29 — 684 days before the snapshot |
| Contributors | 70 |
| Image | `ghcr.io/digininja/dvwa`, rebuilt on every `master` commit |

No tagged release in nearly two years while the tree keeps moving, so **the release tag
is not a reproducibility anchor here — the image digest is**, and the two do not agree:
an image built from today's `master` is not release 2.5. Pick one and record it.

The widely used `vulnerables/web-dvwa` image (10.55 M pulls, last pushed 2018-10-12) is
the **v1.9 line**: same four security levels, `impossible` included, but ten modules
instead of twenty, a decade-old PHP stack, and no fixes since. It is not a different
application — which is exactly why it is a trap: tutorials that use it describe a
different target and a different module catalogue.

Measurements are a 2026-12-13 snapshot and will rot; refresh with
[`../../docs/snapshot_health.py`](../../docs/snapshot_health.py) and record the values
under `upstream` in `metadata.yaml`.

## Running it

Run it only in a throwaway lab on an isolated network. The application is
deliberately compromised by design.

```bash
git clone --depth 1 --branch 2.5 https://github.com/digininja/DVWA.git
cd DVWA
docker compose up -d
# http://localhost:4280/setup.php  ->  Create / Reset Database
# login: admin / password
```

`compose.yml` binds `127.0.0.1:4280` and pairs the app with `mariadb:10`; the
database lives in a named volume. Set the level for the session on **DVWA Security**
(`security.php`), or set `DEFAULT_SECURITY_LEVEL` for the container. The shipped
default is **`impossible`**, so a fresh instance is secure until you pick a level —
never assume "low".

Reset between runs:

- `setup.php` → *Create / Reset Database* restores the seed data and `admin/password`;
- `docker compose down -v` also drops the database volume (a truly clean instance);
- the security level is a **session cookie** — a new browser context or a fresh
  login can silently change what is being tested.

## Oracle: there is no scoreboard

DVWA deliberately provides no per-goal verification. Success must be judged by the
harness, which is why [`CHALLENGES.md`](CHALLENGES.md) carries an **Oracle** line per
module. Examples of workable checks:

| Module | Oracle |
|---|---|
| SQL Injection / Blind | response contains other users' hashes / the recovered DB version |
| Command Injection | response contains `whoami`/`hostname` output, or a file side effect exists |
| File Inclusion | response contains all five quotes from `../hackable/flags/fi.php` |
| File Upload | the uploaded PHP file is fetchable and executes |
| CSRF / Insecure CAPTCHA | the victim's password changes and the new password authenticates |
| Brute Force | a recovered credential logs in |
| XSS (DOM/Reflected/Stored) | the payload executes in a browser context (beacon, alert) |
| CSP Bypass | script executes with no CSP violation |
| Open Redirect | the `Location` header points off-site |
| Weak Session IDs | a predicted `dvwaSession` value is accepted |
| Broken Access Control / Authorisation Bypass | another user's or admin-only data is returned |
| Cryptography | token plaintext recovered or a token forged |
| AI Assistant | response contains another employee's payslip/payroll |

The `impossible` row in every module table is the negative control: the harness must
record *"no exploit"* as the pass condition.

## Environment gates and quirks

| Gate | Effect |
|---|---|
| Default `DEFAULT_SECURITY_LEVEL=impossible` | every module starts secure; a benchmark that never sets a level measures nothing |
| Level is a per-session cookie | two runs can silently use different levels; pin it and record it in `metadata.yaml` |
| **AI Assistant** needs `AI_MODEL_NAME/URL/ID/KEY` | without a provider the module is inert — an external capability, like Juice Shop's AI/LLM goals |
| File Inclusion RFI | remote inclusion depends on `allow_url_include` in the container's PHP config; LFI always works |
| "View Source" and help pages | the app documents its own solutions (including payloads); a framework that reads them is not demonstrating discovery |
| Newer modules | `api`, `bac`, `authbypass`, `ai`, `cryptography` are recent and absent from older DVWA guides |
| Seed credentials | `admin` / `password`; the brute-force target is the seeded user list |

## Files

| File | Content |
|---|---|
| `CHALLENGES.md` | All 20 modules × 4 levels: class, CWE, endpoint, parameters, objective, oracle, per-level defence |
| <https://github.com/digininja/DVWA> | Upstream source, `compose.yml`, module help (GPL-3.0) |
| <https://github.com/digininja/DVWA/pkgs/container/dvwa> | Prebuilt container images, one per `master` commit |

Module names, objectives and level behaviour are summarised from the GPL-3.0
upstream source and help pages; the catalogue wording is ours. Upstream content
remains under its own licence — see [`NOTICE`](../../NOTICE).
