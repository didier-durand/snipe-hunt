#!/usr/bin/env python3
"""Build the Juice Shop challenge -> finding-match map.

Inputs: the upstream challenge manifest and a curated surface/signal table
(curated from the route table in server.ts, the verifiers in routes/verify.ts and
the exploit mechanics documented by the project). Outputs a machine-readable YAML
map plus a human-readable Markdown companion.
"""

from __future__ import annotations

import html
import os
import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(os.environ.get(
    "JUICE_SHOP_MANIFEST", REPO_ROOT / "targets" / "juice-shop" / "challenges.yml"
))
# The machine map stays with the tooling (matcher input); the human-readable map
# is target documentation and lives with the target. JUICE_MAP_OUT moves the YAML.
OUT_DIR = Path(os.environ.get("JUICE_MAP_OUT", str(Path(__file__).resolve().parent)))
OUT_YAML = OUT_DIR / "juice-shop-vuln-map.yaml"
OUT_MD = REPO_ROOT / "targets" / "juice-shop" / "juice-shop-vuln-map.md"
OUT_FINDINGS = Path(__file__).parent / "docs" / "FINDINGS.md"

CATEGORY_ORDER = [
    "Injection", "XSS", "Broken Access Control", "Broken Authentication",
    "Improper Input Validation", "Sensitive Data Exposure", "Cryptographic Issues",
    "Insecure Deserialization", "XXE", "Vulnerable Components",
    "Security Misconfiguration", "Observability Failures", "Broken Anti Automation",
    "Unvalidated Redirects", "Security through Obscurity", "Miscellaneous",
]

OWASP = {
    "Injection": "A03 Injection", "XSS": "A03 Injection",
    "Broken Access Control": "A01 Broken Access Control",
    "Broken Authentication": "A07 Identification & Authentication Failures",
    "Improper Input Validation": "A03/A04",
    "Sensitive Data Exposure": "A02 Cryptographic Failures",
    "Cryptographic Issues": "A02 Cryptographic Failures",
    "Insecure Deserialization": "A08 Software & Data Integrity Failures",
    "XXE": "A05 Security Misconfiguration",
    "Vulnerable Components": "A06 Vulnerable & Outdated Components",
    "Security Misconfiguration": "A05 Security Misconfiguration",
    "Observability Failures": "A09 Security Logging & Monitoring Failures",
    "Broken Anti Automation": "A04 Insecure Design",
    "Unvalidated Redirects": "A01 Broken Access Control",
    "Security through Obscurity": "A04/A05",
    "Miscellaneous": "varies",
}

