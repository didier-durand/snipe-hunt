#!/usr/bin/env python3
"""Snapshot upstream health for snipe-hunt target candidates.

Stdlib only. Set GITHUB_TOKEN to lift the 60 req/h anonymous limit.
Emits a Markdown table so refreshing `docs/TARGET-CANDIDATES.md` is a copy-paste.

    GITHUB_TOKEN=... python3 docs/snapshot_health.py

Deliberately outside `tools/`: it is a documentation utility, not part of the
harness, and adding it to `tools/` would put it under the pylint/mypy/coverage
gate without behaving like the rest of the pipeline. It carries its own tests:

    python3 docs/test_snapshot_health.py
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


def count_of(body, headers):
    """Item total for a list endpoint.

    GitHub only emits a Link header when the response is paginated, so a single
    page has to be counted directly — discarding the body here reported `?` for
    every one-page list (BenchmarkPython's single contributor, for instance).
    """
    total = last_page(headers)
    if total is not None:
        return total
    return len(body) if isinstance(body, list) else "?"


def days_since(stamp, now):
    if not stamp:
        return None
    then = datetime.datetime.strptime(stamp[:10], "%Y-%m-%d").replace(
        tzinfo=datetime.timezone.utc
    )
    return (now - then).days


def format_release(release, now):
    """`tag (Nd)` — or a bare tag when the release carries no publication date."""
    tag = release.get("tag_name")
    if not tag:
        return "none"
    age = days_since(release.get("published_at"), now)
    return tag if age is None else f"{tag} ({age} d)"


def format_commit(pushed_at, now):
    age = days_since(pushed_at, now)
    day = (pushed_at or "?")[:10]
    return day if age is None else f"{day} ({age} d)"


def format_image(repo, image_name, hub, now):
    if not image_name:
        return "no published image"
    prefix = "⚠ legacy " if repo in DOCKER_HUB_IS_LEGACY else ""
    if "name" not in hub:
        return f"{prefix}`{image_name}` not on Docker Hub"
    age = days_since(hub.get("last_updated"), now)
    pushed = "" if age is None else f", pushed {age} d"
    return f"{prefix}`{image_name}` {hub.get('pull_count', 0):,} pulls{pushed}"


def render_row(repo, meta, release, commits, contributors, image_name, hub, now):
    image = hub if hub else {}
    return (
        "| {repo} | {stars:,} | {forks:,} | {issues} | {commits} | {commit} "
        "| {release} | {contributors} | {image} |"
    ).format(
        repo=repo,
        stars=meta.get("stargazers_count", 0),
        forks=meta.get("forks_count", 0),
        issues=meta.get("open_issues_count", "?"),
        commits=commits,
        commit=format_commit(meta.get("pushed_at"), now),
        release=format_release(release or {}, now),
        contributors=contributors,
        image=format_image(repo, image_name, image, now),
    )


def render_table(rows, now):
    header = (
        f"| Target | ★ | Forks | Open issues+PRs | Commits/{WINDOW}d "
        "| Last commit | Last release | Contributors | Docker Hub image |"
        "\n|---|---|---|---|---|---|---|---|---|"
    )
    return f"Snapshot {now:%Y-%m-%d}.\n\n{header}\n" + "\n".join(rows)


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    since = (now - datetime.timedelta(days=WINDOW)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []

    for repo, image in REPOS.items():
        meta, _ = gh(f"/repos/{repo}")
        if not meta:
            rows.append(
                f"| {repo} | — | — | — | — | — | — | — | not reachable |"
            )
            continue

        release, _ = gh(f"/repos/{repo}/releases/latest")
        commits_body, commit_headers = gh(
            f"/repos/{repo}/commits?since={since}&per_page=1"
        )
        contributor_body, contributor_headers = gh(
            f"/repos/{repo}/contributors?per_page=1"
        )
        hub = {}
        if image:
            hub, _ = fetch(HUB % image)

        rows.append(
            render_row(
                repo,
                meta,
                release,
                count_of(commits_body, commit_headers),
                count_of(contributor_body, contributor_headers),
                image,
                hub,
                now,
            )
        )

    print(render_table(rows, now))


if __name__ == "__main__":
    main()
