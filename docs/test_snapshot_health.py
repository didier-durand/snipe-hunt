#!/usr/bin/env python3
"""Tests for docs/snapshot_health.py — no network, stdlib unittest only.

    python3 docs/test_snapshot_health.py

Regressions guarded here, all observed while preparing the first snapshot:

* a one-page list endpoint has no `Link` header, so discarding the body reported
  `?` for every single-item list (BenchmarkPython's lone contributor);
* a release with no `published_at` rendered `none (?)` instead of `none`;
* a repository with no Docker Hub image rendered a literal `None`.
"""

import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import snapshot_health as sh  # noqa: E402  pylint: disable=wrong-import-position

NOW = datetime.datetime(2026, 12, 13, 12, 0, tzinfo=datetime.timezone.utc)
PAGED = {"Link": '<https://api.github.com/x?page=1>; rel="next", <https://api.github.com/x?page=84>; rel="last"'}
SINGLE_PAGE = {}


class TestLastPage(unittest.TestCase):
    def test_reads_rel_last(self):
        self.assertEqual(sh.last_page(PAGED), 84)

    def test_absent_header_is_none(self):
        self.assertIsNone(sh.last_page(SINGLE_PAGE))


class TestCountOf(unittest.TestCase):
    def test_uses_pagination_total(self):
        self.assertEqual(sh.count_of([{"a": 1}], PAGED), 84)

    def test_falls_back_to_body_length(self):
        # The BenchmarkPython regression: one contributor, no Link header.
        self.assertEqual(sh.count_of([{"login": "commjoen"}], SINGLE_PAGE), 1)

    def test_empty_single_page_is_zero(self):
        self.assertEqual(sh.count_of([], SINGLE_PAGE), 0)

    def test_error_or_non_list_is_unknown(self):
        self.assertEqual(sh.count_of(None, SINGLE_PAGE), "?")


class TestDaysSince(unittest.TestCase):
    def test_counts_days(self):
        self.assertEqual(sh.days_since("2026-12-08T09:00:00Z", NOW), 5)

    def test_missing_date_is_none_not_crash(self):
        self.assertIsNone(sh.days_since(None, NOW))
        self.assertIsNone(sh.days_since("", NOW))


class TestFormatRelease(unittest.TestCase):
    def test_tag_with_age(self):
        release = {"tag_name": "v20.5.0", "published_at": "2026-11-28T00:00:00Z"}
        self.assertEqual(sh.format_release(release, NOW), "v20.5.0 (15 d)")

    def test_no_release_at_all(self):
        self.assertEqual(sh.format_release({}, NOW), "none")

    def test_release_without_published_at_has_no_dangling_age(self):
        # The `none (?)` regression.
        self.assertEqual(sh.format_release({"tag_name": "1.2beta"}, NOW), "1.2beta")

    def test_release_with_null_published_at(self):
        self.assertEqual(
            sh.format_release({"tag_name": "1.2beta", "published_at": None}, NOW),
            "1.2beta",
        )


class TestFormatCommit(unittest.TestCase):
    def test_date_and_age(self):
        self.assertEqual(
            sh.format_commit("2026-12-11T10:00:00Z", NOW), "2026-12-11 (2 d)"
        )


class TestFormatImage(unittest.TestCase):
    def test_no_published_image_is_named_not_none(self):
        # The literal `None` regression.
        self.assertEqual(sh.format_image("x/y", None, {}, NOW), "no published image")

    def test_missing_on_hub(self):
        self.assertEqual(
            sh.format_image("x/y", "x/y", {}, NOW), "`x/y` not on Docker Hub"
        )

    def test_pull_count_and_age(self):
        hub = {"name": "juice-shop", "pull_count": 88525837, "last_updated": "2026-12-08T00:00:00Z"}
        self.assertEqual(
            sh.format_image("juice-shop/juice-shop", "bkimminich/juice-shop", hub, NOW),
            "`bkimminich/juice-shop` 88,525,837 pulls, pushed 5 d",
        )

    def test_legacy_image_is_flagged(self):
        hub = {"name": "web-dvwa", "pull_count": 10551970, "last_updated": "2018-10-12T00:00:00Z"}
        rendered = sh.format_image("digininja/DVWA", "vulnerables/web-dvwa", hub, NOW)
        self.assertTrue(rendered.startswith("⚠ legacy "), rendered)

    def test_non_legacy_repo_is_not_flagged(self):
        hub = {"name": "dvga", "pull_count": 1, "last_updated": "2025-05-24T00:00:00Z"}
        self.assertFalse(
            sh.format_image("dolevf/Damn-Vulnerable-GraphQL-Application", "dolevf/dvga", hub, NOW).startswith("⚠")
        )


class TestRenderRow(unittest.TestCase):
    META = {
        "stargazers_count": 14758,
        "forks_count": 21395,
        "open_issues_count": 14,
        "pushed_at": "2026-12-08T00:00:00Z",
    }

    def test_row_shape_and_cells(self):
        row = sh.render_row(
            "juice-shop/juice-shop",
            self.META,
            {"tag_name": "v20.5.0", "published_at": "2026-11-28T00:00:00Z"},
            468,
            150,
            "bkimminich/juice-shop",
            {"name": "x", "pull_count": 10, "last_updated": "2026-12-08T00:00:00Z"},
            NOW,
        )
        self.assertEqual(row.count("|"), 10, row)  # 9 columns
        self.assertIn("14,758", row)
        self.assertIn("v20.5.0 (15 d)", row)
        self.assertIn("bkimminich/juice-shop", row)

    def test_missing_release_does_not_break_row(self):
        row = sh.render_row(
            "OWASP-Benchmark/BenchmarkPython",
            self.META,
            {},
            0,
            1,
            None,
            {},
            NOW,
        )
        self.assertIn("| none |", row)
        self.assertIn("no published image", row)


class TestRenderTable(unittest.TestCase):
    def test_header_names_the_sum_issue_count(self):
        table = sh.render_table(["| a | b |"], NOW)
        # open_issues_count includes pull requests; the column must say so.
        self.assertIn("Open issues+PRs", table)
        self.assertIn("Snapshot 2026-12-13", table)


if __name__ == "__main__":
    unittest.main(verbosity=2)