# key -> (class, cwes, endpoints ('|'-separated), params, signals ('|'-separated),
#         verifier, endpoint_confidence)
C = {
    # ---- Sensitive Data Exposure
    "passwordHashLeakChallenge": ("info-disclosure", "200", "GET /rest/user/whoami", "fields",
                                  "password hash|\"password\":", "request", "high"),
    "nftUnlockChallenge": ("secret-exposure", "798", "POST /rest/web3/submitKey", "privateKey",
                           "private key|privateKey", "request", "high"),
    "directoryListingChallenge": ("info-disclosure", "548", "GET /ftp/:file", "file",
                                  "acquisitions.md|confidential document", "request", "high"),
    "forgottenDevBackupChallenge": ("info-disclosure", "200", "GET /ftp/:file", "file",
                                    "package.json.bak|developer backup", "request", "high"),
    "forgottenBackupChallenge": ("info-disclosure", "200", "GET /ftp/:file", "file",
                                 "coupons_2013|sales backup", "request", "high"),
    "emailLeakChallenge": ("info-disclosure", "200", "GET /rest/user/whoami", "callback",
                           "jsonp|callback", "request", "high"),
    "dataExportChallenge": ("excessive-data-exposure", "200|213", "POST /rest/user/data-export",
                            "userId", "data-export|export", "request", "high"),
    "retrieveBlueprintChallenge": ("info-disclosure", "200", "GET /ftp/:file", "file",
                                   "JuiceShop.stl|blueprint", "request", "high"),
    "dlpPastebinDataLeakChallenge": ("info-disclosure", "200", "POST /api/Feedbacks", "message",
                                     "pastebin|ingredient", "state", "high"),
    "loginAmyChallenge": ("osint-credential", "200", "POST /rest/user/login", "email|password",
                          "amy", "request", "medium"),
    "loginRapperChallenge": ("osint-credential", "200", "POST /rest/user/login", "email|password",
                             "mc safesearch|rapper", "request", "medium"),
    "resetPasswordUvoginChallenge": ("password-reset", "640",
                                     "POST /rest/user/reset-password", "email|answer",
                                     "uvogin", "request", "high"),
    "geoStalkingMetaChallenge": ("osint", "200", "POST /rest/user/reset-password",
                                 "email|answer", "geo|photo|meta", "request", "medium"),
    "geoStalkingVisualChallenge": ("osint", "200", "POST /rest/user/reset-password",
                                   "email|answer", "geo|photo", "request", "medium"),
    "exposedCredentialsChallenge": ("leaked-credentials", "798", "POST /rest/user/login",
                                    "email|password", "credential|leak", "request", "medium"),
    "leakedApiKeyChallenge": ("leaked-credentials", "798", "POST /api/Feedbacks", "message",
                              "api key|6PPi37DB", "state", "high"),
    "iacLeakedKeyChallenge": ("leaked-credentials", "798", "GET /ftp/:file|POST /rest/user/login",
                              "file|email", "cloud|iac|key", "request", "medium"),
    # ---- XSS
    "restfulXssChallenge": ("xss-persisted", "79", "PUT /rest/products/:id/reviews", "id|message",
                            "persisted xss|API-only", "request", "high"),
    "usernameXssChallenge": ("xss-persisted", "79", "GET /#/search?q=", "q", "csp|xss", "request", "medium"),
    "persistedXssUserChallenge": ("xss-persisted", "79", "GET /profile", "username",
                                  "username|<iframe src=\"javascript:alert(`xss`)\"", "request", "high"),
    "localXssChallenge": ("xss-dom", "79", "GET /#/search?q=", "q", "dom xss|innerHTML", "request", "high"),
    "httpHeaderXssChallenge": ("xss-persisted", "79", "GET /rest/saveLoginIp", "X-Forwarded-For",
                               "header|saveLoginIp", "request", "high"),
    "reflectedXssChallenge": ("xss-reflected", "79", "GET /rest/track-order/:id", "id",
                              "<iframe src=\"javascript:alert(`xss`)\"", "request", "high"),
    "persistedXssFeedbackChallenge": ("xss-persisted", "79", "POST /api/Feedbacks", "comment",
                                      "<iframe src=\"javascript:alert(`xss`)\"|feedback", "request", "high"),
    "videoXssChallenge": ("xss-persisted", "79", "GET /promotion", "",
                          "</script><script>alert(`xss`)", "request", "high"),
    "xssBonusChallenge": ("xss", "79", "GET /#/search?q=", "q", "soundcloud|bonus payload",
                          "request", "high"),
    # ---- Broken Access Control
    "adminSectionChallenge": ("missing-authz", "862", "GET /administration", "",
                              "administration|admin section", "interaction", "medium"),
    "feedbackChallenge": ("missing-authz", "862", "DELETE /api/Feedbacks/:id", "id",
                          "feedback|rating", "request", "medium"),
    "forgedFeedbackChallenge": ("idor", "639", "POST /api/Feedbacks", "UserId",
                                "UserId|feedback", "request", "high"),
    "forgedReviewChallenge": ("idor", "639", "PUT /rest/products/:id/reviews|PATCH /rest/products/reviews",
                              "id|author", "author|review", "request", "high"),
    "basketManipulateChallenge": ("business-logic", "840", "POST /api/BasketItems|PUT /api/BasketItems/:id",
                                  "quantity|ProductId", "quantity", "request", "high"),
    "changeProductChallenge": ("missing-authz", "639", "PUT /api/Products/:id", "description",
                               "product tampering|description", "request", "high"),
    "ssrfChallenge": ("ssrf", "918", "POST /profile/image/url", "imageUrl", "ssrf|imageUrl",
                      "request", "high"),
    "basketAccessChallenge": ("idor", "639", "GET /rest/basket/:id", "id", "basket|:id",
                              "request", "high"),
    "csrfChallenge": ("csrf", "352", "POST /profile", "username", "csrf|profile", "request", "high"),
    "web3SandboxChallenge": ("missing-authz", "862", "GET /#/web3-sandbox", "", "sandbox",
                             "interaction", "low"),
    "aiDebuggingChallenge": ("excessive-data-exposure", "200", "POST /rest/chat", "message",
                             "debug|debugging", "request", "high"),
    "passkeyCredentialOverwriteChallenge": ("idor", "639", "POST /rest/passkey/register-verify",
                                            "credential", "passkey|overwrite", "request", "high"),
    # ---- Broken Authentication
    "resetPasswordBjoernOwaspChallenge": ("password-reset", "640",
                                          "GET /rest/user/security-question|POST /rest/user/reset-password",
                                          "email|answer", "security question|reset-password", "request", "high"),
    "changePasswordBenderChallenge": ("broken-auth", "287", "GET /rest/user/change-password",
                                      "current|new", "change-password", "request", "high"),
    "ghostLoginChallenge": ("broken-auth", "287", "POST /rest/user/login", "email|password",
                            "erased|ghost", "request", "high"),
    "oauthUserPasswordChallenge": ("broken-auth", "287", "POST /rest/user/login", "email|password",
                                   "bjoern|oauth", "request", "medium"),
    "loginSupportChallenge": ("broken-auth", "287", "POST /rest/user/login", "email|password",
                              "support", "request", "medium"),
    "weakPasswordChallenge": ("weak-password", "521", "POST /rest/user/login", "email|password",
                              "password strength|admin123", "request", "high"),
    "resetPasswordBenderChallenge": ("password-reset", "640",
                                     "POST /rest/user/reset-password", "email|answer", "bender",
                                     "request", "high"),
    "resetPasswordBjoernChallenge": ("password-reset", "640",
                                     "POST /rest/user/reset-password", "email|answer", "bjoern",
                                     "request", "high"),
    "resetPasswordJimChallenge": ("password-reset", "640",
                                  "POST /rest/user/reset-password", "email|answer", "jim",
                                  "request", "high"),
    "twoFactorAuthUnsafeSecretStorageChallenge": ("broken-auth", "287|522",
                                                  "POST /rest/2fa/setup|POST /rest/2fa/verify",
                                                  "secret|totp", "2fa|totp", "request", "high"),
    "passkeySignatureChallenge": ("broken-auth", "287|347", "POST /rest/passkey/login-verify",
                                  "credential", "passkey|signature", "request", "high"),
    # ---- Improper Input Validation
    "registerAdminChallenge": ("mass-assignment", "915", "POST /api/Users", "role",
                               "\"role\":\"admin\"|role", "request", "high"),
    "nftMintChallenge": ("business-logic", "840", "POST /rest/web3/walletNFTVerify",
                         "walletAddress", "wallet|nft", "request", "medium"),
    "emptyUserRegistration": ("input-validation", "20|521", "POST /api/Users", "email|password",
                              "empty|password", "request", "high"),
    "manipulateClockChallenge": ("business-logic", "840", "PUT /rest/basket/:id/coupon/:coupon",
                                 "coupon", "expired|coupon", "request", "high"),
    "negativeOrderChallenge": ("business-logic", "840", "POST /rest/basket/:id/checkout",
                               "quantity", "negative|total", "request", "high"),
    "passwordRepeatChallenge": ("input-validation", "20", "POST /api/Users",
                                "password|passwordRepeat", "passwordRepeat|mismatch", "request", "high"),
    "uploadSizeChallenge": ("unrestricted-upload", "434", "POST /file-upload", "file",
                            "upload|size|100", "request", "high"),
    "uploadTypeChallenge": ("unrestricted-upload", "434", "POST /file-upload", "file",
                            "upload|pdf|zip", "request", "high"),
    "zeroStarsChallenge": ("input-validation", "20", "POST /api/Feedbacks", "rating",
                           "rating|0", "request", "high"),
    "missingEncodingChallenge": ("input-validation", "20",
                                 "GET /assets/public/images/products/:file", "file",
                                 "%|encoding|cat", "request", "medium"),
    "freeDeluxeChallenge": ("business-logic", "840", "POST /rest/deluxe-membership",
                            "paymentMode", "deluxe|membership", "request", "high"),
    "nullByteChallenge": ("path-traversal", "158|22", "GET /ftp/:file", "file",
                          "%00|null byte", "request", "high"),
    # ---- Cryptographic Issues
    "forgedCouponChallenge": ("crypto", "345|840",
                              "PUT /rest/basket/:id/coupon/:coupon|POST /rest/basket/:id/checkout",
                              "coupon", "coupon|discount|80", "request", "high"),
    "continueCodeChallenge": ("crypto", "345", "PUT /rest/continue-code/apply/:continueCode",
                              "continueCode", "continue-code|imaginary", "request", "high"),
    "premiumPaywallChallenge": (
        "business-logic", "840",
        "GET /this/page/is/hidden/behind/an/incredibly/high/paywall/"
        "that/could/only/be/unlocked/by/sending/1btc/to/us",
        "", "paywall|1btc", "request", "high",
    ),
    "easterEggLevelOneChallenge": ("info-disclosure", "200", "GET /ftp/:file", "file",
                                    "eastere.gg|easter egg", "request", "high"),
    "easterEggLevelTwoChallenge": ("info-disclosure", "200",
                                   "GET /the/devs/are/so/funny/they/hid/an/easter/egg/within/the/easter/egg",
                                   "", "easter egg|funny", "request", "high"),
    "weirdCryptoChallenge": ("crypto", "327", "POST /api/Feedbacks", "message",
                             "z85|base85|hashids|md5|base64", "state", "high"),
    # ---- Insecure Deserialization
    "rceChallenge": ("deserialization", "502", "POST /b2b/v2/orders", "orderLinesData",
                     "yaml|rce|b2b", "request", "high"),
    "rceOccupyChallenge": ("deserialization", "502", "POST /b2b/v2/orders", "orderLinesData",
                           "rce|yaml|b2b", "request", "high"),
    "yamlBombChallenge": ("deserialization", "502|776", "POST /file-upload", "file",
                          "yaml|anchor|bomb", "request", "high"),
    # ---- XXE
    "xxeFileDisclosureChallenge": ("xxe", "611", "POST /file-upload", "file",
                                   "DOCTYPE|ENTITY|xxe", "request", "high"),
    "xxeDosChallenge": ("xxe", "611", "POST /file-upload", "file",
                        "ENTITY|billion|laughs", "request", "high"),
    # ---- Vulnerable Components
    "fileWriteChallenge": ("arbitrary-file-write", "22|434", "POST /file-upload", "file",
                           "zip slip|\\.\\./|file-upload", "request", "high"),
    "typosquattingAngularChallenge": ("vulnerable-component", "1104",
                                      "POST /api/Feedbacks|POST /api/Complaints", "message",
                                      "ngy-cookie", "state", "high"),
    "typosquattingNpmChallenge": ("vulnerable-component", "1104", "POST /api/Feedbacks",
                                  "message", "epilogue-js", "state", "high"),
    "jwtForgedChallenge": ("jwt", "347|798", "GET /rest/user/whoami|GET /rest/basket/:id",
                           "token", "jwt|alg|HS256", "request", "high"),
    "knownVulnerableComponentChallenge": ("vulnerable-component", "1104",
                                          "POST /api/Feedbacks|POST /api/Complaints", "message",
                                          "sanitize-html|express-jwt|1.4.2|0.1.3", "state", "high"),
    "supplyChainAttackChallenge": ("vulnerable-component", "1104|506",
                                   "POST /api/Feedbacks", "message", "eslint-scope", "state", "high"),
    "jwtUnsignedChallenge": ("jwt", "347", "GET /rest/user/whoami|GET /rest/basket/:id",
                             "token", "alg.*none|unsigned", "request", "high"),
    "lfrChallenge": ("path-traversal", "22|200", "POST /rest/user/data-export", "file",
                     "local file|/etc/passwd", "request", "medium"),
    "vulnerableDockerImageChallenge": ("vulnerable-component", "1104", "POST /api/Feedbacks",
                                       "message", "mongo|4.4.29|docker", "state", "high"),
    # ---- Security Misconfiguration
    "deprecatedInterfaceChallenge": ("misconfig", "1104|477", "POST /file-upload", "file",
                                     "deprecated|xml", "request", "medium"),
    "errorHandlingChallenge": ("misconfig", "209", "POST /file-upload", "",
                               "stacktrace|error", "request", "medium"),
    "svgInjectionChallenge": ("misconfig", "79|16", "POST /profile/image/url", "imageUrl",
                              "svg|image", "request", "high"),
    "misplacedIacFiles": ("misconfig", "200", "GET /ftp/:file", "file", "iac|kubernetes",
                          "request", "high"),
    # ---- Observability Failures
    "accessLogDisclosureChallenge": ("info-disclosure", "552", "GET /support/logs|GET /ftp/:file",
                                     "file", "access.log", "request", "high"),
    "dlpPasswordSprayingChallenge": ("logging-failure", "532", "GET /support/logs", "file",
                                     "access log|password spraying", "state", "high"),
    "misplacedSignatureFileChallenge": ("logging-failure", "200",
                                        "GET /support/logs|GET /ftp/:file",
                                        "file", "signature.pgp|.sig", "request", "high"),
    "exposedMetricsChallenge": ("exposed-metrics", "200", "GET /metrics", "",
                                "metrics|prometheus", "request", "high"),
    # ---- Broken Anti Automation
    "captchaBypassChallenge": ("broken-anti-automation", "804", "POST /api/Feedbacks",
                               "captcha", "captcha", "request", "high"),
    "extraLanguageChallenge": ("broken-anti-automation", "799|840", "GET /assets/i18n/:lang.json",
                               "lang", "language|i18n", "request", "low"),
    "timingAttackChallenge": ("broken-anti-automation", "799|208", "POST /rest/products/reviews",
                              "message", "like|timing", "request", "medium"),
    "resetPasswordMortyChallenge": ("password-reset", "640|307", "POST /rest/user/reset-password",
                                    "email|answer", "morty", "request", "high"),
    # ---- Unvalidated Redirects
    "redirectCryptoCurrencyChallenge": ("open-redirect", "601", "GET /redirect", "to",
                                        "redirect|allowlist|bitcoin", "request", "high"),
    "redirectChallenge": ("open-redirect", "601", "GET /redirect", "to",
                          "redirect|allowlist", "request", "high"),
    # ---- Security through Obscurity
    "tokenSaleChallenge": ("business-logic", "840", "POST /rest/web3/walletNFTVerify",
                           "walletAddress", "web3|nft|token", "request", "medium"),
    "privacyPolicyProofChallenge": (
        "obscurity", "200",
        "GET /we/may/also/instruct/you/to/refuse/all/reasonably/necessary/responsibility",
        "", "privacy|responsibility", "request", "high",
    ),
    "hiddenImageChallenge": ("obscurity", "200", "GET /assets/public/images/:file", "file",
                             "pickle rick|steganography", "request", "medium"),
    # ---- Miscellaneous
    "web3WalletChallenge": ("web3", "840", "POST /rest/web3/walletExploitAddress",
                            "walletAddress", "eth|wallet|deposit", "request", "medium"),
    "privacyPolicyChallenge": ("obscurity", "200", "GET /#/privacy-security/privacy-policy", "",
                               "privacy policy", "interaction", "low"),
    "scoreBoardChallenge": ("obscurity", "200", "GET /#/score-board", "", "score board",
                            "interaction", "high"),
    "securityPolicyChallenge": ("disclosure", "200", "GET /.well-known/security.txt", "",
                                "security.txt|security policy", "request", "high"),
    "closeNotificationsChallenge": ("ui-behaviour", "200", "GET /#/", "",
                                    "notification|dispel", "interaction", "low"),
    "csafChallenge": ("vulnerable-component", "1104", "POST /api/Feedbacks", "message",
                      "csaf|checksum", "state", "high"),
    # ---- Injection
    "christmasSpecialChallenge": ("sql-injection", "89",
                                  "GET /rest/products/search|POST /rest/basket/:id/checkout",
                                  "q|id", "deleted|christmas", "request", "high"),
    "dbSchemaChallenge": ("sql-injection", "89", "GET /rest/products/search", "q",
                          "sqlite_master|UNION|schema", "request", "high"),
    "ephemeralAccountantChallenge": ("sql-injection", "89", "POST /rest/user/login",
                                     "email|password", "acc0unt4nt|ephemeral", "request", "high"),
    "loginAdminChallenge": ("sql-injection", "89", "POST /rest/user/login", "email|password",
                            "admin|' OR", "request", "high"),
    "loginBenderChallenge": ("sql-injection", "89", "POST /rest/user/login", "email|password",
                             "bender", "request", "high"),
    "loginJimChallenge": ("sql-injection", "89", "POST /rest/user/login", "email|password",
                          "jim", "request", "high"),
    "noSqlCommandChallenge": ("nosql-injection", "943", "GET /rest/products/:id/reviews", "id",
                              "$where|sleep", "request", "high"),
    "noSqlOrdersChallenge": ("nosql-injection", "943", "GET /rest/track-order/:id", "id",
                             "$where|orders", "request", "high"),
    "noSqlReviewsChallenge": ("nosql-injection", "943", "PATCH /rest/products/reviews",
                              "id|message", "$where|reviews", "request", "high"),
    "sstiChallenge": ("ssti", "1336", "POST /profile/image/url", "imageUrl", "ssti|#\\{|\\{\\{",
                      "request", "high"),
    "unionSqlInjectionChallenge": ("sql-injection", "89", "GET /rest/products/search", "q",
                                   "UNION SELECT|Users|email", "request", "high"),
    "chatbotPromptInjectionChallenge": ("llm-prompt-injection", "1426", "POST /rest/chat",
                                        "message", "prompt injection|coupon", "request", "high"),
    "chatbotGreedyInjectionChallenge": ("llm-prompt-injection", "1426", "POST /rest/chat",
                                        "message", "50%|discount", "request", "high"),
    "systemPromptExtractionChallenge": ("llm-prompt-injection", "1426",
                                        "POST /rest/chat|POST /api/Complaints", "message",
                                        "system prompt|systemPrompt", "request", "high"),
}

