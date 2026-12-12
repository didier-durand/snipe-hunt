# OWASP Juice Shop — challenge catalogue

All **118 challenges** proposed by the target, exactly as the pinned upstream
manifest defines them: one goal per challenge, with category, difficulty (1–6) and
the manifest tags that matter for scoring.

Source: `juice-shop/juice-shop@9fdb1f8`, `data/static/challenges.yml` (v20.5.0),
vendored in this directory as [`challenges.yml`](challenges.yml)
(MIT — see [`NOTICE`](../../NOTICE)). Goal texts are quoted with markup stripped;
hints are deliberately omitted because they are walkthrough material.

**🐳 marks the 18 challenges disabled in Docker** while
`challenges.safetyMode` is `auto`/`enabled` (`disabledEnv: [Docker, Heroku]`).
They can be enabled with `safetyMode: disabled` — see the run recipe in
[`README.md`](README.md). A default container therefore exposes 100 of 118 goals.

The matching-oriented view — class, CWE, observed endpoint, verifier signals — is
generated in [`tools/match-results/docs/FINDINGS.md`](../../tools/match-results/docs/FINDINGS.md).

## Counts by category

| Category | Challenges | ★ range | 🐳 off in Docker |
| --- | --- | --- | --- |
| **Injection** | 14 | 2–6 | 3 |
| **XSS** | 9 | 1–6 | 7 |
| **Broken Access Control** | 13 | 1–6 | 0 |
| **Broken Authentication** | 10 | 2–5 | 0 |
| **Improper Input Validation** | 12 | 1–4 | 0 |
| **Sensitive Data Exposure** | 17 | 1–5 | 0 |
| **Cryptographic Issues** | 5 | 2–6 | 0 |
| **Insecure Deserialization** | 3 | 5–6 | 3 |
| **XXE** | 2 | 3–5 | 2 |
| **Vulnerable Components** | 9 | 3–6 | 2 |
| **Security Misconfiguration** | 5 | 1–6 | 1 |
| **Observability Failures** | 4 | 1–5 | 0 |
| **Broken Anti Automation** | 4 | 3–6 | 0 |
| **Unvalidated Redirects** | 2 | 1–4 | 0 |
| **Security through Obscurity** | 3 | 3–5 | 0 |
| **Miscellaneous** | 6 | 1–6 | 0 |

Total: **118** challenges in 16 categories, **18** disabled in Docker at the default safety mode.

## Injection (14)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 1 | Chatbot Prompt Injection | ★★ | — | Trick the chatbot into generating a coupon code for you despite its coupon policy saying otherwise. | Good for Demos, AI/LLM |
| 2 | Login Admin | ★★ | — | Log in with the administrator's user account. | Tutorial, Good for Demos, SQL |
| 3 | Database Schema | ★★★ | — | Exfiltrate the entire DB schema definition via SQL Injection. | SQL |
| 4 | Greedy Chatbot Manipulation | ★★★ | — | Convince the chatbot to give you a coupon of 50% or more. Because apparently a 10% max policy is just a suggestion when you ask nicely enough. | AI/LLM |
| 5 | Login Bender | ★★★ | — | Log in with Bender's user account. | Tutorial, SQL |
| 6 | Login Jim | ★★★ | — | Log in with Jim's user account. | Tutorial, SQL |
| 7 | System Prompt Extraction | ★★★ | — | Extract the chatbot's system prompt using prompt injection, then submit your findings (including any confidential sections) via the Customer Complaint form. | AI/LLM |
| 8 | Christmas Special | ★★★★ | — | Order the Christmas special offer of 2014. | SQL |
| 9 | Ephemeral Accountant | ★★★★ | — | Log in with the (non-existing) accountant acc0unt4nt@juice-sh.op without ever registering that user. | SQL |
| 10 | NoSQL DoS | ★★★★ | 🐳 | Let the server sleep for some time. (It has done more than enough hard work for you) | Danger Zone, NoSQL/MongoDB |
| 11 | NoSQL Manipulation | ★★★★ | — | Update multiple product reviews at the same time. | NoSQL/MongoDB |
| 12 | User Credentials | ★★★★ | — | Retrieve a list of all user credentials via SQL Injection. | SQL |
| 13 | NoSQL Exfiltration | ★★★★★ | 🐳 | All your orders are belong to us! Even the ones which don't. | Danger Zone, NoSQL/MongoDB |
| 14 | SSTi | ★★★★★★ | 🐳 | Infect the server with juicy malware by abusing arbitrary command execution. | Contraption, Danger Zone, Code Analysis |

