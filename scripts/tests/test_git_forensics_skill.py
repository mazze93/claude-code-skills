"""Run the shell blocks in skills/git-forensics/SKILL.md exactly as published.

Each guard has a mutant: remove it and the matching case must stop holding.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = (ROOT / "skills/git-forensics/SKILL.md").read_text()
BLOCKS = re.findall(r"^```bash\n(.*?)^```", SKILL, re.S | re.M)
SHELLS = [s for s in ("bash", "zsh") if shutil.which(s)]


def block(marker):
    found = [b for b in BLOCKS if marker in b]
    assert len(found) == 1, f"{marker!r} is in {len(found)} blocks"
    return found[0]


RESET = block("git reset --keep").replace("BRANCH=your-branch", "BRANCH=release")
PRESERVE = block("PRESERVED:")
COLLECT = block("remote-refs.mjs")


def without(text, line_part):
    lines = text.splitlines(keepends=True)
    kept = [l for l in lines if line_part not in l]
    assert len(lines) - len(kept) == 1, line_part
    return "".join(kept)


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = Path(tmp.name).resolve()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.pop("EVIDENCE", None)
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
        self.n = 0

    def git(self, repo, *args):
        r = subprocess.run(["git", *args], cwd=repo, env=self.env, text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def sh(self, script, cwd, shell="bash"):
        flags = ["-f"] if shell == "zsh" else ["--noprofile", "--norc"]
        return subprocess.run([shell, *flags, "-c", script], cwd=cwd, env=self.env,
                              text=True, capture_output=True)

    def commit(self, repo, name, text):
        (repo / name).write_text(text)
        self.git(repo, "add", name)
        self.git(repo, "commit", "-qm", f"{name}: {text.strip()[:20]}")
        return self.git(repo, "rev-parse", "HEAD")


class Reset(Case):
    def world(self, kind):
        """A clone on `release` whose remote was rewritten in the given way."""
        self.n += 1
        remote, repo = self.top / f"r{self.n}.git", self.top / f"w{self.n}"
        self.git(self.top, "init", "-q", "--bare", "-b", "main", str(remote))
        self.git(self.top, "init", "-q", "-b", "main", str(repo))
        self.git(repo, "remote", "add", "origin", str(remote))
        base = self.commit(repo, "base", "base\n")
        self.git(repo, "switch", "-qc", "release")
        work = self.commit(repo, "work", "work\n")
        if kind == "merge":
            self.git(repo, "switch", "-qc", "side", base)
            self.commit(repo, "side", "side\n")
            self.git(repo, "switch", "-q", "release")
            self.git(repo, "merge", "-q", "--no-ff", "--no-commit", "side")
            (repo / "resolution").write_text("only in the merge\n")
            self.git(repo, "add", "resolution")
            self.git(repo, "commit", "-qm", "merge side")
        # Build the rewritten remote branch, then return to the local one.
        self.git(repo, "switch", "-qc", "rewrite", base)
        self.commit(repo, "other", "other\n")
        self.git(repo, "cherry-pick", work)
        if kind == "merge":
            self.git(repo, "cherry-pick", "side")
        if kind == "reverted":
            self.git(repo, "revert", "--no-edit", "HEAD")
        self.git(repo, "push", "-q", "origin", "rewrite:release", "main")
        self.git(repo, "fetch", "-q", "origin")
        self.git(repo, "switch", "-q", "main" if kind == "elsewhere" else "release")
        if kind == "dirty":
            (repo / "work").write_text("edited\n")
        return repo

    def heads(self, repo):
        return self.git(repo, "rev-parse", "main", "release")

    def moved(self, kind, script=RESET, shell="bash"):
        repo = self.world(kind)
        before = self.heads(repo)
        result = self.sh(script, repo, shell)
        return before != self.heads(repo), result, repo

    def test_equivalent_rewrite_moves_and_keeps_a_backup(self):
        for shell in SHELLS:
            with self.subTest(shell):
                moved, r, repo = self.moved("equivalent", shell=shell)
                self.assertTrue(moved, r.stderr)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(self.git(repo, "rev-parse", "release"),
                                 self.git(repo, "rev-parse", "origin/release"))
                self.assertIn("backup/release-", self.git(repo, "branch", "--list", "backup/*"))

    def test_unsafe_states_stop_without_moving_anything(self):
        for shell in SHELLS:
            for kind in ("merge", "reverted", "elsewhere", "dirty"):
                with self.subTest(shell=shell, kind=kind):
                    moved, r, _ = self.moved(kind, shell=shell)
                    self.assertFalse(moved)
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn("STOP", r.stderr)

    def test_git_cherry_alone_would_have_passed(self):
        for kind in ("merge", "reverted"):
            with self.subTest(kind):
                out = self.git(self.world(kind), "cherry", "origin/release", "release")
                self.assertTrue(out)
                self.assertNotIn("+", out)

    def test_mutants(self):
        content = without(RESET, '[ "$merged" = "$want" ]')
        for kind in ("merge", "reverted"):
            self.assertTrue(self.moved(kind, content)[0], f"survived: content guard, {kind}")
        self.assertTrue(self.moved("elsewhere", without(RESET, "symbolic-ref"))[0],
                        "survived: branch guard")
        r = self.moved("dirty", without(RESET, '[ -z "$changes" ]'))[1]
        self.assertNotIn("tree is not clean", r.stderr, "survived: clean-tree guard")


class Preserve(Case):
    def repo(self):
        self.n += 1
        repo = self.top / f"p{self.n}"
        self.git(self.top, "init", "-q", "-b", "main", str(repo))
        self.commit(repo, "a", "a\n")
        # A staged entry whose blob was never written: the case this skill is about.
        self.git(repo, "update-index", "--add", "--info-only", "--cacheinfo",
                 "100644," + "b6" * 20 + ",ghost")
        (repo / "sub").mkdir()
        return repo

    def script(self, case, text=PRESERVE):
        out, n = re.subn(r"^EVIDENCE=.*$", f"EVIDENCE='{case}'", text, flags=re.M)
        self.assertEqual(n, 1)
        return out

    def test_saves_everything_from_a_fresh_shell_and_a_subdirectory(self):
        for shell in SHELLS:
            with self.subTest(shell):
                repo, case = self.repo(), self.top / f"case dir {shell}"
                r = self.sh(self.script(case), repo / "sub", shell)
                self.assertIn("PRESERVED", r.stdout, r.stderr)
                saved = case / f"forensic-index-{repo.name}"
                self.assertEqual(Path(f"{saved}.index").read_bytes(),
                                 (repo / ".git/index").read_bytes())
                text = Path(f"{saved}.txt").read_text()
                self.assertIn("ghost", text)
                self.assertIn("missing blob " + "b6" * 20, text)
                again = self.sh(self.script(case), repo, shell)
                self.assertNotIn("PRESERVED", again.stdout)
                self.assertIn("exists", again.stderr)

    def test_unset_or_unwritable_never_reports_preserved(self):
        blocked = self.top / "file"
        blocked.write_text("")
        for shell in SHELLS:
            for case in ("", blocked / "x"):
                with self.subTest(shell=shell, case=str(case)):
                    r = self.sh(self.script(case), self.repo(), shell)
                    self.assertNotEqual(r.returncode, 0)
                    self.assertNotIn("PRESERVED", r.stdout)

    def test_mutant_without_errexit_reports_a_false_success(self):
        blocked = self.top / "file"
        blocked.write_text("")
        r = self.sh(self.script(blocked / "x", without(PRESERVE, "set -eu")), self.repo())
        self.assertIn("PRESERVED", r.stdout)


class Collector(Case):
    def test_runs_only_the_named_clone_and_needs_a_case_directory(self):
        agent, victim, bin_ = self.top / "agent", self.top / "victim", self.top / "bin"
        for d in (agent, victim, bin_):
            d.mkdir()
        fake = bin_ / "node"
        fake.write_text('#!/bin/sh\necho "RAN $1 $*"\n')
        fake.chmod(0o755)
        self.env["PATH"] = f"{bin_}{os.pathsep}{self.env['PATH']}"
        full = re.sub(r"^AGENT=.*$", f"AGENT='{agent}'", COLLECT, flags=re.M)
        full = re.sub(r"^EVIDENCE=.*$", f"EVIDENCE='{self.top}/case'", full, flags=re.M)
        for shell in SHELLS:
            with self.subTest(shell):
                r = self.sh(full, victim, shell)
                self.assertEqual(r.stdout.count(f"RAN {agent}/collector/remote-refs.mjs"), 2, r.stderr)
                self.assertEqual(r.stdout.count(f"--case {self.top}/case/github"), 2)
                for name in ("AGENT", "EVIDENCE"):
                    r = self.sh(re.sub(rf"^{name}=.*\n", "", full, flags=re.M), victim, shell)
                    self.assertNotIn("RAN", r.stdout, name)


if __name__ == "__main__":
    unittest.main()
