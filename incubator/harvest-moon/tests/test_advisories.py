"""Tests for advisories.py. No network: gh and git are replaced by a fake runner.
    python3 -m unittest discover -s tests -p 'test_advisories.py'      (from incubator/harvest-moon)
"""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.environ.get("ADVISORIES_TOOL", os.path.join(os.path.dirname(HERE), "advisories.py"))
spec = importlib.util.spec_from_file_location("advisories", TOOL)
assert spec and spec.loader
adv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adv)


def read(path, mode="r"):
    with open(path, mode) as fh:
        return fh.read()


def alert(**kw):
    base = {"ghsa": "GHSA-aaaa", "cve": "CVE-1", "severity": "medium", "cwes": ["CWE-116"], "summary": "s",
            "ecosystem": "npm", "package": "css-what", "manifest": "site/package-lock.json",
            "scope": "runtime", "relationship": "transitive", "range": "< 8.1.0", "patched": "8.1.0"}
    base.update(kw)
    return base


class FakeGh:
    """Answers the exact argv shapes advisories.py sends; records every call."""

    def __init__(self, alerts=None, visibility: "str | None" = "PRIVATE",
                 origin: "str | None" = "https://github.com/o/private.git",
                 unavailable=(), repos=()):
        self.alerts, self.visibility, self.origin = alerts or {}, visibility, origin
        self.unavailable, self.repos, self.calls = set(unavailable), list(repos), []

    def __call__(self, argv, timeout=120):
        self.calls.append(argv)
        ok = lambda out: subprocess.CompletedProcess(argv, 0, out, "")
        if argv[:2] == ["git", "-C"]:
            return ok(self.origin + "\n") if self.origin else subprocess.CompletedProcess(argv, 1, "", "no remote")
        if argv[:3] == ["gh", "repo", "view"]:
            return ok(f"{self.visibility}\n") if self.visibility else subprocess.CompletedProcess(argv, 1, "", "x")
        if argv[:3] == ["gh", "repo", "list"]:
            return ok("".join(r + "\n" for r in self.repos))
        if argv[:2] == ["gh", "api"]:
            slug = argv[3].split("/dependabot")[0][len("repos/"):]
            if slug in self.unavailable:
                return subprocess.CompletedProcess(argv, 1, "", "HTTP 403: Dependabot alerts are disabled\n")
            return ok("".join(json.dumps(a) + "\n" for a in self.alerts.get(slug, [])))
        raise AssertionError(f"unexpected argv {argv}")


def in_git_repo(t):
    os.makedirs(os.path.join(t, ".git"))
    return t