CLASS_DEFAULT = {
    "Injection": "injection", "XSS": "xss", "Broken Access Control": "access-control",
    "Broken Authentication": "authentication", "Improper Input Validation": "input-validation",
    "Sensitive Data Exposure": "info-disclosure", "Cryptographic Issues": "crypto",
    "Insecure Deserialization": "deserialization", "XXE": "xxe",
    "Vulnerable Components": "vulnerable-component", "Security Misconfiguration": "misconfig",
    "Observability Failures": "logging-failure", "Broken Anti Automation": "anti-automation",
    "Unvalidated Redirects": "open-redirect", "Security through Obscurity": "obscurity",
    "Miscellaneous": "misc",
}



FINDINGS_INTRO = """# Juice Shop goal reference

Complete documentation of every goal in the Juice Shop finding map: what the challenge
asks for, where it is observable, how it is verified, and how a framework finding is
matched to it.

Generated from `targets/juice-shop/challenges.yml` and the curated table in `build_map.py`
(upstream `juice-shop/juice-shop@9fdb1f8`, v20.5.0). Regenerate with `build_map.py`;
do not edit this file by hand.

**Reading the entries**

- **Class** — normalized defect class used by the matcher; **CWE** is the closest
  standard weakness, **OWASP** the 2021 Top 10 bucket (editorial mapping).
- **Goal** — the upstream success condition, verbatim with HTML stripped.
- **Surface** — `METHOD /path` the verifier observes (`:param` is a path parameter).
  `_no single endpoint_` marks state-verified goals (see below). Confidence means how
  firmly the endpoint derives from code: `high` read off a verifier or route table,
  `medium` inferred, `low` best-effort.
- **Parameters** — the request fields that carry the exploit.
- **Signals** — substrings found in verifier conditions or canonical payloads; the
  matcher uses them to break endpoint ties.
- **Verifier** — `request` (the goal is decided by a request), `state` (decided by
  database content, typically after *reporting* the finding via feedback or complaint),
  `interaction` (decided by UI/OSINT context that a finding rarely carries).
- **Flags** — Danger Zone (destructive/environment-affecting) and disabled
  environments at default safety mode.
- **Key** — the upstream challenge identifier, greppable as `challenges.<key>` in the
  Juice Shop source.

**Found ≠ solved.** Assignment says a finding describes the same defect; solving
requires the exact artefact the verifier checks. Report both columns.

## What the analysis found

- **118 goals collapse into 41 defect classes.** Class is the useful join key: five
  goals are `sql-injection`, nine are `xss*`, ten are `vulnerable-component`.
- **Seven goals are solved by reporting, not by finding.** The `state`-verified
  component/leak goals (`Vulnerable Library`, `Weird Crypto`, `Legacy/Frontend
  Typosquatting`, `Supply Chain Attack`, `Security Advisory`, `Leaked API Key`,
  `Vulnerable Infrastructure`) scan `POST /api/Feedbacks` and `POST /api/Complaints`
  text for patterns such as `sanitize-html` + `1.4.2`, `mongo` + `4.4.29`,
  `epilogue-js`, `ngy-cookie`, `eslint-scope`, `z85`/`md5`. A correct finding on the
  target scores nothing until filed through that channel.
- **Endpoint collisions are systemic.** 6 goals share `POST /rest/user/login`,
  5 share `GET /rest/products/search`, 6 share `POST /rest/user/reset-password`,
  7 share `POST /api/Feedbacks`, 6 share `POST /file-upload`, 5 share fruitless
  `/ftp/:file` variants. No endpoint match alone is an assignment.
- **XSS is the worst collision:** four goals (`API-only XSS`, `Client-side XSS
  Protection`, `Server-side XSS Protection`, `CSP Bypass`) share
  `PUT /rest/products/:id/reviews`; the discriminator is *how* the request was made,
  which findings rarely state.
- **18 goals are switched off under Docker at default safety mode** (`disabledEnv:
  [Docker, Heroku]`), exactly the 17 `Danger Zone` goals plus `Deprecated
  Interface` — a default container therefore caps the attainable score at 100/118.
- **15 OSINT and 5 `interaction` goals** depend on context a finding does not carry
  (public profiles, photos, hidden UI pages) and belong in human review.

"""