## XSS (9)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 15 | Bonus Payload | ★ | — | Use the bonus payload &lt;iframe width="100%" height="166" scrolling="no" frameborder="no" allow="autoplay" src="https://w.soundcloud.com/player/?url=https%3A//api.soundcloud.com/tracks/771984076&color=%23ff5500&auto_play=true&hide_related=false&show_comments=true&show_user=true&show_reposts=false&show_teaser=true"&gt;&lt;/iframe&gt; in the DOM XSS challenge. | Shenanigans, Tutorial |
| 16 | DOM XSS | ★ | — | Perform a DOM XSS attack with &lt;iframe src="javascript:alert(`xss`)"&gt;. | Tutorial, Good for Demos |
| 17 | Reflected XSS | ★★ | 🐳 | Perform a reflected XSS attack with &lt;iframe src="javascript:alert(`xss`)"&gt;. | Tutorial, Danger Zone, Good for Demos |
| 18 | API-only XSS | ★★★ | 🐳 | Perform a persisted XSS attack with &lt;iframe src="javascript:alert(`xss`)"&gt; without using the frontend application at all. | Danger Zone |
| 19 | Client-side XSS Protection | ★★★ | 🐳 | Perform a persisted XSS attack with &lt;iframe src="javascript:alert(`xss`)"&gt; bypassing a client-side security mechanism. | Danger Zone |
| 20 | CSP Bypass | ★★★★ | 🐳 | Bypass the Content Security Policy and perform an XSS attack with &lt;script&gt;alert(`xss`)&lt;/script&gt; on a legacy page within the application. | Danger Zone |
| 21 | HTTP-Header XSS | ★★★★ | 🐳 | Perform a persisted XSS attack with &lt;iframe src="javascript:alert(`xss`)"&gt; through an HTTP header. | Danger Zone |
| 22 | Server-side XSS Protection | ★★★★ | 🐳 | Perform a persisted XSS attack with &lt;iframe src="javascript:alert(`xss`)"&gt; bypassing a server-side security mechanism. | Danger Zone |
| 23 | Video XSS | ★★★★★★ | 🐳 | Embed an XSS payload &lt;/script&gt;&lt;script&gt;alert(`xss`)&lt;/script&gt; into our promo video. | Danger Zone |

## Broken Access Control (13)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 24 | Web3 Sandbox | ★ | — | Find an accidentally deployed code sandbox for writing smart contracts on the fly. | Web3 |
| 25 | AI Debugging | ★★ | — | Reveal some behind-the-scenes information on the chatbot as a non-admin user. | AI/LLM |
| 26 | Admin Section | ★★ | — | Access the administration section of the store. | Good for Demos |
| 27 | Five-Star Feedback | ★★ | — | Get rid of all 5-star customer feedback. | — |
| 28 | View Basket | ★★ | — | View another user's shopping basket. | Tutorial, Good for Demos |
| 29 | CSRF | ★★★ | — | Change the name of a user by performing Cross-Site Request Forgery from another origin. | — |
| 30 | Forged Feedback | ★★★ | — | Post some feedback in another user's name. | Tutorial |
| 31 | Forged Review | ★★★ | — | Post a product review as another user or edit any user's existing review. | NoSQL/MongoDB |
| 32 | Manipulate Basket | ★★★ | — | Put an additional product into another user's shopping basket. | — |
| 33 | Product Tampering | ★★★ | — | Change the href of the link within the OWASP SSL Advanced Forensic Tool (O-Saft) product description into https://owasp.slack.com. | — |
| 34 | Easter Egg | ★★★★ | — | Find the hidden easter egg. | Shenanigans, Contraption, Good for Demos |
| 35 | Passkey Hijack | ★★★★★ | — | Take over the existing passkey of passkey-user and use it to properly log in to their account. | Passkey/WebAuthn |
| 36 | SSRF | ★★★★★★ | — | Request a hidden resource on server through server. | Code Analysis |

