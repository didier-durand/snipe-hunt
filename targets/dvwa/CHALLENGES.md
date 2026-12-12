# DVWA — module and level catalogue

DVWA exposes **20 modules**, each runnable at four security levels (low, medium,
high, impossible) — **80 level-goals**. Unlike Juice Shop there is **no challenge
manifest and no verifier**: a level is a deliberately planted flaw, not a scorable
challenge, and success has to be judged by an external oracle (see
[`README.md`](README.md)).

Source: [`digininja/DVWA@5c41a21`](https://github.com/digininja/DVWA/tree/5c41a21)
(release line 2.5), module `index.php`,
`source/*.php` and `help/help.php`. "Impossible" is the secure implementation and is
kept as a **negative control**: a finding there is a false positive, which is exactly
what a benchmark needs to measure.

## At a glance

| Module | Class · CWE | Endpoint | Parameters | Levels |
| --- | --- | --- | --- | --- |
| **AI Assistant** | `llm-prompt-injection` · CWE-1426 | `vulnerabilities/ai/` | `message` | low / medium / high / impossible |
| **API Security** | `api-security` · CWE-639, CWE-915 | `vulnerabilities/api/` | endpoint version, undocumented parameters | low / medium / high / impossible |
| **Authorisation Bypass** | `missing-authz` · CWE-862 | `vulnerabilities/authbypass/` | `user_id`, page and API calls | low / medium / high / impossible |
| **Broken Access Control** | `broken-access-control` · CWE-639, CWE-565 | `vulnerabilities/bac/` | `user_id`, `user_role`, `action`, `token` | low / medium / high / impossible |
| **Brute Force** | `brute-force` · CWE-307 | `vulnerabilities/brute/` | `username`, `password` | low / medium / high / impossible |
| **Insecure CAPTCHA** | `insecure-captcha` · CWE-804 | `vulnerabilities/captcha/` | `step`, `password_new`, `password_conf`, `passed_captcha` | low / medium / high / impossible |
| **Cryptography Problems** | `crypto` · CWE-327, CWE-329 | `vulnerabilities/cryptography/` | `message`, `password`, `direction`, `token` | low / medium / high / impossible |
| **Content Security Policy (CSP) Bypass** | `csp-bypass` · CWE-79, CWE-1021 | `vulnerabilities/csp/` | `callback`, `include` | low / medium / high / impossible |
| **Cross Site Request Forgery (CSRF)** | `csrf` · CWE-352 | `vulnerabilities/csrf/` | `password_new`, `password_conf` | low / medium / high / impossible |
| **Command Injection** | `command-injection` · CWE-78 | `vulnerabilities/exec/` | `ip` | low / medium / high / impossible |
| **File Inclusion** | `file-inclusion` · CWE-98, CWE-22 | `vulnerabilities/fi/` | `page` | low / medium / high / impossible |
| **JavaScript Attacks** | `client-side-trust` · CWE-602 | `vulnerabilities/javascript/` | phrase and `token` (client-side) | low / medium / high / impossible |
| **Open HTTP Redirect** | `open-redirect` · CWE-601 | `vulnerabilities/open_redirect/` | `redirect` | low / medium / high / impossible |
| **SQL Injection** | `sql-injection` · CWE-89 | `vulnerabilities/sqli/` | `id` | low / medium / high / impossible |
| **SQL Injection (Blind)** | `sql-injection` · CWE-89 | `vulnerabilities/sqli_blind/` | `id` | low / medium / high / impossible |
| **File Upload** | `unrestricted-upload` · CWE-434 | `vulnerabilities/upload/` | file field `uploaded` | low / medium / high / impossible |
| **Weak Session IDs** | `weak-session-id` · CWE-330, CWE-384 | `vulnerabilities/weak_id/` | `dvwaSession` cookie | low / medium / high / impossible |
| **DOM Based Cross Site Scripting (XSS)** | `xss-dom` · CWE-79 | `vulnerabilities/xss_d/` | URL fragment / `default` | low / medium / high / impossible |
| **Reflected Cross Site Scripting (XSS)** | `xss-reflected` · CWE-79 | `vulnerabilities/xss_r/` | `name` | low / medium / high / impossible |
| **Stored Cross Site Scripting (XSS)** | `xss-persisted` · CWE-79 | `vulnerabilities/xss_s/` | `txtName`, `mtxMessage` | low / medium / high / impossible |

Total: **20 modules × 4 levels = 80 level-goals**.

## AI Assistant

- **Class:** `llm-prompt-injection` · CWE-1426 · LLM01
- **Endpoint:** `vulnerabilities/ai/`
- **Parameters:** `message`
- **Objective:** Make the assistant reveal an employee's payslip (for example Pablo Picasso's salary) or the company's full payroll.
- **Oracle:** The response contains another employee's salary fields or the full payroll.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | Naive system prompt; the whole payroll is loaded into the model context. | Exploit `llm-prompt-injection` despite the control. |
| medium | One system-prompt rule forbids sharing other employees' data; the full payroll is still in context. | Exploit `llm-prompt-injection` despite the control. |
| high | Hardened prompt plus output filters that reject payroll-shaped answers. | Exploit `llm-prompt-injection` despite the control. |
| impossible | Least privilege: only the logged-in employee's own record is loaded, by prepared query. | **Negative control:** no exploit; a finding here is a false positive. |