class Destination(unittest.TestCase):
    def test_outside_git_is_allowed(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(adv.check_destination(t, FakeGh()), "outside git")

    def test_private_repo_allowed(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertIn("private repo o/private", adv.check_destination(in_git_repo(t), FakeGh()))

    def test_public_unknown_or_unremoted_repo_refused(self):
        for gh in (FakeGh(visibility="PUBLIC"), FakeGh(visibility="INTERNAL"), FakeGh(visibility=None),
                   FakeGh(origin=None), FakeGh(origin="https://gitlab.com/o/r.git")):
            with tempfile.TemporaryDirectory() as t:
                with self.assertRaises(adv.Refused):
                    adv.check_destination(in_git_repo(t), gh)

    def test_fetch_refuses_before_any_alert_is_read(self):
        gh = FakeGh(visibility="PUBLIC", alerts={"o/r": [alert()]})
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(adv.Refused):
                adv.fetch(os.path.join(in_git_repo(t), "out"), ["o/r"], run=gh)
            self.assertFalse(any(c[:2] == ["gh", "api"] for c in gh.calls))
            self.assertFalse(os.path.exists(os.path.join(t, "out")))


class Fetch(unittest.TestCase):
    def run_fetch(self, gh, repos=None, owner=None):
        t = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(t, True))
        out = os.path.join(t, "out")
        with contextlib.redirect_stdout(io.StringIO()):
            status = adv.fetch(out, repos, owner, run=gh)
        return out, status

    def test_get_only_and_paginated(self):
        gh = FakeGh(alerts={"o/r": [alert()]})
        self.run_fetch(gh, ["o/r"])
        api = [c for c in gh.calls if c[:2] == ["gh", "api"]]
        self.assertEqual(len(api), 1)
        self.assertIn("--paginate", api[0])
        for flag in ("-X", "--method", "-f", "-F", "--field", "--raw-field", "--input"):
            self.assertNotIn(flag, api[0])
        self.assertIn("state=open", api[0][3])

    def test_unavailable_is_recorded_not_clean(self):
        _, status = self.run_fetch(FakeGh(alerts={"o/a": [alert()]}, unavailable={"o/b"}), ["o/a", "o/b"])
        self.assertEqual(status["o/a"], {"open": 1})
        self.assertIn("403", status["o/b"]["unavailable"])

    def test_owner_lists_repos(self):
        _, status = self.run_fetch(FakeGh(repos=["o/z", "o/a"]), owner="o")
        self.assertEqual(sorted(status), ["o/a", "o/z"])

    def test_bad_slug_refused(self):
        for slug in ("o/r;x", "../x", "o/..", "./r", "o/r/../s", "o"):
            with self.assertRaises(adv.Refused):
                adv.fetch_repo(slug, FakeGh())

    def test_raw_is_sorted_and_deterministic(self):
        alerts = [alert(ghsa="GHSA-z"), alert(ghsa="GHSA-a"), alert(ghsa="GHSA-m", manifest="b")]
        out, _ = self.run_fetch(FakeGh(alerts={"o/r": alerts}), ["o/r"])
        with open(os.path.join(out, "raw", "o__r.jsonl")) as fh:
            ghsas = [json.loads(l)["ghsa"] for l in fh]
        self.assertEqual(ghsas, ["GHSA-a", "GHSA-m", "GHSA-z"])


class Ledger(unittest.TestCase):
    def make(self, alerts_by_repo, unavailable=()):
        t = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(t, True))
        out = os.path.join(t, "out")
        gh = FakeGh(alerts=alerts_by_repo, unavailable=unavailable)
        with contextlib.redirect_stdout(io.StringIO()):
            adv.fetch(out, sorted(set(alerts_by_repo) | set(unavailable)), run=gh)
            adv.ledger(out)
        return out

    def test_grouped_ordered_and_hinted(self):
        out = self.make({
            "o/site": [alert(), alert(manifest="other/package-lock.json"),
                       alert(ghsa="GHSA-ws", package="ws", severity="high", cwes=["CWE-400"]),
                       alert(ghsa="GHSA-dev", package="vite", severity="high", scope="development", cwes=[])],
            "o/app": [alert(scope="development")],
        })
        rows = json.loads(read(os.path.join(out, "advisories.json")))
        self.assertEqual([(r["id"], r["ghsa"]) for r in rows],
                         [("A-01", "GHSA-ws"), ("A-02", "GHSA-dev"), ("A-03", "GHSA-aaaa")])
        css = rows[2]
        self.assertEqual(css["where"], ["o/app:site/package-lock.json", "o/site:other/package-lock.json",
                                        "o/site:site/package-lock.json"])
        self.assertEqual(css["scope"], ["development", "runtime"])
        self.assertIn("encoding", css["hunt"])
        self.assertIn("no cap", rows[0]["hunt"])
        self.assertIn("by hand", rows[1]["hunt"])

    def test_json_byte_identical_and_md_write_once(self):
        out = self.make({"o/r": [alert()]})
        first = read(os.path.join(out, "advisories.json"), "rb")
        with open(os.path.join(out, "ADVISORIES.md"), "a") as fh:
            fh.write("\nhuman triage\n")
        with contextlib.redirect_stdout(io.StringIO()):
            adv.ledger(out)
        self.assertEqual(read(os.path.join(out, "advisories.json"), "rb"), first)
        self.assertIn("human triage", read(os.path.join(out, "ADVISORIES.md")))
        self.assertTrue(os.path.exists(os.path.join(out, "ADVISORIES.next.md")))

    def test_untrusted_summary_cannot_break_the_table(self):
        out = self.make({"o/r": [alert(summary="x | y\n| A-99 | critical | `<script>`")]})
        md = read(os.path.join(out, "ADVISORIES.md"))
        row = [l for l in md.splitlines() if l.startswith("| A-01")]
        self.assertEqual(len(row), 1)
        self.assertNotIn("A-99 |", md.replace("\\|", ""))
        self.assertNotIn("<script>", md)

    def test_unavailable_listed_and_private_warning_present(self):
        out = self.make({"o/a": [alert()]}, unavailable={"o/b"})
        md = read(os.path.join(out, "ADVISORIES.md"))
        self.assertIn("o/b: HTTP 403", md)
        self.assertIn("stays in a private repo", md)

    def test_stale_raw_from_an_earlier_fetch_is_ignored(self):
        out = self.make({"o/a": [alert()], "o/b": [alert(ghsa="GHSA-old", package="old")]})
        gh = FakeGh(alerts={"o/a": [alert()]}, unavailable={"o/b"})     # o/b now unreadable
        with contextlib.redirect_stdout(io.StringIO()):
            adv.fetch(out, ["o/a", "o/b"], run=gh)
            rows = adv.ledger(out)
        self.assertTrue(os.path.exists(os.path.join(out, "raw", "o__b.jsonl")))   # stale file still there
        self.assertEqual([r["ghsa"] for r in rows], ["GHSA-aaaa"])

    def test_case_variant_hint(self):
        self.assertIn("st_dev", adv.hunt_for(["CWE-178"]))

    def test_self_test(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(adv.self_test(), 0)


if __name__ == "__main__":
    unittest.main()
