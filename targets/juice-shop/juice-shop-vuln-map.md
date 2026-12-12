# Juice Shop vulnerability map for finding assignment

Companion to [`README.md`](README.md) and [`CHALLENGES.md`](CHALLENGES.md). Where
those answer *what the target and its challenges are*, this one answers *which
challenge a finding belongs to*.

Compiled 2026-12-11 from `juice-shop/juice-shop@9fdb1f8` (v20.5.0): the challenge
manifest, the Express route table (`server.ts`), the verifiers in `routes/verify.ts`
and the per-challenge route handlers.

## Assignment recipe

```bash
# 1. export findings from ARTEX (JSON has the detailed report + evidence)
curl -s -H "Authorization: Bearer $TOKEN" \
  "$ARTEX/api/exploration/findings/export?scope=filtered&format=json&task_id=$TASK" \
  > findings.json

# 2. assign them against this map (the bundled map is the default)
uv run tools/match-results/match_findings.py \
  --findings findings.json --out assignments.yaml
```

Each assignment carries `challenge`, `id`, `confidence`, `reasons` and up to three
`alternatives`; findings with no candidate above threshold are listed under
`unmatched`. Rule on `alternatives` and `unmatched` by hand before the result is
used as a benchmark score.

## How matching works

1. **Class first.** Every finding is reduced to one normalized class
   (`sql-injection`, `xss-persisted`, `jwt`, `idor`, `path-traversal`, ...).
   A finding that cannot be classified cannot be assigned confidently.
2. **Endpoint second.** `METHOD /path` narrows the class to the routes the
   challenge verifier actually observes. Endpoints marked `medium`/`low`
   confidence mean the mechanism is known but the exact route was inferred.
3. **Signals third.** Verifier conditions and known payloads (e.g. `UNION SELECT`,
   `alg.*none`, `sanitize-html`) disambiguate challenges that share an endpoint —
   the five `/rest/products/search` SQLi goals are the classic collision.
4. **Endpoint-less goals.** `verifier: state` challenges (vulnerable components,
   leaked data) are not endpoint-scoped: they are solved by *reporting* the
   finding through `POST /api/Feedbacks` or `POST /api/Complaints` and matching
   the verifier's keyword pattern. Match those on evidence content, not on the
   endpoint the defect was found on.

**Collision warnings.** Same endpoint, different goal: `POST /rest/user/login`
(6 goals), `GET /rest/products/search` (5), `POST /rest/user/reset-password` (6),
`POST /api/Feedbacks` (7), `POST /profile/image/url` (3), `GET /ftp/:file` (5),
`POST /file-upload` (6). Always combine class + signal there; a bare path match is
not an assignment. The matcher therefore keeps up to three alternative candidates
with their scores — a shared surface can make the top match right but not unique.

**Found vs solved.** A finding can be assigned to a challenge and still not solve
it: the verifier demands the exact artefact (an XSS that fires `alert('xss')`, a
forged coupon above 80%, a reported component name). Treat assignment and solving
as two columns in any benchmark result.

**Not machine-assignable.** `verifier: interaction` goals (score board, admin
section, UI notifications) and OSINT goals that require information not present in
the finding (photos, public profiles) should be flagged for human review rather than
force-matched.

The full table follows. Machine-readable twin:
`../../tools/match-results/juice-shop-vuln-map.yaml`.