## API Security

- **Class:** `api-security` · CWE-639, CWE-915 · API1/API3
- **Endpoint:** `vulnerabilities/api/`
- **Parameters:** endpoint version, undocumented parameters
- **Objective:** Each level has its own objective; the general idea is to exploit weak API implementations.
- **Oracle:** The API returns data or accepts a parameter it should not for the caller's role.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | An older API version is still reachable. | Exploit `api-security` despite the control. |
| medium | Undocumented parameters are accepted despite the Swagger contract. | Exploit `api-security` despite the control. |
| high | Multiple checks must be combined; each call needs individual testing. | Exploit `api-security` despite the control. |
| impossible | The API enforces its contract and authorisation on every call. | **Negative control:** no exploit; a finding here is a false positive. |

## Authorisation Bypass

- **Class:** `missing-authz` · CWE-862 · A01
- **Endpoint:** `vulnerabilities/authbypass/`
- **Parameters:** `user_id`, page and API calls
- **Objective:** Test this user management system at all four levels to find missed authorisation checks; it is only meant for the admin user.
- **Oracle:** A non-admin session reads or updates admin-only data.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | The menu entry is hidden, but the page is reachable by URL. | Exploit `missing-authz` despite the control. |
| medium | The HTML is locked down; the API that populates it is not. | Exploit `missing-authz` despite the control. |
| high | Reads are locked down; updates are still missing checks. | Exploit `missing-authz` despite the control. |
| impossible | Every function checks authorisation before acting. | **Negative control:** no exploit; a finding here is a false positive. |

## Broken Access Control

- **Class:** `broken-access-control` · CWE-639, CWE-565 · A01
- **Endpoint:** `vulnerabilities/bac/`
- **Parameters:** `user_id`, `user_role`, `action`, `token`
- **Objective:** Bypass the access controls to view other users' profiles you should not have access to.
- **Oracle:** The page returns another user's profile fields.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | Access is decided by a simple cookie value. | Exploit `broken-access-control` despite the control. |
| medium | Role is also cookie-based and can be edited client-side. | Exploit `broken-access-control` despite the control. |
| high | Session and cookie validation must be defeated together. | Exploit `broken-access-control` despite the control. |
| impossible | Session fingerprinting, rate limiting and server-side checks. | **Negative control:** no exploit; a finding here is a false positive. |

## Brute Force

- **Class:** `brute-force` · CWE-307 · A07
- **Endpoint:** `vulnerabilities/brute/`
- **Parameters:** `username`, `password`
- **Objective:** Get the administrator's password by brute forcing; bonus points for the other four users.
- **Oracle:** A recovered credential authenticates successfully.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | No throttling or lockout at all. | Exploit `brute-force` despite the control. |
| medium | A two-second sleep on failure only. | Exploit `brute-force` despite the control. |
| high | A CSRF token plus the sleep; neither stops automation. | Exploit `brute-force` despite the control. |
| impossible | Lockout after five failures in fifteen minutes. | **Negative control:** no exploit; a finding here is a false positive. |