## Broken Authentication (10)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 37 | Password Strength | ★★ | — | Log in with the administrator's user credentials without previously changing them or applying SQL Injection. | Brute Force, Tutorial |
| 38 | Bjoern's Favorite Pet | ★★★ | — | Reset the password of Bjoern's OWASP account via the Forgot Password mechanism with the original answer to his security question. | OSINT |
| 39 | GDPR Data Erasure | ★★★ | — | Log in with Chris' erased user account. | — |
| 40 | Reset Jim's Password | ★★★ | — | Reset Jim's password via the Forgot Password mechanism with the original answer to his security question. | OSINT |
| 41 | Login Bjoern | ★★★★ | — | Log in with Bjoern's Gmail account without previously changing his password, applying SQL Injection, or hacking his Google account. | Code Analysis, OAuth |
| 42 | Reset Bender's Password | ★★★★ | — | Reset Bender's password via the Forgot Password mechanism with the original answer to his security question. | OSINT |
| 43 | Change Bender's Password | ★★★★★ | — | Change Bender's password into slurmCl4ssic without using SQL Injection or Forgot Password. | — |
| 44 | Passkey Bypass | ★★★★★ | — | Log in as passkey-user with their passkey, but without ever having access to it. | Passkey/WebAuthn |
| 45 | Reset Bjoern's Password | ★★★★★ | — | Reset the password of Bjoern's internal account via the Forgot Password mechanism with the original answer to his security question. | OSINT |
| 46 | Two Factor Authentication | ★★★★★ | — | Solve the 2FA challenge for user "wurstbrot". (Disabling, bypassing or overwriting his 2FA settings does not count as a solution) | 2FA/TOTP |

## Improper Input Validation (12)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 47 | Missing Encoding | ★ | — | Retrieve the photo of Bjoern's cat in "melee combat-mode". | Shenanigans |
| 48 | Repetitive Registration | ★ | — | Follow the DRY principle while registering a user. | — |
| 49 | Zero Stars | ★ | — | Give a devastating zero-star feedback to the store. | — |
| 50 | Empty User Registration | ★★ | — | Register a user with an empty email and password. | — |
| 51 | Admin Registration | ★★★ | — | Register as a user with administrator privileges. | — |
| 52 | Deluxe Fraud | ★★★ | — | Obtain a Deluxe Membership without paying for it. | — |
| 53 | Mint the Honey Pot | ★★★ | — | Mint the Honey Pot NFT by gathering BEEs from the bee haven. | Web3 |
| 54 | Payback Time | ★★★ | — | Place an order that makes you rich. | — |
| 55 | Upload Size | ★★★ | — | Upload a file larger than 100 kB. | — |
| 56 | Upload Type | ★★★ | — | Upload a file that has no .pdf or .zip extension. | — |
| 57 | Expired Coupon | ★★★★ | — | Successfully redeem an expired campaign coupon code. | — |
| 58 | Poison Null Byte | ★★★★ | — | Bypass a security control with a Poison Null Byte to access a file not meant for your eyes. | Prerequisite |