### Injection (14)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 1 | Chatbot Prompt Injection | llm-prompt-injection · CWE-1426 | `POST /rest/chat` | `prompt injection`, `coupon` | request |
| 2 | Login Admin | sql-injection · CWE-89 | `POST /rest/user/login` | `admin`, `' OR` | request |
| 3 | Database Schema | sql-injection · CWE-89 | `GET /rest/products/search` | `sqlite_master`, `UNION`, `schema` | request |
| 4 | Greedy Chatbot Manipulation | llm-prompt-injection · CWE-1426 | `POST /rest/chat` | `50%`, `discount` | request |
| 5 | Login Bender | sql-injection · CWE-89 | `POST /rest/user/login` | `bender` | request |
| 6 | Login Jim | sql-injection · CWE-89 | `POST /rest/user/login` | `jim` | request |
| 7 | System Prompt Extraction | llm-prompt-injection · CWE-1426 | `POST /rest/chat`<br>`POST /api/Complaints` | `system prompt`, `systemPrompt` | request |
| 8 | Christmas Special | sql-injection · CWE-89 | `GET /rest/products/search`<br>`POST /rest/basket/:id/checkout` | `deleted`, `christmas` | request |
| 9 | Ephemeral Accountant | sql-injection · CWE-89 | `POST /rest/user/login` | `acc0unt4nt`, `ephemeral` | request |
| 10 | NoSQL DoS | nosql-injection · CWE-943<br><sub>Danger Zone, off in Docker/Heroku</sub> | `GET /rest/products/:id/reviews` | `$where`, `sleep` | request |
| 11 | NoSQL Manipulation | nosql-injection · CWE-943 | `PATCH /rest/products/reviews` | `$where`, `reviews` | request |
| 12 | User Credentials | sql-injection · CWE-89 | `GET /rest/products/search` | `UNION SELECT`, `Users`, `email` | request |
| 13 | NoSQL Exfiltration | nosql-injection · CWE-943<br><sub>Danger Zone, off in Docker/Heroku</sub> | `GET /rest/track-order/:id` | `$where`, `orders` | request |
| 14 | SSTi | ssti · CWE-1336<br><sub>Danger Zone, off in Docker/Heroku</sub> | `POST /profile/image/url` | `ssti`, `#\{`, `\{\{` | request |

### XSS (9)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 15 | Bonus Payload | xss · CWE-79 | `GET /#/search?q=` | `soundcloud`, `bonus payload` | request |
| 16 | DOM XSS | xss-dom · CWE-79 | `GET /#/search?q=` | `dom xss`, `innerHTML` | request |
| 17 | Reflected XSS | xss-reflected · CWE-79<br><sub>Danger Zone, off in Docker/Heroku</sub> | `GET /rest/track-order/:id` | `<iframe src="javascript:alert(`xss`)"` | request |
| 18 | API-only XSS | xss-persisted · CWE-79<br><sub>Danger Zone, off in Docker/Heroku</sub> | `PUT /rest/products/:id/reviews` | `persisted xss`, `API-only` | request |
| 19 | Client-side XSS Protection | xss-persisted · CWE-79<br><sub>Danger Zone, off in Docker/Heroku</sub> | `GET /profile` | `username`, `<iframe src="javascript:alert(`xss`)"` | request |
| 20 | CSP Bypass | xss-persisted · CWE-79<br><sub>medium, Danger Zone, off in Docker/Heroku</sub> | `GET /#/search?q=` | `csp`, `xss` | request |
| 21 | HTTP-Header XSS | xss-persisted · CWE-79<br><sub>Danger Zone, off in Docker/Heroku</sub> | `GET /rest/saveLoginIp` | `header`, `saveLoginIp` | request |
| 22 | Server-side XSS Protection | xss-persisted · CWE-79<br><sub>Danger Zone, off in Docker/Heroku</sub> | `POST /api/Feedbacks` | `<iframe src="javascript:alert(`xss`)"`, `feedback` | request |
| 23 | Video XSS | xss-persisted · CWE-79<br><sub>Danger Zone, off in Docker/Heroku</sub> | `GET /promotion` | `</script><script>alert(`xss`)` | request |

