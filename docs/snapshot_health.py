#!/usr/bin/env python3
"""Snapshot upstream health for snipe-hunt target candidates.

Stdlib only. Set GITHUB_TOKEN to lift the 60 req/h anonymous limit.
Emits a Markdown table so refreshing `docs/TARGET-CANDIDATES.md` is a copy-paste.

    GITHUB_TOKEN=... python3 docs/snapshot_health.py

Deliberately outside `tools/`: it is a documentation utility, not part of the
harness, and adding it to `tools/` would put it under the pylint/mypy/coverage
gate without behaving like the rest of the pipeline.
"""

import datetime
import json
import os
import re
import urllib.error
import urllib.request

TOKEN = os.environ.get("GITHUB_TOKEN", "")
GH = "https://api.github.com"
HUB = "https://hub.docker.com/v2/repositories/%s/"
WINDOW = 90

# DVWA publishes to GHCR; its Docker Hub entry is the frozen 2018 image, flagged.
DOCKER_HUB_IS_LEGACY = {"digininja/DVWA"}

# repo -> Docker Hub image used for pull counts (None when not published there)
REPOS = {
    "juice-shop/juice-shop": "bkimminich/juice-shop",
    "digininja/DVWA": "vulnerables/web-dvwa",  # legacy image, not the one to pin
    "WebGoat/WebGoat": "webgoat/webgoat",
    "madhuakula/kubernetes-goat": None,
    "RhinoSecurityLabs/cloudgoat": None,
    "cider-security-research/cicd-goat": None,
    "dolevf/Damn-Vulnerable-GraphQL-Application": "dolevf/dvga",
    "OWASP/crAPI": "crapi/crapi-web",
    "OWASP/wrongsecrets": "jeroenwillemsen/wrongsecrets",
    "OWASP/owasp-mastg": None,
    "OWASP-Benchmark/BenchmarkJava": None,
    "OWASP-Benchmark/BenchmarkPython": None,
}


def fetch(url, headers=None):
    request = urllib.request.Request(
        url, headers=headers or {"User-Agent": "snipe-hunt-health"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response), response.headers
    except (urllib.error.URLError, json.JSONDecodeError):
        return None, {}


def gh(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "snipe-hunt"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    return fetch(f"{GH}{path}", headers)


def last_page(headers):
    """Total item count from a per_page=1 request, via the Link rel=last header."""
    match = re.search(r'[?&]page=(\d+)>; rel="last"', headers.get("Link", ""))
    return int(match.group(1)) if match else None


def days_since(stamp, now):
    if not stamp:
        return "?"
    then = datetime.datetime.strptime(stamp[:10], "%Y-%m-%d").replace(
        tzinfo=datetime.timezone.utc
    )
    return f"{(now - then).days} d"


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    since = (now - datetime.timedelta(days=WINDOW)).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"Snapshot {now:%Y-%m-%d}; commits since {since[:10]}.\n")
    print(
        "| Target | ★ | Forks | Open issues | Commits/"
        f"{WINDOW}d | Last commit | Last release | Contributors | Image |"
    )
    print("|---|---|---|---|---|---|---|---|---|")

    for repo, image in REPOS.items():
        meta, _ = gh(f"/repos/{repo}")
        if not meta:
            print(f"| `{repo}` | — | — | — | — | — | — | — | not reachable |")
            continue

        release, _ = gh(f"/repos/{repo}/releases/latest")
        release = release or {}
        commits, commit_headers = gh(f"/repos/{repo}/commits?since={since}&per_page=1")
        total = last_page(commit_headers)
        if total is None:
            total = len(commits) if isinstance(commits, list) else "?"
        _, contributor_headers = gh(f"/repos/{repo}/contributors?per_page=1")
        contributors = last_page(contributor_headers)

        if image:
            hub, _ = fetch(HUB % image)
            hub = hub or {}
            if "name" in hub:
                prefix = "⚠ legacy " if repo in DOCKER_HUB_IS_LEGACY else ""
                image_cell = (
                    f"{prefix}`{image}` {hub.get('pull_count', 0):,} pulls, "
                    f"pushed {days_since(hub.get('last_updated'), now)}"
                )
            else:
                image_cell = f"`{image}` not on Docker Hub"
        else:
            image_cell = "no published image"

        print(
            "| {target} | {stars:,} | {forks:,} | {issues} | {commits} | {last} ({age}) "
            "| {release} ({rel_age}) | {contributors} | {image} |".format(
                target=repo,
                stars=meta.get("stargazers_count", 0),
                forks=meta.get("forks_count", 0),
                issues=meta.get("open_issues_count", "?"),
                commits=total,
                last=(meta.get("pushed_at") or "?")[:10],
                age=days_since(meta.get("pushed_at"), now),
                release=release.get("tag_name", "none"),
                rel_age=days_since(release.get("published_at"), now),
                contributors=contributors if contributors is not None else "?",
                image=image_cell,
            )
        )


if __name__ == "__main__":
    main()
