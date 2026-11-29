"""Tests for skills/ground-truth/scripts/ground_truth.py.

    python3 -m unittest discover -s scripts/tests

The squash case is built for real: commits A, B on a branch are squash-merged to
trunk, C lands on the branch afterwards. With the merged-PR record, only C is
unmerged; without it (gh unavailable) nothing may be claimed as landed, and the
report must say the lookup was unavailable rather than guess.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "ground-truth" / "scripts"))
import ground_truth as gt  # noqa: E402

GIT_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}


class Repo(unittest.TestCase):
    def setUp(self) -> None:
        self._env = dict(os.environ)
        os.environ.update(GIT_ENV)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.repo = self.root / "r"
        self.repo.mkdir()
        self.sh("init", "-q", "-b", "main")
        self.commit("base.txt", "base")
        self.sh("checkout", "-q", "-b", "feat")
        self.a = self.commit("a.txt", "A")
        self.b = self.commit("b.txt", "B")
        self.sh("checkout", "-q", "main")
        self.sh("merge", "-q", "--squash", "feat")
        self.sh("commit", "-q", "-m", "A+B (#1)")
        self.sh("checkout", "-q", "feat")
        self.c = self.commit("c.txt", "C")
        self.sh("checkout", "-q", "main")

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        self._tmp.cleanup()

    def sh(self, *args: str) -> str:
        return subprocess.run(["git", "-C", str(self.repo), *args], check=True,
                              capture_output=True, text=True).stdout.strip()

    def commit(self, name: str, msg: str) -> str:
        (self.repo / name).write_text(msg + "\n")
        self.sh("add", name)
        self.sh("commit", "-q", "-m", msg)
        return self.sh("rev-parse", "HEAD")

    def test_squash_attributed_by_pr_record(self) -> None:
        got = {c["subject"]: c["class"] for c in
               gt.classify(self.repo, "feat", "main", {self.a: 1, self.b: 1})}
        self.assertEqual(got, {"A": "landed_via_pr", "B": "landed_via_pr", "C": "unmerged"})

    def test_without_pr_lookup_nothing_is_claimed_landed(self) -> None:
        # Control: patch-id alone cannot see the squash, and the class name says so.
        got = {c["class"] for c in gt.classify(self.repo, "feat", "main", None)}
        self.assertEqual(got, {"unmerged_or_squashed"})

    def test_report_lists_ignored_files_that_exist(self) -> None:
        (self.repo / ".gitignore").write_text("*.log\n")
        (self.repo / "evidence.log").write_text("x\n")
        r = gt.repo_report(self.repo, "main", fetch=False, use_gh=False)
        self.assertIn("evidence.log", r["ignored_present"])
        self.assertEqual(r["branches_ahead_of_trunk"][0]["pr_lookup"], "unavailable")


class Recent(unittest.TestCase):
    def test_finds_gitignored_content_and_respects_age(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "inbox").mkdir()
            new = root / "inbox" / "FINDINGS.md"
            new.write_text("shell divergence audit\n")
            old = root / "old.md"
            old.write_text("shell divergence audit\n")
            past = time.time() - 40 * 86400
            os.utime(old, (past, past))
            (root / "node_modules").mkdir()
            (root / "node_modules" / "x.md").write_text("shell divergence\n")
            r = gt.recent_report([root], days=14, pattern="divergence", limit=10)
            self.assertEqual([Path(h["path"]).name for h in r["files"]], ["FINDINGS.md"])
            self.assertEqual(r["files"][0]["match"], "content")


if __name__ == "__main__":
    unittest.main()