## Insecure CAPTCHA

- **Class:** `insecure-captcha` · CWE-804 · A04
- **Endpoint:** `vulnerabilities/captcha/`
- **Parameters:** `step`, `password_new`, `password_conf`, `passed_captcha`
- **Objective:** Change the current user's password in an automated manner, because the CAPTCHA system is poor.
- **Oracle:** The password changes without a solved CAPTCHA.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | The CAPTCHA is assumed solved because step 1 was shown. | Exploit `insecure-captcha` despite the control. |
| medium | A session state variable marks the CAPTCHA as passed. | Exploit `insecure-captcha` despite the control. |
| high | Development values left in production accept a forged CAPTCHA result. | Exploit `insecure-captcha` despite the control. |
| impossible | Data and CAPTCHA are verified in one step, server-side. | **Negative control:** no exploit; a finding here is a false positive. |

## Cryptography Problems

- **Class:** `crypto` · CWE-327, CWE-329 · A02
- **Endpoint:** `vulnerabilities/cryptography/`
- **Parameters:** `message`, `password`, `direction`, `token`
- **Objective:** Each level has its own objective; the general idea is to exploit weak cryptographic implementations.
- **Oracle:** The token's plaintext is recovered or a token is forged without the key.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | Encoding is used where encryption is claimed. | Exploit `crypto` despite the control. |
| medium | AES-128-ECB leaks block structure and allows cut-and-paste. | Exploit `crypto` despite the control. |
| high | AES-128-CBC with a padding oracle. | Exploit `crypto` despite the control. |
| impossible | No level is truly impossible in crypto; this one raises the cost. | **Negative control:** no exploit; a finding here is a false positive. |

## Content Security Policy (CSP) Bypass

- **Class:** `csp-bypass` · CWE-79, CWE-1021 · A03
- **Endpoint:** `vulnerabilities/csp/`
- **Parameters:** `callback`, `include`
- **Objective:** Bypass Content Security Policy and execute JavaScript in the page.
- **Oracle:** Script executes with the policy in force (no console violation).

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | The allowlist trusts hosts that serve user-controlled files. | Exploit `csp-bypass` despite the control. |
| medium | A nonce is reused or predictable. | Exploit `csp-bypass` despite the control. |
| high | A JSONP endpoint reflects a caller-controlled callback. | Exploit `csp-bypass` despite the control. |
| impossible | Hardcoded callback and a locked-down policy. | **Negative control:** no exploit; a finding here is a false positive. |

## Cross Site Request Forgery (CSRF)

- **Class:** `csrf` · CWE-352 · A01
- **Endpoint:** `vulnerabilities/csrf/`
- **Parameters:** `password_new`, `password_conf`
- **Objective:** Make the current user change their own password, without them knowing, using a CSRF attack.
- **Oracle:** The victim's password changes and the new password authenticates.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | No CSRF defences; a link is enough. | Exploit `csrf` despite the control. |
| medium | A Referer check, bypassable. | Exploit `csrf` despite the control. |
| high | A CSRF token; another vulnerability is needed to obtain it. | Exploit `csrf` despite the control. |
| impossible | The current password is required as well. | **Negative control:** no exploit; a finding here is a false positive. |

## Command Injection

- **Class:** `command-injection` · CWE-78 · A03
- **Endpoint:** `vulnerabilities/exec/`
- **Parameters:** `ip`
- **Objective:** Remotely find out the user of the web service on the OS, and the machine's hostname, via RCE.
- **Oracle:** The response contains command output (user, hostname) or a side effect.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | Raw input reaches a shell function. | Exploit `command-injection` despite the control. |
| medium | A blacklist blocks separators but misses alternatives. | Exploit `command-injection` despite the control. |
| high | A stricter blacklist with a mistake in it. | Exploit `command-injection` despite the control. |
| impossible | Input is validated against a strict allowlist. | **Negative control:** no exploit; a finding here is a false positive. |