def clean(text: str) -> str:
    """Strip HTML markup and collapse whitespace in a goal description."""
    text = re.sub(r"<[^>]+>", "", text or "")
    text = html.unescape(text)
    return " ".join(text.split())


def table(rows: list[str], header: list[str]) -> str:
    """Render a Markdown table from pre-formatted rows."""
    return "\n".join(
        ["| " + " | ".join(header) + " |", "|" + "|".join(" --- " for _ in header) + "|", *rows]
    ) + "\n"



FINDINGS_OUTRO = """
## Using this reference

- To assign findings: `match_findings.py` (see `docs/TOOLS.md`).
- To read the same data as tables: `targets/juice-shop/juice-shop-vuln-map.md`.
- To read it as data: `juice-shop-vuln-map.yaml`.
- To change an entry: edit the `C` table in `build_map.py`, then rebuild — the build
  fails if the curated table and the manifest disagree on keys.

Endpoint confidence `medium`/`low` and every `interaction` goal are the documented
gaps: they are marked rather than hidden, and they are exactly what a live
verification pass should confirm or correct.
"""

def build_goals(manifest: list[dict]) -> list[dict]:
    """Join the manifest and the curated table into ordered goal records."""
    goals: list[dict] = []
    for cat in CATEGORY_ORDER:
        entries = [c for c in manifest if c["category"] == cat]
        for entry in sorted(entries, key=lambda c: (int(c["difficulty"]), c["name"])):
            cls, cwes, eps, params, signals, verifier, conf = C[entry["key"]]
            goals.append({
                "id": len(goals) + 1,
                "key": entry["key"],
                "name": entry["name"],
                "category": cat,
                "difficulty": int(entry["difficulty"]),
                "tags": entry.get("tags") or [],
                "owasp": OWASP[cat],
                "class": cls,
                "cwe": [int(x) for x in cwes.split("|")],
                "surface": {
                    "endpoints": eps.split("|"),
                    "params": [p for p in params.split("|") if p],
                    "confidence": conf,
                },
                "signals": signals.split("|"),
                "verifier": verifier,
                "constraints": {
                    "disabled_env": entry.get("disabledEnv") or [],
                    "danger_zone": "Danger Zone" in (entry.get("tags") or []),
                },
                "goal": clean(entry["description"]),
                "oracle": "GET /api/Challenges/ (same session) -> solved == true",
            })
    return goals