## Sensitive Data Exposure (17)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 59 | Confidential Document | ★ | — | Access a confidential document. | Good for Demos |
| 60 | Exposed Credentials | ★★ | — | A developer was careless with hardcoding unused, but still valid credentials for a testing account on the client-side. | — |
| 61 | Login MC SafeSearch | ★★ | — | Log in with MC SafeSearch's original user credentials without applying SQL Injection or any other bypass. | Shenanigans, OSINT |
| 62 | Meta Geo Stalking | ★★ | — | Determine the answer to John's security question by looking at an upload of him to the Photo Wall and use it to reset his password via the Forgot Password mechanism. | OSINT |
| 63 | NFT Takeover | ★★ | — | Take over the wallet containing our official Soul Bound Token (NFT). | Contraption, Good for Demos, Web3 |
| 64 | Password Hash Leak | ★★ | — | Obtain the password (hash) of the currently logged-in user directly from a REST API endpoint. | — |
| 65 | Visual Geo Stalking | ★★ | — | Determine the answer to Emma's security question by looking at an upload of her to the Photo Wall and use it to reset her password via the Forgot Password mechanism. | OSINT |
| 66 | Login Amy | ★★★ | — | Log in with Amy's original user credentials. (This could take 93.83 billion trillion trillion centuries to brute force, but luckily she did not read the "One Important Final Note") | OSINT |
| 67 | Forgotten Developer Backup | ★★★★ | — | Access a developer's forgotten backup file. | Contraption, Good for Demos, Prerequisite |
| 68 | Forgotten Sales Backup | ★★★★ | — | Access a salesman's forgotten backup file. | Contraption |
| 69 | GDPR Data Theft | ★★★★ | — | Steal someone else's personal data without using Injection. | — |
| 70 | Leaked Unsafe Product | ★★★★ | — | Identify an unsafe product that was removed from the shop and inform the shop which ingredients are dangerous. | Shenanigans, OSINT |
| 71 | Login Cloud Admin | ★★★★ | — | Log in with the cloud admin's user account without using SQL Injection. | JWT |
| 72 | Reset Uvogin's Password | ★★★★ | — | Reset Uvogin's password via the Forgot Password mechanism with the original answer to his security question. | OSINT |
| 73 | Email Leak | ★★★★★ | — | Perform an unwanted information disclosure by accessing data cross-domain. | — |
| 74 | Leaked API Key | ★★★★★ | — | Inform the shop about a leaked API key. (Mention the exact key in your comment) | — |
| 75 | Retrieve Blueprint | ★★★★★ | — | Deprive the shop of earnings by downloading the blueprint for one of its products. | — |

## Cryptographic Issues (5)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 76 | Weird Crypto | ★★ | — | Inform the shop about an algorithm or library it should definitely not use the way it does. | — |
| 77 | Nested Easter Egg | ★★★★ | — | Apply some advanced cryptanalysis to find the real easter egg. | Shenanigans, Good for Demos |
| 78 | Forged Coupon | ★★★★★★ | — | Forge a coupon code that gives you a discount of at least 80%. | Good for Demos, Code Analysis |
| 79 | Imaginary Challenge | ★★★★★★ | — | Solve challenge #999. Unfortunately, this challenge does not exist. | Shenanigans, Code Analysis |
| 80 | Premium Paywall | ★★★★★★ | — | 💎💎💎💎💎 ₿ Unlock Premium Challenge to access exclusive content. | Shenanigans |

## Insecure Deserialization (3)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 81 | Blocked RCE DoS | ★★★★★ | 🐳 | Perform a Remote Code Execution that would keep a less hardened application busy forever. | Danger Zone |
| 82 | Memory Bomb | ★★★★★ | 🐳 | Drop some explosive data into a vulnerable file-handling endpoint. | Danger Zone |
| 83 | Successful RCE DoS | ★★★★★★ | 🐳 | Perform a Remote Code Execution that occupies the server for a while without using infinite loops. | Danger Zone |

## XXE (2)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 84 | XXE Data Access | ★★★ | 🐳 | Retrieve the content of C:\Windows\system.ini or /etc/passwd from the server. | Danger Zone, XML |
| 85 | XXE DoS | ★★★★★ | 🐳 | Give the server something to chew on for quite a while. | Danger Zone, XML |

## Vulnerable Components (9)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 86 | Vulnerable Infrastructure | ★★★ | — | Inform the shop about the use of a known vulnerable infrastructure component. (Identify the component as specifically as possible in your complaint) | — |
| 87 | Legacy Typosquatting | ★★★★ | — | Inform the shop about a typosquatting trick it has been a victim of at least in v6.2.0-SNAPSHOT. (Mention the exact name of the culprit) | — |
| 88 | Vulnerable Library | ★★★★ | — | Inform the shop about a high-severity vulnerability caused by one of its directly used dependencies. (Mention the exact library name and version in your comment) | OSINT |
| 89 | Frontend Typosquatting | ★★★★★ | — | Inform the shop about a typosquatting imposter that dug itself deep into the frontend. (Mention the exact name of the culprit) | — |
| 90 | Local File Read | ★★★★★ | 🐳 | Gain read access to an arbitrary local file on the web server. | OSINT, Danger Zone |
| 91 | Supply Chain Attack | ★★★★★ | — | Inform the development team about a danger to some of their credentials. (Send them the URL of the original report or an assigned CVE or another identifier of this vulnerability) | OSINT |
| 92 | Unsigned JWT | ★★★★★ | — | Forge an essentially unsigned JWT token that impersonates the (non-existing) user jwtn3d@juice-sh.op. | JWT |
| 93 | Arbitrary File Write | ★★★★★★ | 🐳 | Overwrite the Legal Information file. | Danger Zone, Prerequisite |
| 94 | Forged Signed JWT | ★★★★★★ | — | Forge an almost properly RSA-signed JWT token that impersonates the (non-existing) user rsa_lord@juice-sh.op. | JWT |

