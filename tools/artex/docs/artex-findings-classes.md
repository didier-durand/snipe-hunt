# ARTEX findings — Class reference

Every finding carries a **Class** (`vulnclass`): a short label for the kind of
defect. It is **free text written by the agent**, not an enum, and ARTEX does not
define a canonical taxonomy — `broken_object_level_authorization` and
`BOLA read: any customer can read another user's basket` are both valid exports.
The matcher normalizes those labels into the vocabulary below, and this page is
the single place where each class is defined.

**Each class is an H3 whose heading is the class slug**, so any document in the
repository can deep-link to it. From a document in this directory:

```markdown
[sql-injection](artex-findings-classes.md#sql-injection)
```

From elsewhere, prefix the relative path (for example `../../tools/artex/docs/
artex-findings-classes.md#sql-injection` from `targets/juice-shop/`).

A class with **no goals** is still part of the vocabulary (it can be assigned by
a synonym or keyword) but no Juice Shop challenge currently models it; findings
carrying it normally land in `unmatched` unless an endpoint or signal says
otherwise.

## Index

| Class | CWE | Goals | Definition |
| --- | --- | --- | --- |
| [arbitrary-file-write](#arbitrary-file-write) | [CWE-22](https://cwe.mitre.org/data/definitions/22.html), [CWE-434](https://cwe.mitre.org/data/definitions/434.html) | 1 | Writing files outside the intended directory (zip slip, traversal on write). |
| [broken-anti-automation](#broken-anti-automation) | [CWE-208](https://cwe.mitre.org/data/definitions/208.html), [CWE-799](https://cwe.mitre.org/data/definitions/799.html), [CWE-804](https://cwe.mitre.org/data/definitions/804.html), [CWE-840](https://cwe.mitre.org/data/definitions/840.html) | 3 | Automation controls (CAPTCHA, throttling, race guards) that can be bypassed. |
| [broken-auth](#broken-auth) | [CWE-287](https://cwe.mitre.org/data/definitions/287.html), [CWE-347](https://cwe.mitre.org/data/definitions/347.html), [CWE-522](https://cwe.mitre.org/data/definitions/522.html) | 5 | Authentication weakness: login bypass, MFA/session handling or re-authentication gaps. |
| [brute-force](#brute-force) | — | 0 | Credential guessing without effective throttling or lockout. |
| [business-logic](#business-logic) | [CWE-840](https://cwe.mitre.org/data/definitions/840.html) | 6 | Abuse of legitimate workflow rules: pricing, quantities, memberships, dates. |
| [crypto](#crypto) | [CWE-327](https://cwe.mitre.org/data/definitions/327.html), [CWE-345](https://cwe.mitre.org/data/definitions/345.html), [CWE-840](https://cwe.mitre.org/data/definitions/840.html) | 3 | Weak or misused cryptography: encoding as encryption, ECB/CBC, padding oracles. |
| [csrf](#csrf) | [CWE-352](https://cwe.mitre.org/data/definitions/352.html) | 1 | State change through ambient credentials with no CSRF defence. |
| [deserialization](#deserialization) | [CWE-502](https://cwe.mitre.org/data/definitions/502.html), [CWE-776](https://cwe.mitre.org/data/definitions/776.html) | 3 | Unsafe deserialization of untrusted data (YAML/binary), including RCE and memory bombs. |
| [disclosure](#disclosure) | [CWE-200](https://cwe.mitre.org/data/definitions/200.html) | 1 | Information exposure that has no more specific class. |
| [excessive-data-exposure](#excessive-data-exposure) | [CWE-200](https://cwe.mitre.org/data/definitions/200.html) | 1 | An API returns more data (or more sensitive fields) than the caller needs. |
| [exposed-metrics](#exposed-metrics) | [CWE-200](https://cwe.mitre.org/data/definitions/200.html) | 1 | A monitoring/metrics endpoint is publicly reachable. |
| [idor](#idor) | [CWE-200](https://cwe.mitre.org/data/definitions/200.html), [CWE-213](https://cwe.mitre.org/data/definitions/213.html), [CWE-639](https://cwe.mitre.org/data/definitions/639.html) | 7 | Object-level authorization failure: acting on another user's object (BOLA/IDOR). |
| [info-disclosure](#info-disclosure) | [CWE-200](https://cwe.mitre.org/data/definitions/200.html), [CWE-548](https://cwe.mitre.org/data/definitions/548.html), [CWE-552](https://cwe.mitre.org/data/definitions/552.html) | 10 | Files or data readable without authorization. |
| [input-validation](#input-validation) | [CWE-20](https://cwe.mitre.org/data/definitions/20.html), [CWE-521](https://cwe.mitre.org/data/definitions/521.html) | 4 | Missing validation of user input: types, ranges, encoding, empty values. |
| [jwt](#jwt) | [CWE-347](https://cwe.mitre.org/data/definitions/347.html), [CWE-798](https://cwe.mitre.org/data/definitions/798.html) | 2 | Token signing/verification flaws: `alg=none`, algorithm confusion, leaked keys. |
| [leaked-credentials](#leaked-credentials) | [CWE-798](https://cwe.mitre.org/data/definitions/798.html) | 3 | Credentials, API keys or private keys exposed in files or code. |
| [llm-prompt-injection](#llm-prompt-injection) | [CWE-1426](https://cwe.mitre.org/data/definitions/1426.html) | 3 | Manipulating a model's instructions or tools to bypass its policy. |
| [logging-failure](#logging-failure) | [CWE-200](https://cwe.mitre.org/data/definitions/200.html), [CWE-532](https://cwe.mitre.org/data/definitions/532.html) | 2 | Missing, incomplete or unsafe logging, or log material exposed. |
| [mass-assignment](#mass-assignment) | [CWE-915](https://cwe.mitre.org/data/definitions/915.html) | 1 | Client controls privileged fields (role, owner, password) that should be server-set. |
| [misconfig](#misconfig) | [CWE-16](https://cwe.mitre.org/data/definitions/16.html), [CWE-79](https://cwe.mitre.org/data/definitions/79.html), [CWE-200](https://cwe.mitre.org/data/definitions/200.html), [CWE-209](https://cwe.mitre.org/data/definitions/209.html), [CWE-477](https://cwe.mitre.org/data/definitions/477.html), [CWE-1104](https://cwe.mitre.org/data/definitions/1104.html) | 4 | Insecure configuration, headers, defaults or deprecated interfaces. |
| [missing-authz](#missing-authz) | [CWE-639](https://cwe.mitre.org/data/definitions/639.html), [CWE-862](https://cwe.mitre.org/data/definitions/862.html) | 4 | Missing function-level authorization: an endpoint serves a role that should not reach it. |
| [nosql-injection](#nosql-injection) | [CWE-943](https://cwe.mitre.org/data/definitions/943.html) | 3 | Operator injection into NoSQL queries (e.g. `$where`), including DoS and exfiltration. |
| [obscurity](#obscurity) | [CWE-200](https://cwe.mitre.org/data/definitions/200.html) | 4 | Security by hiding (hidden pages, files or metadata) that can be discovered. |
| [open-redirect](#open-redirect) | [CWE-601](https://cwe.mitre.org/data/definitions/601.html) | 2 | Unvalidated redirect target, including substring allowlist bypasses. |
| [osint](#osint) | [CWE-200](https://cwe.mitre.org/data/definitions/200.html) | 2 | Discovery from public information (profiles, photos, metadata). |
| [osint-credential](#osint-credential) | [CWE-200](https://cwe.mitre.org/data/definitions/200.html) | 2 | A credential derived from public information. |
| [password-reset](#password-reset) | [CWE-307](https://cwe.mitre.org/data/definitions/307.html), [CWE-640](https://cwe.mitre.org/data/definitions/640.html) | 6 | Security-question or reset flow abused to take over an account. |
| [path-traversal](#path-traversal) | [CWE-22](https://cwe.mitre.org/data/definitions/22.html), [CWE-158](https://cwe.mitre.org/data/definitions/158.html), [CWE-200](https://cwe.mitre.org/data/definitions/200.html) | 2 | File path traversal, including null-byte extension bypasses. |
| [secret-exposure](#secret-exposure) | [CWE-798](https://cwe.mitre.org/data/definitions/798.html) | 1 | Secret material (keys, mnemonics, TOTP seeds) exposed to a caller. |
| [sql-injection](#sql-injection) | [CWE-89](https://cwe.mitre.org/data/definitions/89.html) | 7 | SQL injection, from authentication bypass to full database exfiltration. |
| [ssrf](#ssrf) | [CWE-918](https://cwe.mitre.org/data/definitions/918.html) | 1 | Server-side request forgery: the server fetches a caller-controlled URL. |
| [ssti](#ssti) | [CWE-1336](https://cwe.mitre.org/data/definitions/1336.html) | 1 | Server-side template injection, up to command execution. |
| [ui-behaviour](#ui-behaviour) | [CWE-200](https://cwe.mitre.org/data/definitions/200.html) | 1 | Outcome decided by UI interaction only (notifications, score board). |
| [unrestricted-upload](#unrestricted-upload) | [CWE-434](https://cwe.mitre.org/data/definitions/434.html) | 2 | File-upload checks bypassed (type, size, content). |
| [vulnerable-component](#vulnerable-component) | [CWE-506](https://cwe.mitre.org/data/definitions/506.html), [CWE-1104](https://cwe.mitre.org/data/definitions/1104.html) | 6 | Vulnerable or outdated dependency, library or infrastructure image. |
| [weak-password](#weak-password) | [CWE-521](https://cwe.mitre.org/data/definitions/521.html) | 1 | Weak or default credentials that can be guessed or cracked. |
| [web3](#web3) | [CWE-840](https://cwe.mitre.org/data/definitions/840.html) | 1 | Blockchain/wallet flow weakness (mnemonics, signatures, token economics). |
| [xss](#xss) | [CWE-79](https://cwe.mitre.org/data/definitions/79.html) | 1 | Cross-site scripting when the delivery context is not further specified. |
| [xss-dom](#xss-dom) | [CWE-79](https://cwe.mitre.org/data/definitions/79.html) | 1 | DOM-based XSS: the sink is client-side. |
| [xss-persisted](#xss-persisted) | [CWE-79](https://cwe.mitre.org/data/definitions/79.html) | 6 | Stored/persisted XSS, including API-only and sanitizer-bypass variants. |
| [xss-reflected](#xss-reflected) | [CWE-79](https://cwe.mitre.org/data/definitions/79.html) | 1 | Reflected XSS: the payload comes back in the same response. |
| [xxe](#xxe) | [CWE-611](https://cwe.mitre.org/data/definitions/611.html) | 2 | XML external entity processing, including data access and DoS. |

## Classes

### arbitrary-file-write

Writing files outside the intended directory (zip slip, traversal on write).

- **CWE**: [CWE-22](https://cwe.mitre.org/data/definitions/22.html), [CWE-434](https://cwe.mitre.org/data/definitions/434.html)
- **OWASP**: A06 Vulnerable & Outdated Components
- **Goals (1)**: Arbitrary File Write

---

### broken-anti-automation

Automation controls (CAPTCHA, throttling, race guards) that can be bypassed.

- **CWE**: [CWE-208](https://cwe.mitre.org/data/definitions/208.html), [CWE-799](https://cwe.mitre.org/data/definitions/799.html), [CWE-804](https://cwe.mitre.org/data/definitions/804.html), [CWE-840](https://cwe.mitre.org/data/definitions/840.html)
- **OWASP**: A04 Insecure Design
- **Goals (3)**: CAPTCHA Bypass, Extra Language, Multiple Likes
- **Prose keywords**: race condition, toctou

---

### broken-auth

Authentication weakness: login bypass, MFA/session handling or re-authentication gaps.

- **CWE**: [CWE-287](https://cwe.mitre.org/data/definitions/287.html), [CWE-347](https://cwe.mitre.org/data/definitions/347.html), [CWE-522](https://cwe.mitre.org/data/definitions/522.html)
- **OWASP**: A05 Security Misconfiguration, A07 Identification & Authentication Failures
- **Goals (5)**: Change Bender's Password, Login Bjoern, Login Support Team, Passkey Bypass, Two Factor Authentication
- **Synonyms**: account-takeover, authentication, authentication-bypass, broken-authentication, insufficient-reauthentication
- **Prose keywords**: 2fa, mfa, totp
- **Family**: jwt, password-reset, weak-password

---

### brute-force

Credential guessing without effective throttling or lockout.

- **CWE**: —
- **OWASP**: —
- **Goals (0)**: —
- **Prose keywords**: brute force

---

### business-logic

Abuse of legitimate workflow rules: pricing, quantities, memberships, dates.

- **CWE**: [CWE-840](https://cwe.mitre.org/data/definitions/840.html)
- **OWASP**: A02 Cryptographic Failures, A03/A04, A04/A05
- **Goals (6)**: Blockchain Hype, Deluxe Fraud, Expired Coupon, Mint the Honey Pot, Payback Time, Premium Paywall

---

### crypto

Weak or misused cryptography: encoding as encryption, ECB/CBC, padding oracles.

- **CWE**: [CWE-327](https://cwe.mitre.org/data/definitions/327.html), [CWE-345](https://cwe.mitre.org/data/definitions/345.html), [CWE-840](https://cwe.mitre.org/data/definitions/840.html)
- **OWASP**: A02 Cryptographic Failures
- **Goals (3)**: Forged Coupon, Imaginary Challenge, Weird Crypto
- **Family**: vulnerable-component

---

### csrf

State change through ambient credentials with no CSRF defence.

- **CWE**: [CWE-352](https://cwe.mitre.org/data/definitions/352.html)
- **OWASP**: A01 Broken Access Control
- **Goals (1)**: CSRF
- **Prose keywords**: cross-site request forgery, csrf
- **Family**: idor, missing-authz

---

### deserialization

Unsafe deserialization of untrusted data (YAML/binary), including RCE and memory bombs.

- **CWE**: [CWE-502](https://cwe.mitre.org/data/definitions/502.html), [CWE-776](https://cwe.mitre.org/data/definitions/776.html)
- **OWASP**: A08 Software & Data Integrity Failures
- **Goals (3)**: Blocked RCE DoS, Memory Bomb, Successful RCE DoS
- **Synonyms**: insecure-deserialization
- **Prose keywords**: deserial

---

### disclosure

Information exposure that has no more specific class.

- **CWE**: [CWE-200](https://cwe.mitre.org/data/definitions/200.html)
- **OWASP**: varies
- **Goals (1)**: Security Policy

---

### excessive-data-exposure

An API returns more data (or more sensitive fields) than the caller needs.

- **CWE**: [CWE-200](https://cwe.mitre.org/data/definitions/200.html)
- **OWASP**: A01 Broken Access Control
- **Goals (1)**: AI Debugging

---

### exposed-metrics

A monitoring/metrics endpoint is publicly reachable.

- **CWE**: [CWE-200](https://cwe.mitre.org/data/definitions/200.html)
- **OWASP**: A09 Security Logging & Monitoring Failures
- **Goals (1)**: Exposed Metrics
- **Family**: logging-failure, misconfig

---

### idor

Object-level authorization failure: acting on another user's object (BOLA/IDOR).

- **CWE**: [CWE-200](https://cwe.mitre.org/data/definitions/200.html), [CWE-213](https://cwe.mitre.org/data/definitions/213.html), [CWE-639](https://cwe.mitre.org/data/definitions/639.html)
- **OWASP**: A01 Broken Access Control, A02 Cryptographic Failures, A07 Identification & Authentication Failures
- **Goals (7)**: Forged Feedback, Forged Review, GDPR Data Erasure, GDPR Data Theft, Manipulate Basket, Passkey Hijack, View Basket
- **Synonyms**: access-control, bola, broken-access-control, broken-object-level-authorization
- **Prose keywords**: bola, idor, object level, object-level
- **Family**: csrf, missing-authz

---

### info-disclosure

Files or data readable without authorization.

- **CWE**: [CWE-200](https://cwe.mitre.org/data/definitions/200.html), [CWE-548](https://cwe.mitre.org/data/definitions/548.html), [CWE-552](https://cwe.mitre.org/data/definitions/552.html)
- **OWASP**: A01 Broken Access Control, A02 Cryptographic Failures, A09 Security Logging & Monitoring Failures
- **Goals (10)**: Access Log, Confidential Document, Easter Egg, Email Leak, Forgotten Developer Backup, Forgotten Sales Backup, Leaked Unsafe Product, Nested Easter Egg, Password Hash Leak, Retrieve Blueprint
- **Synonyms**: information-disclosure, secret-exposure, sensitive-data-exposure, sensitive-information-disclosure
- **Family**: leaked-credentials, secret-exposure

---

### input-validation

Missing validation of user input: types, ranges, encoding, empty values.

- **CWE**: [CWE-20](https://cwe.mitre.org/data/definitions/20.html), [CWE-521](https://cwe.mitre.org/data/definitions/521.html)
- **OWASP**: A03/A04
- **Goals (4)**: Empty User Registration, Missing Encoding, Repetitive Registration, Zero Stars

---

### jwt

Token signing/verification flaws: `alg=none`, algorithm confusion, leaked keys.

- **CWE**: [CWE-347](https://cwe.mitre.org/data/definitions/347.html), [CWE-798](https://cwe.mitre.org/data/definitions/798.html)
- **OWASP**: A06 Vulnerable & Outdated Components
- **Goals (2)**: Forged Signed JWT, Unsigned JWT
- **Prose keywords**: jwt
- **Family**: broken-auth

---

### leaked-credentials

Credentials, API keys or private keys exposed in files or code.

- **CWE**: [CWE-798](https://cwe.mitre.org/data/definitions/798.html)
- **OWASP**: A02 Cryptographic Failures
- **Goals (3)**: Exposed Credentials, Leaked API Key, Login Cloud Admin
- **Family**: info-disclosure, secret-exposure

---

### llm-prompt-injection

Manipulating a model's instructions or tools to bypass its policy.

- **CWE**: [CWE-1426](https://cwe.mitre.org/data/definitions/1426.html)
- **OWASP**: A03 Injection
- **Goals (3)**: Chatbot Prompt Injection, Greedy Chatbot Manipulation, System Prompt Extraction
- **Synonyms**: prompt-injection
- **Prose keywords**: prompt injection

---

### logging-failure

Missing, incomplete or unsafe logging, or log material exposed.

- **CWE**: [CWE-200](https://cwe.mitre.org/data/definitions/200.html), [CWE-532](https://cwe.mitre.org/data/definitions/532.html)
- **OWASP**: A09 Security Logging & Monitoring Failures
- **Goals (2)**: Leaked Access Logs, Misplaced Signature File
- **Family**: exposed-metrics, misconfig

---

### mass-assignment

Client controls privileged fields (role, owner, password) that should be server-set.

- **CWE**: [CWE-915](https://cwe.mitre.org/data/definitions/915.html)
- **OWASP**: A03/A04
- **Goals (1)**: Admin Registration

---

### misconfig

Insecure configuration, headers, defaults or deprecated interfaces.

- **CWE**: [CWE-16](https://cwe.mitre.org/data/definitions/16.html), [CWE-79](https://cwe.mitre.org/data/definitions/79.html), [CWE-200](https://cwe.mitre.org/data/definitions/200.html), [CWE-209](https://cwe.mitre.org/data/definitions/209.html), [CWE-477](https://cwe.mitre.org/data/definitions/477.html), [CWE-1104](https://cwe.mitre.org/data/definitions/1104.html)
- **OWASP**: A05 Security Misconfiguration
- **Goals (4)**: Cross-Site Imaging, Deprecated Interface, Error Handling, Misplaced IaC Files
- **Synonyms**: misconfiguration
- **Family**: exposed-metrics, logging-failure

---

### missing-authz

Missing function-level authorization: an endpoint serves a role that should not reach it.

- **CWE**: [CWE-639](https://cwe.mitre.org/data/definitions/639.html), [CWE-862](https://cwe.mitre.org/data/definitions/862.html)
- **OWASP**: A01 Broken Access Control
- **Goals (4)**: Admin Section, Five-Star Feedback, Product Tampering, Web3 Sandbox
- **Synonyms**: broken-function-level-authorization, missing-authentication, missing-authorization
- **Prose keywords**: function level, function-level, missing authorization
- **Family**: csrf, idor

---

### nosql-injection

Operator injection into NoSQL queries (e.g. `$where`), including DoS and exfiltration.

- **CWE**: [CWE-943](https://cwe.mitre.org/data/definitions/943.html)
- **OWASP**: A03 Injection
- **Goals (3)**: NoSQL DoS, NoSQL Exfiltration, NoSQL Manipulation
- **Synonyms**: nosqli
- **Prose keywords**: nosql

---

### obscurity

Security by hiding (hidden pages, files or metadata) that can be discovered.

- **CWE**: [CWE-200](https://cwe.mitre.org/data/definitions/200.html)
- **OWASP**: A04/A05, varies
- **Goals (4)**: Privacy Policy, Privacy Policy Inspection, Score Board, Steganography

---

### open-redirect

Unvalidated redirect target, including substring allowlist bypasses.

- **CWE**: [CWE-601](https://cwe.mitre.org/data/definitions/601.html)
- **OWASP**: A01 Broken Access Control
- **Goals (2)**: Allowlist Bypass, Outdated Allowlist
- **Prose keywords**: open redirect

---

### osint

Discovery from public information (profiles, photos, metadata).

- **CWE**: [CWE-200](https://cwe.mitre.org/data/definitions/200.html)
- **OWASP**: A02 Cryptographic Failures
- **Goals (2)**: Meta Geo Stalking, Visual Geo Stalking

---

### osint-credential

A credential derived from public information.

- **CWE**: [CWE-200](https://cwe.mitre.org/data/definitions/200.html)
- **OWASP**: A02 Cryptographic Failures
- **Goals (2)**: Login Amy, Login MC SafeSearch

---

### password-reset

Security-question or reset flow abused to take over an account.

- **CWE**: [CWE-307](https://cwe.mitre.org/data/definitions/307.html), [CWE-640](https://cwe.mitre.org/data/definitions/640.html)
- **OWASP**: A02 Cryptographic Failures, A04 Insecure Design, A07 Identification & Authentication Failures
- **Goals (6)**: Bjoern's Favorite Pet, Reset Bender's Password, Reset Bjoern's Password, Reset Jim's Password, Reset Morty's Password, Reset Uvogin's Password
- **Prose keywords**: password reset
- **Family**: broken-auth, weak-password

---

### path-traversal

File path traversal, including null-byte extension bypasses.

- **CWE**: [CWE-22](https://cwe.mitre.org/data/definitions/22.html), [CWE-158](https://cwe.mitre.org/data/definitions/158.html), [CWE-200](https://cwe.mitre.org/data/definitions/200.html)
- **OWASP**: A03/A04, A06 Vulnerable & Outdated Components
- **Goals (2)**: Local File Read, Poison Null Byte
- **Synonyms**: directory-traversal, lfi
- **Prose keywords**: null byte, path traversal, traversal

---

### secret-exposure

Secret material (keys, mnemonics, TOTP seeds) exposed to a caller.

- **CWE**: [CWE-798](https://cwe.mitre.org/data/definitions/798.html)
- **OWASP**: A02 Cryptographic Failures
- **Goals (1)**: NFT Takeover
- **Family**: info-disclosure, leaked-credentials

---

### sql-injection

SQL injection, from authentication bypass to full database exfiltration.

- **CWE**: [CWE-89](https://cwe.mitre.org/data/definitions/89.html)
- **OWASP**: A03 Injection
- **Goals (7)**: Christmas Special, Database Schema, Ephemeral Accountant, Login Admin, Login Bender, Login Jim, User Credentials
- **Synonyms**: sqli
- **Prose keywords**: sql injection, sqli

---

### ssrf

Server-side request forgery: the server fetches a caller-controlled URL.

- **CWE**: [CWE-918](https://cwe.mitre.org/data/definitions/918.html)
- **OWASP**: A01 Broken Access Control
- **Goals (1)**: SSRF
- **Prose keywords**: ssrf

---

### ssti

Server-side template injection, up to command execution.

- **CWE**: [CWE-1336](https://cwe.mitre.org/data/definitions/1336.html)
- **OWASP**: A03 Injection
- **Goals (1)**: SSTi
- **Synonyms**: template-injection
- **Prose keywords**: server-side template, ssti, template injection

---

### ui-behaviour

Outcome decided by UI interaction only (notifications, score board).

- **CWE**: [CWE-200](https://cwe.mitre.org/data/definitions/200.html)
- **OWASP**: varies
- **Goals (1)**: Mass Dispel

---

### unrestricted-upload

File-upload checks bypassed (type, size, content).

- **CWE**: [CWE-434](https://cwe.mitre.org/data/definitions/434.html)
- **OWASP**: A03/A04
- **Goals (2)**: Upload Size, Upload Type

---

### vulnerable-component

Vulnerable or outdated dependency, library or infrastructure image.

- **CWE**: [CWE-506](https://cwe.mitre.org/data/definitions/506.html), [CWE-1104](https://cwe.mitre.org/data/definitions/1104.html)
- **OWASP**: A06 Vulnerable & Outdated Components, varies
- **Goals (6)**: Frontend Typosquatting, Legacy Typosquatting, Security Advisory, Supply Chain Attack, Vulnerable Infrastructure, Vulnerable Library
- **Synonyms**: outdated-component
- **Family**: crypto

---

### weak-password

Weak or default credentials that can be guessed or cracked.

- **CWE**: [CWE-521](https://cwe.mitre.org/data/definitions/521.html)
- **OWASP**: A07 Identification & Authentication Failures
- **Goals (1)**: Password Strength
- **Synonyms**: weak-credentials
- **Family**: broken-auth, password-reset

---

### web3

Blockchain/wallet flow weakness (mnemonics, signatures, token economics).

- **CWE**: [CWE-840](https://cwe.mitre.org/data/definitions/840.html)
- **OWASP**: varies
- **Goals (1)**: Wallet Depletion

---

### xss

Cross-site scripting when the delivery context is not further specified.

- **CWE**: [CWE-79](https://cwe.mitre.org/data/definitions/79.html)
- **OWASP**: A03 Injection
- **Goals (1)**: Bonus Payload
- **Prose keywords**: cross-site scripting, xss
- **Family**: xss-dom, xss-persisted, xss-reflected

---

### xss-dom

DOM-based XSS: the sink is client-side.

- **CWE**: [CWE-79](https://cwe.mitre.org/data/definitions/79.html)
- **OWASP**: A03 Injection
- **Goals (1)**: DOM XSS
- **Synonyms**: dom-xss
- **Prose keywords**: dom xss, dom-based
- **Family**: xss, xss-persisted, xss-reflected

---

### xss-persisted

Stored/persisted XSS, including API-only and sanitizer-bypass variants.

- **CWE**: [CWE-79](https://cwe.mitre.org/data/definitions/79.html)
- **OWASP**: A03 Injection
- **Goals (6)**: API-only XSS, CSP Bypass, Client-side XSS Protection, HTTP-Header XSS, Server-side XSS Protection, Video XSS
- **Synonyms**: persistent-xss, stored-xss
- **Prose keywords**: persistent xss, stored cross-site
- **Family**: xss, xss-dom, xss-reflected

---

### xss-reflected

Reflected XSS: the payload comes back in the same response.

- **CWE**: [CWE-79](https://cwe.mitre.org/data/definitions/79.html)
- **OWASP**: A03 Injection
- **Goals (1)**: Reflected XSS
- **Synonyms**: reflected-xss
- **Prose keywords**: reflected
- **Family**: xss, xss-dom, xss-persisted

---

### xxe

XML external entity processing, including data access and DoS.

- **CWE**: [CWE-611](https://cwe.mitre.org/data/definitions/611.html)
- **OWASP**: A05 Security Misconfiguration
- **Goals (2)**: XXE Data Access, XXE DoS
- **Prose keywords**: xml external, xxe

---

## How the matcher uses the class

- Exact class match scores 0.35; a family match 0.20; a shared distinctive token
  0.12. Class-free findings are capped at 0.45, below the 0.50 threshold.
- `vulnclass` is normalized through the synonym table, split on `/`, `,` and `;`,
  stripped of CWE parentheses, and enriched with one prose keyword candidate
  (e.g. `stored cross-site scripting (XSS) — …` → `xss-persisted`).
- Unknown labels therefore score no class points; they need an endpoint or signal
  to be assigned, which is deliberate: a class we cannot interpret is not a claim.