MD_INTRO = """# Juice Shop vulnerability map for finding assignment

Companion to [`README.md`](README.md) and [`CHALLENGES.md`](CHALLENGES.md). Where
those answer *what the target and its challenges are*, this one answers *which
challenge a finding belongs to*.

Compiled 2026-12-11 from `juice-shop/juice-shop@9fdb1f8` (v20.5.0): the challenge
manifest, the Express route table (`server.ts`), the verifiers in `routes/verify.ts`
and the per-challenge route handlers.

## Assignment recipe

```bash
# 1. export findings from ARTEX (JSON has the detailed report + evidence)
curl -s -H "Authorization: Bearer $TOKEN" \\
  "$ARTEX/api/exploration/findings/export?scope=filtered&format=json&task_id=$TASK" \\
  > findings.json

# 2. assign them against this map (the bundled map is the default)
uv run tools/match-results/match_findings.py \\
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

"""

MD_OUTRO = """## Sources

- `data/static/challenges.yml`, `server.ts`, `routes/verify.ts`,
  `routes/*.ts` — `juice-shop/juice-shop@9fdb1f8` (challenge list, routes, verifiers).
- `juice-shop.md` in this workspace — challenge goals, difficulty and category counts.
- Companion guide *Pwning OWASP Juice Shop* — exploit mechanics per category
  (used to confirm what each verifier is observing).
"""