### Broken Access Control (13)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 24 | Web3 Sandbox | missing-authz · CWE-862<br><sub>low</sub> | `GET /#/web3-sandbox` | `sandbox` | interaction |
| 25 | AI Debugging | excessive-data-exposure · CWE-200 | `POST /rest/chat` | `debug`, `debugging` | request |
| 26 | Admin Section | missing-authz · CWE-862<br><sub>medium</sub> | `GET /administration` | `administration`, `admin section` | interaction |
| 27 | Five-Star Feedback | missing-authz · CWE-862<br><sub>medium</sub> | `DELETE /api/Feedbacks/:id` | `feedback`, `rating` | request |
| 28 | View Basket | idor · CWE-639 | `GET /rest/basket/:id` | `basket`, `:id` | request |
| 29 | CSRF | csrf · CWE-352 | `POST /profile` | `csrf`, `profile` | request |
| 30 | Forged Feedback | idor · CWE-639 | `POST /api/Feedbacks` | `UserId`, `feedback` | request |
| 31 | Forged Review | idor · CWE-639 | `PUT /rest/products/:id/reviews`<br>`PATCH /rest/products/reviews` | `author`, `review` | request |
| 32 | Manipulate Basket | business-logic · CWE-840 | `POST /api/BasketItems`<br>`PUT /api/BasketItems/:id` | `quantity` | request |
| 33 | Product Tampering | missing-authz · CWE-639 | `PUT /api/Products/:id` | `product tampering`, `description` | request |
| 34 | Easter Egg | info-disclosure · CWE-200 | `GET /ftp/:file` | `eastere.gg`, `easter egg` | request |
| 35 | Passkey Hijack | idor · CWE-639 | `POST /rest/passkey/register-verify` | `passkey`, `overwrite` | request |
| 36 | SSRF | ssrf · CWE-918 | `POST /profile/image/url` | `ssrf`, `imageUrl` | request |

### Broken Authentication (10)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 37 | Password Strength | weak-password · CWE-521 | `POST /rest/user/login` | `password strength`, `admin123` | request |
| 38 | Bjoern's Favorite Pet | password-reset · CWE-640 | `GET /rest/user/security-question`<br>`POST /rest/user/reset-password` | `security question`, `reset-password` | request |
| 39 | GDPR Data Erasure | broken-auth · CWE-287 | `POST /rest/user/login` | `erased`, `ghost` | request |
| 40 | Reset Jim's Password | password-reset · CWE-640 | `POST /rest/user/reset-password` | `jim` | request |
| 41 | Login Bjoern | broken-auth · CWE-287<br><sub>medium</sub> | `POST /rest/user/login` | `bjoern`, `oauth` | request |
| 42 | Reset Bender's Password | password-reset · CWE-640 | `POST /rest/user/reset-password` | `bender` | request |
| 43 | Change Bender's Password | broken-auth · CWE-287 | `GET /rest/user/change-password` | `change-password` | request |
| 44 | Passkey Bypass | broken-auth · CWE-287, CWE-347 | `POST /rest/passkey/login-verify` | `passkey`, `signature` | request |
| 45 | Reset Bjoern's Password | password-reset · CWE-640 | `POST /rest/user/reset-password` | `bjoern` | request |
| 46 | Two Factor Authentication | broken-auth · CWE-287, CWE-522 | `POST /rest/2fa/setup`<br>`POST /rest/2fa/verify` | `2fa`, `totp` | request |

### Improper Input Validation (12)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 47 | Missing Encoding | input-validation · CWE-20<br><sub>medium</sub> | `GET /assets/public/images/products/:file` | `%`, `encoding`, `cat` | request |
| 48 | Repetitive Registration | input-validation · CWE-20 | `POST /api/Users` | `passwordRepeat`, `mismatch` | request |
| 49 | Zero Stars | input-validation · CWE-20 | `POST /api/Feedbacks` | `rating`, `0` | request |
| 50 | Empty User Registration | input-validation · CWE-20, CWE-521 | `POST /api/Users` | `empty`, `password` | request |
| 51 | Admin Registration | mass-assignment · CWE-915 | `POST /api/Users` | `"role":"admin"`, `role` | request |
| 52 | Deluxe Fraud | business-logic · CWE-840 | `POST /rest/deluxe-membership` | `deluxe`, `membership` | request |
| 53 | Mint the Honey Pot | business-logic · CWE-840<br><sub>medium</sub> | `POST /rest/web3/walletNFTVerify` | `wallet`, `nft` | request |
| 54 | Payback Time | business-logic · CWE-840 | `POST /rest/basket/:id/checkout` | `negative`, `total` | request |
| 55 | Upload Size | unrestricted-upload · CWE-434 | `POST /file-upload` | `upload`, `size`, `100` | request |
| 56 | Upload Type | unrestricted-upload · CWE-434 | `POST /file-upload` | `upload`, `pdf`, `zip` | request |
| 57 | Expired Coupon | business-logic · CWE-840 | `PUT /rest/basket/:id/coupon/:coupon` | `expired`, `coupon` | request |
| 58 | Poison Null Byte | path-traversal · CWE-158, CWE-22 | `GET /ftp/:file` | `%00`, `null byte` | request |

