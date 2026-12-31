"""Tests for skills/pr-triage/classify.py: age must not hide the real reason.

    python3 -m unittest discover -s scripts/tests
"""
from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "pr-triage"))
import classify as c  # noqa: E402
import fetch  # noqa: E402
import render  # noqa: E402


def kind(days: float = 0, review: str | None = None, ci: str | None = "SUCCESS",
         mergeable: str = "MERGEABLE", draft: bool = False) -> str:
    when = datetime.now(timezone.utc) - timedelta(days=days)
    pr = c.PRData(1, "t", "a", "o/r", when, when, review, ci, mergeable, draft)
    return c.classify(pr).stuck_type.value


class Classify(unittest.TestCase):
    def test_old_prs_keep_their_specific_reason(self) -> None:
        self.assertEqual(kind(30), "READY_TO_MERGE")
        self.assertEqual(kind(30, mergeable="CONFLICTING"), "BLOCKED_ON_CONFLICT")
        self.assertEqual(kind(30, ci="FAILURE"), "BLOCKED_ON_CI")
        self.assertEqual(kind(30, review="CHANGES_REQUESTED"), "BLOCKED_ON_AUTHOR")
        self.assertEqual(kind(30, review="REVIEW_REQUIRED"), "BLOCKED_ON_REVIEWER")

    def test_old_with_no_specific_reason_is_abandoned(self) -> None:
        self.assertEqual(kind(30, ci=None), "ABANDONED")
        self.assertEqual(kind(30, ci="PENDING"), "ABANDONED")

    def test_ready_needs_green_ci_and_known_mergeability_without_approval(self) -> None:
        self.assertEqual(kind(), "READY_TO_MERGE")
        self.assertEqual(kind(ci=None), "HEALTHY")
        self.assertEqual(kind(ci="PENDING"), "HEALTHY")
        self.assertEqual(kind(mergeable="UNKNOWN"), "HEALTHY")
        self.assertEqual(kind(review="REVIEW_REQUIRED"), "HEALTHY")
        self.assertEqual(kind(review="APPROVED", ci=None), "READY_TO_MERGE")

    def test_drafts_are_never_ready_or_blocked(self) -> None:
        self.assertEqual(kind(draft=True), "DRAFT")
        self.assertEqual(kind(draft=True, ci="FAILURE"), "DRAFT")
        self.assertEqual(kind(30, draft=True, ci="FAILURE"), "ABANDONED")

    def test_every_type_has_a_label(self) -> None:
        self.assertEqual(set(render.STUCK_LABEL), set(c.StuckType))

    def test_fetch_keeps_draft_state_and_normalises_empty_review(self) -> None:
        pr = fetch._parse_pr({"number": 1, "title": "t", "author": {"login": "a"},
                              "createdAt": "2026-01-01T00:00:00Z", "updatedAt": "2026-01-01T00:00:00Z",
                              "reviewDecision": "", "isDraft": True}, "o/r")
        self.assertTrue(pr.is_draft)
        self.assertIsNone(pr.review_decision)


if __name__ == "__main__":
    unittest.main()