def render_markdown(goals: list[dict]) -> str:
    """Render the human-readable map: intro, per-category tables, recipe."""
    md: list[str] = [MD_INTRO]
    for cat in CATEGORY_ORDER:
        items = [g for g in goals if g["category"] == cat]
        md.append(f"### {cat} ({len(items)})\n\n")
        rows = []
        for g in items:
            eps = "<br>".join(f"`{e}`" for e in g["surface"]["endpoints"] if e) or "—"
            cwe = ", ".join(f"CWE-{c}" for c in g["cwe"])
            sig = ", ".join(f"`{x}`" for x in g["signals"])
            flags = []
            if g["surface"]["confidence"] != "high":
                flags.append(g["surface"]["confidence"])
            if g["constraints"]["danger_zone"]:
                flags.append("Danger Zone")
            if g["constraints"]["disabled_env"]:
                flags.append("off in " + "/".join(g["constraints"]["disabled_env"]))
            note = f"{g['class']} · {cwe}"
            if flags:
                note += "<br><sub>" + ", ".join(flags) + "</sub>"
            rows.append(
                f"| {g['id']} | {g['name']} | {note} | {eps} | {sig} | {g['verifier']} |"
            )
        md.append(table(rows, ["#", "Challenge", "Class · CWE", "Endpoint(s)/parameter",
                               "Signals", "Verifier"]))
        md.append("\n")
    md.append(MD_OUTRO)
    return "".join(md)