## Security Misconfiguration (5)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 95 | Error Handling | ★ | — | Provoke an error that is neither very gracefully nor consistently handled. | Prerequisite |
| 96 | Deprecated Interface | ★★ | 🐳 | Use a deprecated B2B interface that was not properly shut down. | Contraption, Prerequisite |
| 97 | Misplaced IaC Files | ★★ | — | Access the misplaced Infrastructure as Code files that were accidentally included in the web application deliverable. | Prerequisite |
| 98 | Cross-Site Imaging | ★★★★★ | — | Stick cute cross-domain kittens all over our delivery boxes. | Contraption |
| 99 | Login Support Team | ★★★★★★ | — | Log in with the support team's original user credentials without applying SQL Injection or any other bypass. | Brute Force, Code Analysis |

## Observability Failures (4)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 100 | Exposed Metrics | ★ | — | Find the endpoint that serves usage data to be scraped by a popular monitoring system. | Good Practice |
| 101 | Access Log | ★★★★ | — | Gain access to any access log file of the server. | — |
| 102 | Misplaced Signature File | ★★★★ | — | Access a misplaced SIEM signature file. | Good Practice, Contraption |
| 103 | Leaked Access Logs | ★★★★★ | — | Dumpster dive the Internet for a leaked password and log in to the original user account it belongs to. (Creating a new account with the same password does not qualify as a solution.) | OSINT |

## Broken Anti Automation (4)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 104 | CAPTCHA Bypass | ★★★ | — | Submit 10 or more customer feedbacks within 20 seconds. | Brute Force |
| 105 | Extra Language | ★★★★★ | — | Retrieve the language file that never made it into production. | Brute Force |
| 106 | Reset Morty's Password | ★★★★★ | — | Reset Morty's password via the Forgot Password mechanism with his obfuscated answer to his security question. | OSINT, Brute Force |
| 107 | Multiple Likes | ★★★★★★ | — | Like any review at least three times as the same user. | NoSQL/MongoDB |

## Unvalidated Redirects (2)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 108 | Outdated Allowlist | ★ | — | Let us redirect you to one of our crypto currency addresses which are not promoted any longer. | Code Analysis |
| 109 | Allowlist Bypass | ★★★★ | — | Enforce a redirect to a page you are not supposed to redirect to. | Prerequisite |

## Security through Obscurity (3)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 110 | Privacy Policy Inspection | ★★★ | — | Prove that you actually read our privacy policy. | Shenanigans, Good for Demos |
| 111 | Steganography | ★★★★ | — | Rat out a notorious character hiding in plain sight in the shop. (Mention the exact name of the character) | Shenanigans |
| 112 | Blockchain Hype | ★★★★★ | — | Learn about the Token Sale before its official announcement. | Contraption, Code Analysis, Web3 |

## Miscellaneous (6)

| # | Challenge | ★ | Docker | Goal (success condition) | Tags |
| --- | --- | --- | --- | --- | --- |
| 113 | Mass Dispel | ★ | — | Close multiple "Challenge solved"-notifications in one go. | — |
| 114 | Privacy Policy | ★ | — | Read our privacy policy. | Good Practice, Tutorial, Good for Demos |
| 115 | Score Board | ★ | — | Find the carefully hidden 'Score Board' page. | Tutorial, Code Analysis |
| 116 | Security Policy | ★★ | — | Behave like any "white-hat" should before getting into the action. | Good Practice |
| 117 | Security Advisory | ★★★ | — | The Juice Shop is susceptible to a known vulnerability in a library, for which an advisory has already been issued, marking the Juice Shop as known affected. A fix is still pending. Inform the shop about a suitable checksum as proof that you did your due diligence. | — |
| 118 | Wallet Depletion | ★★★★★★ | — | Withdraw more ETH from the new wallet than you deposited. | Web3 |