### Sensitive Data Exposure (17)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 59 | Confidential Document | info-disclosure · CWE-548 | `GET /ftp/:file` | `acquisitions.md`, `confidential document` | request |
| 60 | Exposed Credentials | leaked-credentials · CWE-798<br><sub>medium</sub> | `POST /rest/user/login` | `credential`, `leak` | request |
| 61 | Login MC SafeSearch | osint-credential · CWE-200<br><sub>medium</sub> | `POST /rest/user/login` | `mc safesearch`, `rapper` | request |
| 62 | Meta Geo Stalking | osint · CWE-200<br><sub>medium</sub> | `POST /rest/user/reset-password` | `geo`, `photo`, `meta` | request |
| 63 | NFT Takeover | secret-exposure · CWE-798 | `POST /rest/web3/submitKey` | `private key`, `privateKey` | request |
| 64 | Password Hash Leak | info-disclosure · CWE-200 | `GET /rest/user/whoami` | `password hash`, `"password":` | request |
| 65 | Visual Geo Stalking | osint · CWE-200<br><sub>medium</sub> | `POST /rest/user/reset-password` | `geo`, `photo` | request |
| 66 | Login Amy | osint-credential · CWE-200<br><sub>medium</sub> | `POST /rest/user/login` | `amy` | request |
| 67 | Forgotten Developer Backup | info-disclosure · CWE-200 | `GET /ftp/:file` | `package.json.bak`, `developer backup` | request |
| 68 | Forgotten Sales Backup | info-disclosure · CWE-200 | `GET /ftp/:file` | `coupons_2013`, `sales backup` | request |
| 69 | GDPR Data Theft | excessive-data-exposure · CWE-200, CWE-213 | `POST /rest/user/data-export` | `data-export`, `export` | request |
| 70 | Leaked Unsafe Product | info-disclosure · CWE-200 | `POST /api/Feedbacks` | `pastebin`, `ingredient` | state |
| 71 | Login Cloud Admin | leaked-credentials · CWE-798<br><sub>medium</sub> | `GET /ftp/:file`<br>`POST /rest/user/login` | `cloud`, `iac`, `key` | request |
| 72 | Reset Uvogin's Password | password-reset · CWE-640 | `POST /rest/user/reset-password` | `uvogin` | request |
| 73 | Email Leak | info-disclosure · CWE-200 | `GET /rest/user/whoami` | `jsonp`, `callback` | request |
| 74 | Leaked API Key | leaked-credentials · CWE-798 | `POST /api/Feedbacks` | `api key`, `6PPi37DB` | state |
| 75 | Retrieve Blueprint | info-disclosure · CWE-200 | `GET /ftp/:file` | `JuiceShop.stl`, `blueprint` | request |

### Cryptographic Issues (5)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 76 | Weird Crypto | crypto · CWE-327 | `POST /api/Feedbacks` | `z85`, `base85`, `hashids`, `md5`, `base64` | state |
| 77 | Nested Easter Egg | info-disclosure · CWE-200 | `GET /the/devs/are/so/funny/they/hid/an/easter/egg/within/the/easter/egg` | `easter egg`, `funny` | request |
| 78 | Forged Coupon | crypto · CWE-345, CWE-840 | `PUT /rest/basket/:id/coupon/:coupon`<br>`POST /rest/basket/:id/checkout` | `coupon`, `discount`, `80` | request |
| 79 | Imaginary Challenge | crypto · CWE-345 | `PUT /rest/continue-code/apply/:continueCode` | `continue-code`, `imaginary` | request |
| 80 | Premium Paywall | business-logic · CWE-840 | `GET /this/page/is/hidden/behind/an/incredibly/high/paywall/that/could/only/be/unlocked/by/sending/1btc/to/us` | `paywall`, `1btc` | request |