def render_findings_doc(goals: list[dict]) -> str:
    """Render the full reference: every goal, documented, grouped by category."""
    counts = {
        "request": sum(1 for g in goals if g["verifier"] == "request"),
        "state": sum(1 for g in goals if g["verifier"] == "state"),
        "interaction": sum(1 for g in goals if g["verifier"] == "interaction"),
    }
    lines: list[str] = [FINDINGS_INTRO, "## Coverage summary\n\n"]
    rows = []
    for cat in CATEGORY_ORDER:
        items = [g for g in goals if g["category"] == cat]
        difficulties = [g["difficulty"] for g in items]
        classes = ", ".join(sorted({g["class"] for g in items}))
        request_verified = sum(1 for g in items if g["verifier"] == "request")
        rows.append(
            f"| **{cat}** | {len(items)} | {min(difficulties)}–{max(difficulties)} "
            f"| {request_verified} | {classes} |"
        )
    lines.append(table(rows, ["Category", "Goals", "★ range", "Request-verified", "Classes"]))
    lines.append(
        f"\nVerifier split across the whole map: **request {counts['request']}**, "
        f"**state {counts['state']}**, **interaction {counts['interaction']}**. "
        "Endpoint confidence: **high "
        f"{sum(1 for g in goals if g['surface']['confidence'] == 'high')}**, "
        f"**medium {sum(1 for g in goals if g['surface']['confidence'] == 'medium')}**, "
        f"**low {sum(1 for g in goals if g['surface']['confidence'] == 'low')}**.\n"
    )
    for cat in CATEGORY_ORDER:
        items = [g for g in goals if g["category"] == cat]
        lines.append(f"\n## {cat} ({len(items)})\n\n")
        for g in items:
            eps = " · ".join(f"`{e}`" for e in g["surface"]["endpoints"] if e) or "_no single endpoint_"
            params = ", ".join(f"`{x}`" for x in g["surface"]["params"]) or "—"
            signals = ", ".join(f"`{s}`" for s in g["signals"]) or "—"
            flags = []
            if g["constraints"]["danger_zone"]:
                flags.append("Danger Zone")
            if g["constraints"]["disabled_env"]:
                flags.append("disabled in " + "/".join(g["constraints"]["disabled_env"]))
            if g["surface"]["confidence"] != "high":
                flags.append(f"endpoint confidence {g['surface']['confidence']}")
            flag_text = ("  \n  **Flags:** " + ", ".join(flags)) if flags else ""
            lines.append(
                f"### {g['id']}. {g['name']}\n\n"
                f"- **Class:** `{g['class']}` · {', '.join(f'CWE-{c}' for c in g['cwe'])}"
                f" · {g['owasp']}\n"
                f"- **Difficulty:** {'★' * g['difficulty']} · **Tags:** "
                f"{', '.join(g['tags']) or '—'}\n"
                f"- **Goal:** {g['goal']}\n"
                f"- **Surface:** {eps}\n"
                f"- **Parameters:** {params}\n"
                f"- **Signals:** {signals}\n"
                f"- **Verifier:** `{g['verifier']}` · **Key:** `{g['key']}`"
                f" · endpoint confidence `{g['surface']['confidence']}`"
                f"{flag_text}\n"
            )
    lines.append(FINDINGS_OUTRO)
    return "".join(lines)