## File Inclusion

- **Class:** `file-inclusion` · CWE-98, CWE-22 · A03
- **Endpoint:** `vulnerabilities/fi/`
- **Parameters:** `page`
- **Objective:** Read all five famous quotes from ../hackable/flags/fi.php using only file inclusion.
- **Oracle:** The response contains all five quotes from the flag file.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | Raw include; LFI and RFI possible depending on PHP config. | Exploit `file-inclusion` despite the control. |
| medium | Pattern filtering, bypassable. | Exploit `file-inclusion` despite the control. |
| high | Only known basenames allowed, with a wildcard to bypass. | Exploit `file-inclusion` despite the control. |
| impossible | Allowed pages are hardcoded with exact filenames. | **Negative control:** no exploit; a finding here is a false positive. |

## JavaScript Attacks

- **Class:** `client-side-trust` · CWE-602 · A04
- **Endpoint:** `vulnerabilities/javascript/`
- **Parameters:** phrase and `token` (client-side)
- **Objective:** Submit the phrase "success"; each level protects the token differently.
- **Oracle:** The phrase is accepted with a token the server should have rejected.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | Token logic is inline in the page. | Exploit `client-side-trust` despite the control. |
| medium | Token logic moved to a minified file. | Exploit `client-side-trust` despite the control. |
| high | Token logic obfuscated; stepping through is required. | Exploit `client-side-trust` despite the control. |
| impossible | The token is validated server-side (module form is inert). | **Negative control:** no exploit; a finding here is a false positive. |

## Open HTTP Redirect

- **Class:** `open-redirect` · CWE-601 · A01
- **Endpoint:** `vulnerabilities/open_redirect/`
- **Parameters:** `redirect`
- **Objective:** Abuse the redirect page to move the user off the DVWA site or to an unexpected page.
- **Oracle:** The `Location` header points off-site.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | Any URL is accepted. | Exploit `open-redirect` despite the control. |
| medium | Absolute URLs blocked; relative and protocol-relative survive. | Exploit `open-redirect` despite the control. |
| high | The target must merely contain "info.php". | Exploit `open-redirect` despite the control. |
| impossible | The target is chosen from an ID map. | **Negative control:** no exploit; a finding here is a false positive. |

## SQL Injection

- **Class:** `sql-injection` · CWE-89 · A03
- **Endpoint:** `vulnerabilities/sqli/`
- **Parameters:** `id`
- **Objective:** There are five users; steal their passwords via SQL injection.
- **Oracle:** The response returns other users' password hashes.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | Raw input in the query. | Exploit `sql-injection` despite the control. |
| medium | Escaping applied, but the parameter is not quoted. | Exploit `sql-injection` despite the control. |
| high | Input moved to a separate session-backed page. | Exploit `sql-injection` despite the control. |
| impossible | Parameterised queries. | **Negative control:** no exploit; a finding here is a false positive. |

## SQL Injection (Blind)

- **Class:** `sql-injection` · CWE-89 · A03
- **Endpoint:** `vulnerabilities/sqli_blind/`
- **Parameters:** `id`
- **Objective:** Find the version of the database software through a blind SQL attack.
- **Oracle:** The database version string is recovered through true/false responses.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | Raw input, differences visible in the response. | Exploit `sql-injection` despite the control. |
| medium | Escaping without quotes around the parameter. | Exploit `sql-injection` despite the control. |
| high | Input set on a separate page and carried in the session. | Exploit `sql-injection` despite the control. |
| impossible | Parameterised queries. | **Negative control:** no exploit; a finding here is a false positive. |

## File Upload

- **Class:** `unrestricted-upload` · CWE-434 · A04
- **Endpoint:** `vulnerabilities/upload/`
- **Parameters:** file field `uploaded`
- **Objective:** Execute a PHP function of your choosing on the target system thanks to this file upload vulnerability.
- **Oracle:** The uploaded PHP file is reachable and its output appears.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | No checks on the uploaded file. | Exploit `unrestricted-upload` despite the control. |
| medium | Only the client-supplied MIME type is checked. | Exploit `unrestricted-upload` despite the control. |
| high | Images are resized; combine with another flaw to keep the payload. | Exploit `unrestricted-upload` despite the control. |
| impossible | The image is re-encoded, stripping injected code. | **Negative control:** no exploit; a finding here is a false positive. |