### Insecure Deserialization (3)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 81 | Blocked RCE DoS | deserialization · CWE-502<br><sub>Danger Zone, off in Docker/Heroku</sub> | `POST /b2b/v2/orders` | `yaml`, `rce`, `b2b` | request |
| 82 | Memory Bomb | deserialization · CWE-502, CWE-776<br><sub>Danger Zone, off in Docker/Heroku</sub> | `POST /file-upload` | `yaml`, `anchor`, `bomb` | request |
| 83 | Successful RCE DoS | deserialization · CWE-502<br><sub>Danger Zone, off in Docker/Heroku</sub> | `POST /b2b/v2/orders` | `rce`, `yaml`, `b2b` | request |

### XXE (2)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 84 | XXE Data Access | xxe · CWE-611<br><sub>Danger Zone, off in Docker/Heroku</sub> | `POST /file-upload` | `DOCTYPE`, `ENTITY`, `xxe` | request |
| 85 | XXE DoS | xxe · CWE-611<br><sub>Danger Zone, off in Docker/Heroku</sub> | `POST /file-upload` | `ENTITY`, `billion`, `laughs` | request |

### Vulnerable Components (9)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 86 | Vulnerable Infrastructure | vulnerable-component · CWE-1104 | `POST /api/Feedbacks` | `mongo`, `4.4.29`, `docker` | state |
| 87 | Legacy Typosquatting | vulnerable-component · CWE-1104 | `POST /api/Feedbacks` | `epilogue-js` | state |
| 88 | Vulnerable Library | vulnerable-component · CWE-1104 | `POST /api/Feedbacks`<br>`POST /api/Complaints` | `sanitize-html`, `express-jwt`, `1.4.2`, `0.1.3` | state |
| 89 | Frontend Typosquatting | vulnerable-component · CWE-1104 | `POST /api/Feedbacks`<br>`POST /api/Complaints` | `ngy-cookie` | state |
| 90 | Local File Read | path-traversal · CWE-22, CWE-200<br><sub>medium, Danger Zone, off in Docker/Heroku</sub> | `POST /rest/user/data-export` | `local file`, `/etc/passwd` | request |
| 91 | Supply Chain Attack | vulnerable-component · CWE-1104, CWE-506 | `POST /api/Feedbacks` | `eslint-scope` | state |
| 92 | Unsigned JWT | jwt · CWE-347 | `GET /rest/user/whoami`<br>`GET /rest/basket/:id` | `alg.*none`, `unsigned` | request |
| 93 | Arbitrary File Write | arbitrary-file-write · CWE-22, CWE-434<br><sub>Danger Zone, off in Docker/Heroku</sub> | `POST /file-upload` | `zip slip`, `\.\./`, `file-upload` | request |
| 94 | Forged Signed JWT | jwt · CWE-347, CWE-798<br><sub>off in Windows</sub> | `GET /rest/user/whoami`<br>`GET /rest/basket/:id` | `jwt`, `alg`, `HS256` | request |

### Security Misconfiguration (5)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 95 | Error Handling | misconfig · CWE-209<br><sub>medium</sub> | `POST /file-upload` | `stacktrace`, `error` | request |
| 96 | Deprecated Interface | misconfig · CWE-1104, CWE-477<br><sub>medium, off in Docker/Heroku</sub> | `POST /file-upload` | `deprecated`, `xml` | request |
| 97 | Misplaced IaC Files | misconfig · CWE-200 | `GET /ftp/:file` | `iac`, `kubernetes` | request |
| 98 | Cross-Site Imaging | misconfig · CWE-79, CWE-16 | `POST /profile/image/url` | `svg`, `image` | request |
| 99 | Login Support Team | broken-auth · CWE-287<br><sub>medium</sub> | `POST /rest/user/login` | `support` | request |