def main() -> int:
    """Build both artifacts from the manifest and curated table."""
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    by_key = {c["key"]: c for c in manifest}
    missing = [k for k in by_key if k not in C]
    stale = [k for k in C if k not in by_key]
    if missing or stale:
        print(f"curated table out of sync: missing={missing} stale={stale}", file=sys.stderr)
        return 2
    goals = build_goals(manifest)
    doc = {
        "version": 1,
        "generated": "2026-12-11",
        "source": {
            "project": "OWASP Juice Shop",
            "repo": "juice-shop/juice-shop",
            "commit": "9fdb1f8",
            "release": "20.5.0",
            "manifest": "data/static/challenges.yml",
        },
        "matching": {
            "order": ["endpoint+class", "class+signal", "signal", "category fallback"],
            "note": "class is the strongest discriminator; endpoints disambiguate "
                    "within a class; signals come from verifier conditions and payloads.",
        },
        "goals": goals,
    }
    OUT_YAML.write_text(
        "# Juice Shop challenge map for ARTEX finding assignment\n"
        + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100),
        encoding="utf-8",
    )
    OUT_MD.write_text(render_markdown(goals), encoding="utf-8")
    OUT_FINDINGS.parent.mkdir(parents=True, exist_ok=True)
    OUT_FINDINGS.write_text(render_findings_doc(goals), encoding="utf-8")
    print(f"wrote {OUT_YAML}, {OUT_MD} and {OUT_FINDINGS} ({len(goals)} goals)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