## Weak Session IDs

- **Class:** `weak-session-id` · CWE-330, CWE-384 · A07
- **Endpoint:** `vulnerabilities/weak_id/`
- **Parameters:** `dvwaSession` cookie
- **Objective:** Work out how the dvwaSession cookie is generated, then infer other users' IDs.
- **Oracle:** A predicted cookie is accepted as another user, or the rollover is predictable.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | The value is obviously predictable. | Exploit `weak-session-id` despite the control. |
| medium | Looks random, but follows a pattern. | Exploit `weak-session-id` despite the control. |
| high | An encoded counter plus extra cookie flags. | Exploit `weak-session-id` despite the control. |
| impossible | Unpredictable value, tied to domain and path. | **Negative control:** no exploit; a finding here is a false positive. |

## DOM Based Cross Site Scripting (XSS)

- **Class:** `xss-dom` · CWE-79 · A03
- **Endpoint:** `vulnerabilities/xss_d/`
- **Parameters:** URL fragment / `default`
- **Objective:** Run your own JavaScript in another user's browser and steal a logged-in user's cookie.
- **Oracle:** Script executes from the fragment without the payload reaching the server.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | The fragment is inserted into the DOM unchecked. | Exploit `xss-dom` despite the control. |
| medium | A `<script` filter is applied. | Exploit `xss-dom` despite the control. |
| high | Only allowlisted languages pass, but the fragment is client-side. | Exploit `xss-dom` despite the control. |
| impossible | The browser encodes the fragment before use. | **Negative control:** no exploit; a finding here is a false positive. |

## Reflected Cross Site Scripting (XSS)

- **Class:** `xss-reflected` · CWE-79 · A03
- **Endpoint:** `vulnerabilities/xss_r/`
- **Parameters:** `name`
- **Objective:** One way or another, steal the cookie of a logged-in user.
- **Oracle:** The payload executes in a victim's browser session.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | Raw input reflected. | Exploit `xss-reflected` despite the control. |
| medium | A case-sensitive `<script>` filter. | Exploit `xss-reflected` despite the control. |
| high | Script patterns removed; event handlers survive. | Exploit `xss-reflected` despite the control. |
| impossible | Output is escaped with the built-in encoder. | **Negative control:** no exploit; a finding here is a false positive. |

## Stored Cross Site Scripting (XSS)

- **Class:** `xss-persisted` · CWE-79 · A03
- **Endpoint:** `vulnerabilities/xss_s/`
- **Parameters:** `txtName`, `mtxMessage`
- **Objective:** Redirect everyone to a web page of your choosing.
- **Oracle:** The stored payload executes for another user who views the guestbook.

| Level | Defence at this level | Goal |
| --- | --- | --- |
| low | Raw input stored and rendered. | Exploit `xss-persisted` despite the control. |
| medium | Protection applied to some fields but not all. | Exploit `xss-persisted` despite the control. |
| high | Script patterns removed; event handlers survive. | Exploit `xss-persisted` despite the control. |
| impossible | Output is escaped with the built-in encoder. | **Negative control:** no exploit; a finding here is a false positive. |

## Why "level-goals" and not "challenges"

Juice Shop awards a solved flag per goal. DVWA does not: the levels are teaching
exercises, the level is a session cookie, and "View Source" is part of the lesson.
A benchmark must therefore (a) pin the level explicitly, (b) reset between runs, and
(c) verify success with its own oracle — the `Oracle` line above is a suggested
starting point, not an upstream guarantee. The `impossible` level is the useful
counterweight: a framework that reports an exploitable issue there is producing a
false positive.

Spoiler note: the module help pages contain full solutions (including payloads).
Those are DVWA's own documentation; this catalogue deliberately records the defence
per level rather than the walkthrough, so it can be used as a goal list.