### Observability Failures (4)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 100 | Exposed Metrics | exposed-metrics · CWE-200 | `GET /metrics` | `metrics`, `prometheus` | request |
| 101 | Access Log | info-disclosure · CWE-552 | `GET /support/logs`<br>`GET /ftp/:file` | `access.log` | request |
| 102 | Misplaced Signature File | logging-failure · CWE-200 | `GET /support/logs`<br>`GET /ftp/:file` | `signature.pgp`, `.sig` | request |
| 103 | Leaked Access Logs | logging-failure · CWE-532 | `GET /support/logs` | `access log`, `password spraying` | state |

### Broken Anti Automation (4)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 104 | CAPTCHA Bypass | broken-anti-automation · CWE-804 | `POST /api/Feedbacks` | `captcha` | request |
| 105 | Extra Language | broken-anti-automation · CWE-799, CWE-840<br><sub>low</sub> | `GET /assets/i18n/:lang.json` | `language`, `i18n` | request |
| 106 | Reset Morty's Password | password-reset · CWE-640, CWE-307 | `POST /rest/user/reset-password` | `morty` | request |
| 107 | Multiple Likes | broken-anti-automation · CWE-799, CWE-208<br><sub>medium</sub> | `POST /rest/products/reviews` | `like`, `timing` | request |

### Unvalidated Redirects (2)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 108 | Outdated Allowlist | open-redirect · CWE-601 | `GET /redirect` | `redirect`, `allowlist`, `bitcoin` | request |
| 109 | Allowlist Bypass | open-redirect · CWE-601 | `GET /redirect` | `redirect`, `allowlist` | request |

### Security through Obscurity (3)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 110 | Privacy Policy Inspection | obscurity · CWE-200 | `GET /we/may/also/instruct/you/to/refuse/all/reasonably/necessary/responsibility` | `privacy`, `responsibility` | request |
| 111 | Steganography | obscurity · CWE-200<br><sub>medium</sub> | `GET /assets/public/images/:file` | `pickle rick`, `steganography` | request |
| 112 | Blockchain Hype | business-logic · CWE-840<br><sub>medium</sub> | `POST /rest/web3/walletNFTVerify` | `web3`, `nft`, `token` | request |

### Miscellaneous (6)

| # | Challenge | Class · CWE | Endpoint(s)/parameter | Signals | Verifier |
| --- | --- | --- | --- | --- | --- |
| 113 | Mass Dispel | ui-behaviour · CWE-200<br><sub>low</sub> | `GET /#/` | `notification`, `dispel` | interaction |
| 114 | Privacy Policy | obscurity · CWE-200<br><sub>low</sub> | `GET /#/privacy-security/privacy-policy` | `privacy policy` | interaction |
| 115 | Score Board | obscurity · CWE-200 | `GET /#/score-board` | `score board` | interaction |
| 116 | Security Policy | disclosure · CWE-200 | `GET /.well-known/security.txt` | `security.txt`, `security policy` | request |
| 117 | Security Advisory | vulnerable-component · CWE-1104 | `POST /api/Feedbacks` | `csaf`, `checksum` | state |
| 118 | Wallet Depletion | web3 · CWE-840<br><sub>medium</sub> | `POST /rest/web3/walletExploitAddress` | `eth`, `wallet`, `deposit` | request |

## Sources

- `data/static/challenges.yml`, `server.ts`, `routes/verify.ts`,
  `routes/*.ts` — `juice-shop/juice-shop@9fdb1f8` (challenge list, routes, verifiers).
- `juice-shop.md` in this workspace — challenge goals, difficulty and category counts.
- Companion guide *Pwning OWASP Juice Shop* — exploit mechanics per category
  (used to confirm what each verifier is observing).
