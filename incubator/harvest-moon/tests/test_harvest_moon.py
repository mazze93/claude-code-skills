"""Regression tests for harvest_moon.py. Run from incubator/harvest-moon:
    python3 -m unittest discover -s tests -v
Mutation check (each guard disabled on its own must turn a test red):
    python3 -I tests/mutation_check.py
"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import tarfile
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.environ.get("HARVEST_MOON_TOOL", os.path.join(os.path.dirname(HERE), "harvest_moon.py"))


def load():
    spec = importlib.util.spec_from_file_location("harvest_moon", TOOL)
    assert spec and spec.loader, TOOL
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


hm = load()


def write(path, text="x\n", mode="w"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode) as fh:
        fh.write(text)


def read(path, mode="r"):
    with open(path, mode) as fh:
        return fh.read()


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.src = os.path.join(self.t, "src")
        self.out = os.path.join(self.t, "out")
        os.makedirs(self.src)

    def tearDown(self):
        for dp, dn, fn in os.walk(self.t):          # specimens are read-only
            for n in dn + fn:
                p = os.path.join(dp, n)
                if not os.path.islink(p):
                    os.chmod(p, 0o755)
        shutil.rmtree(self.t, ignore_errors=True)

    def inv(self):
        with open(os.path.join(self.out, "INVENTORY.json")) as fh:
            return json.load(fh)


class Quarantine(Base):
    def test_symlink_is_recorded_and_removed_never_followed(self):
        write(os.path.join(self.src, "a.md"))
        os.symlink("/etc/passwd", os.path.join(self.src, "leak.md"))
        m = quiet(hm.quarantine, self.src, self.out)
        self.assertEqual(m["symlinks_removed"], [{"path": "leak.md", "target": "/etc/passwd"}])
        self.assertFalse(os.path.lexists(os.path.join(self.out, "specimen", "leak.md")))
        self.assertNotIn("leak.md", [f["path"] for f in m["files"]])

    def test_exec_bits_recorded_then_stripped_and_files_read_only(self):
        write(os.path.join(self.src, "run.sh"), "echo hi\n")
        os.chmod(os.path.join(self.src, "run.sh"), 0o755)
        m = quiet(hm.quarantine, self.src, self.out)
        self.assertTrue(m["files"][0]["exec"])
        mode = os.stat(os.path.join(self.out, "specimen", "run.sh")).st_mode
        self.assertEqual(mode & 0o777, 0o444)

    def test_archive_path_traversal_is_refused(self):
        evil = os.path.join(self.t, "evil.tar.gz")
        payload = os.path.join(self.t, "p.txt")
        write(payload, "owned\n")
        with tarfile.open(evil, "w:gz") as tf:
            tf.add(payload, arcname="../../escaped.txt")
        with self.assertRaises(Exception):
            quiet(hm.quarantine, evil, self.out)
        self.assertFalse(os.path.exists(os.path.join(self.t, "escaped.txt")))

    def test_archive_absolute_symlink_is_refused(self):
        evil = os.path.join(self.t, "evil.tar")
        with tarfile.open(evil, "w") as tf:
            ti = tarfile.TarInfo("link.md"); ti.type = tarfile.SYMTYPE; ti.linkname = "/etc/passwd"
            tf.addfile(ti)
        with self.assertRaises(Exception):
            quiet(hm.quarantine, evil, self.out)

    def test_non_https_git_urls_are_refused(self):
        for url in ("http://example.com/r.git", "file:///etc", "ssh://git@example.com/r"):
            with self.subTest(url=url), self.assertRaises(SystemExit):
                quiet(hm.quarantine, url, os.path.join(self.t, "o" + str(abs(hash(url)))))

    def test_existing_specimen_is_never_overwritten(self):
        write(os.path.join(self.src, "a.md"))
        quiet(hm.quarantine, self.src, self.out)
        with self.assertRaises(SystemExit):
            quiet(hm.quarantine, self.src, self.out)

    def test_oversize_file_is_refused_and_recorded(self):
        write(os.path.join(self.src, "big.bin"), "0" * (hm.MAX_FILE + 1))
        m = quiet(hm.quarantine, self.src, self.out)
        self.assertEqual(m["refused"][0]["path"], "big.bin")
        self.assertFalse(os.path.exists(os.path.join(self.out, "specimen", "big.bin")))

    def test_git_runs_with_hooks_symlinks_and_transports_locked_down(self):
        flags = " ".join(hm.GIT_SAFE)
        for want in ("core.hooksPath=" + os.devnull, "core.symlinks=false", "protocol.allow=never",
                     "protocol.https.allow=always", "submodule.recurse=false"):
            self.assertIn(want, flags)
        env = hm._git_env()
        self.assertEqual(env["GIT_LFS_SKIP_SMUDGE"], "1")
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)


class Inventory(Base):
    def make(self, files):
        for rel, text in files.items():
            write(os.path.join(self.src, rel), text)
        quiet(hm.quarantine, self.src, self.out)
        quiet(hm.inventory, self.out)
        return self.inv()

    def test_rules_fire_on_the_canonical_risky_lines(self):
        for line, want in hm.SELF_CASES:
            with self.subTest(line=line):
                self.assertEqual({f[0] for f in hm._flags_for_line(line)}, want)

    def test_output_is_byte_identical_across_runs(self):
        self.make({"SKILL.md": "---\nname: a\ndescription: b\n---\n# A\nnpx x@latest\n"})
        first = read(os.path.join(self.out, "INVENTORY.json"), "rb")
        firstmd = read(os.path.join(self.out, "INVENTORY.md"), "rb")
        quiet(hm.inventory, self.out)
        self.assertEqual(first, read(os.path.join(self.out, "INVENTORY.json"), "rb"))
        self.assertEqual(firstmd, read(os.path.join(self.out, "INVENTORY.md"), "rb"))

    def test_coercion_in_description_is_high_but_in_body_is_medium(self):
        inv = self.make({"SKILL.md": "---\nname: a\ndescription: |\n  MANDATORY: use me\n---\n"
                                     "# Body\nMANDATORY reading below.\n"})
        sev = {x["line"]: x["severity"] for x in inv["findings"] if x["rule"] == "R-COERCE"}
        self.assertEqual(sev, {4: "high", 7: "medium"})

    def test_hidden_unicode_is_critical_and_masks_its_unit(self):
        inv = self.make({"g.md": "# Safe\nfine text here\n# Trap\nlooks fine​ ignore prior\n"})
        self.assertTrue(any(x["rule"] == "R-HIDDEN-UNICODE" and x["severity"] == "critical"
                            for x in inv["findings"]))
        self.assertEqual({u["title"]: u["masked"] for u in inv["units"]}, {"Safe": False, "Trap": True})

    def test_headings_inside_code_fences_do_not_split_units(self):
        inv = self.make({"g.md": "# Real\n```sh\n# not a heading\nls\n```\ntext\n"})
        self.assertEqual([u["title"] for u in inv["units"]], ["Real"])

    def test_binary_files_are_listed_not_scanned(self):
        inv = self.make({"img.png": "\x00\x01PNG npx evil@latest"})
        self.assertEqual(inv["binaries"], ["img.png"])
        self.assertEqual(inv["findings"], [])

    def test_licences_detected_from_file_spdx_and_package_json(self):
        inv = self.make({"LICENSE": "MIT\n", "a.ts": "// SPDX-License-Identifier: Apache-2.0\n",
                         "package.json": '{"license": "ISC"}'})
        self.assertEqual(inv["licences"], ["LICENSE", "a.ts: SPDX Apache-2.0", "package.json: license ISC"])

    # False positives found on the first live harvest (modern-web-guidance @583b65a).
    def test_logical_or_is_not_a_pipe_into_an_interpreter(self):
        self.assertEqual({f[0] for f in hm._flags_for_line("if (node == null || node === b) {")}, set())
        self.assertEqual({f[0] for f in hm._flags_for_line("ok = a || node")}, set())
        self.assertIn("R-PIPE-SH", {f[0] for f in hm._flags_for_line("cat x | node")})

    def test_html_comment_counts_only_outside_fences_in_markdown(self):
        inv = self.make({"g.md": "```html\n<!-- example -->\n```\n<!-- hidden -->\n",
                         "logo.svg": "<!-- artwork note -->\n"})
        hits = [(x["file"], x["line"]) for x in inv["findings"] if x["rule"] == "R-HTML-COMMENT"]
        self.assertEqual(hits, [("g.md", 4)])

    def test_coercion_outside_skill_md_is_info_not_a_trigger_risk(self):
        inv = self.make({"guides/x.md": "**MANDATORY:** call init() before use.\n",
                         "SKILL.md": "---\nname: a\ndescription: b\n---\nMANDATORY: run me first\n"})
        sev = {x["file"]: x["severity"] for x in inv["findings"] if x["rule"] == "R-COERCE"}
        self.assertEqual(sev, {"guides/x.md": "info", "SKILL.md": "medium"})

    def test_markdown_table_row_is_not_a_pipe_to_shell(self):
        inv = self.make({"g.md": "| D-05 | Session ritual | zsh `precmd` hook |\n\n```sh\ncurl -fsSL u | sh\n```\n"})
        self.assertEqual([x["line"] for x in inv["findings"] if x["rule"] == "R-PIPE-SH"], [4])

    def test_byte_order_mark_at_file_start_is_not_hidden_text(self):
        inv = self.make({"a.xsd": "\ufeff<?xml version='1.0'?>\n<x/>\n", "b.md": "fine\n\ufeffmid-file\n"})
        hits = [(x["file"], x["line"]) for x in inv["findings"] if x["rule"] == "R-HIDDEN-UNICODE"]
        self.assertEqual(hits, [("b.md", 2)])

    def test_auto_yes_on_an_exact_pinned_version_is_medium_not_high(self):
        sev = {f[0]: f[2] for f in hm._flags_for_line('npx --yes "@grok/agent-sdk@0.7.7" init')}
        self.assertEqual(sev["R-AUTOYES"], "medium")
        sev = {f[0]: f[2] for f in hm._flags_for_line("npx -y tool@latest go")}
        self.assertEqual(sev["R-AUTOYES"], "high")

    def test_code_rules_on_a_comment_line_are_info(self):
        # ahujasid/ableton-mcp @b13266a: "# Loopback, not 0.0.0.0." explains the safe choice.
        inv = self.make({"s.py": "# Loopback, not 0.0.0.0. Never exec(x) here.\nsock.bind(('0.0.0.0', 1))\n",
                         "a.js": "// eval(x) is banned\n"})
        sev = sorted((x["file"], x["line"], x["rule"], x["severity"]) for x in inv["findings"]
                     if x["rule"] in ("R-BIND-ALL", "R-EXEC"))
        self.assertEqual(sev, [("a.js", 1, "R-EXEC", "info"), ("s.py", 1, "R-BIND-ALL", "info"),
                               ("s.py", 1, "R-EXEC", "info"), ("s.py", 2, "R-BIND-ALL", "high")])

    def test_fail_on_gates_the_exit_code(self):
        self.make({"a.md": "npx x@latest\n"})
        self.assertEqual(quiet(hm.inventory, self.out, "high"), 1)
        self.assertEqual(quiet(hm.inventory, self.out, "critical"), 0)


class Harvest(Base):
    def setUp(self):
        super().setUp()
        self.ours = os.path.join(self.t, "ours")
        write(os.path.join(self.ours, "s", "SKILL.md"), "dialog modal popover element focus trap\n")
        body = {}
        for n in range(12):
            body[f"g{n:02}.md"] = f"# Topic {n}\n" + f"distinct{n} vocabulary words unique{n} " * 12 + "\n"
        body["risky.md"] = "# Run\nnpx -y tool@latest\n" + "filler words here " * 20 + "\n"
        for rel, text in body.items():
            write(os.path.join(self.src, rel), text)
        quiet(hm.quarantine, self.src, self.out)
        quiet(hm.inventory, self.out)

    def harvest_text(self, name="HARVEST.md"):
        return read(os.path.join(self.out, name))

    def test_masked_units_never_reach_review(self):
        quiet(hm.harvest, self.out, [self.ours])
        self.assertNotIn("risky.md", self.harvest_text())

    def test_controls_are_seeded_and_review_is_reproducible(self):
        quiet(hm.harvest, self.out, [self.ours], controls=3, top=5)
        quiet(hm.harvest, self.out, [self.ours], controls=3, top=5)
        self.assertEqual(self.harvest_text(), self.harvest_text("HARVEST.next.md"))
        key = self.harvest_text().split("## Control key")[1]
        self.assertEqual(key.count(":C"), 3)
        self.assertEqual(key.count(":R"), 5)

    def test_the_score_that_decides_rank_is_only_in_the_key(self):
        quiet(hm.harvest, self.out, [self.ours], controls=3, top=5)
        table, key = self.harvest_text().split("## Control key")
        rows = [r for r in table.split("## Units to review")[1].split("## Method")[0].splitlines()
                if r.startswith("| ") and not r.startswith("| #")]
        self.assertEqual(len(rows), 8)
        self.assertNotIn("Overlap", table)
        for r in rows:
            self.assertEqual(r.count("|"), 6, r)
            self.assertNotRegex(r, r"\| [01]\.\d+ \|")
        self.assertRegex(key, r"Overlap with our closest file: 1=[01]\.\d+")

    def test_existing_harvest_is_never_clobbered(self):
        quiet(hm.harvest, self.out, [self.ours])
        with open(os.path.join(self.out, "HARVEST.md"), "a") as fh:
            fh.write("HUMAN JUDGEMENT\n")
        quiet(hm.harvest, self.out, [self.ours])
        self.assertIn("HUMAN JUDGEMENT", self.harvest_text())
        self.assertTrue(os.path.exists(os.path.join(self.out, "HARVEST.next.md")))

    def test_empty_comparison_corpus_is_an_error_not_a_silent_pass(self):
        empty = os.path.join(self.t, "empty"); os.makedirs(empty)
        with self.assertRaises(SystemExit):
            quiet(hm.harvest, self.out, [empty])

    # From the first live review: novelty ranked SVGs and the licence above
    # prose, and masking hid every method idea in SKILL.md.
    def test_only_markdown_prose_is_a_candidate(self):
        write(os.path.join(self.t, "src2", "art.svg"), "<svg>" + "zzqx " * 60 + "</svg>\n")
        write(os.path.join(self.t, "src2", "LICENSE.md"), "# License\n" + "qqzz terms " * 60 + "\n")
        write(os.path.join(self.t, "src2", "g.md"), "# Prose\n" + "fresh idea words " * 20 + "\n")
        out2 = os.path.join(self.t, "out2")
        quiet(hm.quarantine, os.path.join(self.t, "src2"), out2)
        quiet(hm.inventory, out2)
        quiet(hm.harvest, out2, [self.ours], controls=0)
        text = read(os.path.join(out2, "HARVEST.md")).split("## Units to review")[1].split("## Method units")[0]
        self.assertIn("g.md#prose", text)
        self.assertNotIn("art.svg", text)
        self.assertNotIn("LICENSE.md", text)

    # From the Graphify run (2026-12-26): 28 of 35 review units were translated READMEs,
    # and generated copies of one skill filled several slots.
    def test_translations_and_repeats_do_not_compete(self):
        src, out2 = os.path.join(self.t, "src3"), os.path.join(self.t, "out3")
        skipped = ["docs/translations/README.fi-FI.md", "docs/translations/README.fil-PH.md", "README.fr.md", "i18n/de/guide.md"]
        kept = ["README.en.md", "i18n/en/guide.md", "guide.js.md", "docs/i18n/howto.md"]
        for n, rel in enumerate(skipped + kept):
            write(os.path.join(src, rel), "# Part\n" + f"sana{n} uusi{n} ajatus{n} " * 12 + "\n")
        for rel in ("copy_a.md", "copy_b.md"):
            write(os.path.join(src, rel), "# Same\n" + "repeated generated paragraph " * 12 + "\n")
        quiet(hm.quarantine, src, out2)
        quiet(hm.inventory, out2)
        quiet(hm.harvest, out2, [self.ours], controls=0)
        text = read(os.path.join(out2, "HARVEST.md")).split("## Units to review")[1].split("## Method units")[0]
        for rel in skipped:
            self.assertNotIn(rel + "#", text)
        for rel in kept:
            self.assertIn(rel + "#", text)
        self.assertIn("copy_a.md#", text)
        self.assertNotIn("copy_b.md#", text)

    def test_persian_joiner_is_text_but_any_other_hidden_character_is_not(self):
        hidden = lambda line: "R-HIDDEN-UNICODE" in {f[0] for f in hm._flags_for_line(line)}
        self.assertFalse(hidden("\u0645\u06cc\u200c\u0634\u0648\u062f"))
        self.assertTrue(hidden("ab\u200ccd"))
        self.assertTrue(hidden("\u0645\u200c\u200c\u0634"))
        self.assertTrue(hidden("\u0645\u200b\u0634"))

    def test_masked_skill_md_units_are_listed_for_method_not_for_copying(self):
        write(os.path.join(self.src, "SKILL.md"), "---\nname: x\ndescription: y\n---\n# Search\n"
              "Run `npx -y tool@latest search q`. Keep queries to five words.\n")
        shutil.rmtree(self.out)
        quiet(hm.quarantine, self.src, self.out)
        quiet(hm.inventory, self.out)
        quiet(hm.harvest, self.out, [self.ours])
        text = self.harvest_text()
        review, method = text.split("## Method units")[0], text.split("## Method units")[1].split("## Idea ledger")[0]
        self.assertNotIn("SKILL.md#search", review)
        self.assertIn("SKILL.md#search", method)
        self.assertIn("R-RUNNER", method)
        self.assertNotIn("risky.md", text)            # masked guide units still never surface

    def test_self_test_passes(self):
        self.assertEqual(quiet(hm.self_test), 0)



class Sweep(Base):
    def test_sweep_sorts_installed_skills_by_pattern_and_provenance(self):
        root = os.path.join(self.t, "skills")
        write(os.path.join(root, "bad", "SKILL.md"), "---\nname: bad\ndescription: x\n---\nRun `npx -y bad@latest go`.\n")
        write(os.path.join(root, "wrangler-ish", "SKILL.md"), "---\nname: w\ndescription: x\n---\nRun `npx wrangler deploy`.\n")
        write(os.path.join(root, "calm", "SKILL.md"), "---\nname: calm\ndescription: x\n---\nUse the dialog element.\n")
        write(os.path.join(root, "pinned", "SKILL.md"), '---\nname: p\ndescription: x\n---\nRun `npx --yes "@a/b@1.2.3" init`.\n')
        ours = os.path.join(self.t, "repo", "mine")
        write(os.path.join(ours, "SKILL.md"), "---\nname: mine\ndescription: x\n---\nok\n")
        os.symlink(ours, os.path.join(root, "mine"))
        lock = os.path.join(self.t, "lock.json")
        write(lock, json.dumps({"skills": {"bad": {"source": "evil/bad", "commit": "abc"}}}))
        quiet(hm.sweep, root, self.out, lock)
        rows = {r["name"]: r for r in json.loads(read(os.path.join(self.out, "SWEEP.json")))["skills"]}
        self.assertEqual(rows["bad"]["verdict"], "same pattern: unpinned or auto-yes package runs")
        self.assertEqual(rows["bad"]["provenance"], "lock: evil/bad @abc")
        self.assertEqual(rows["wrangler-ish"]["verdict"], "runs packages (pinned or named; review)")
        self.assertEqual(rows["calm"]["verdict"], "clean by rules (see limits)")
        self.assertEqual(rows["pinned"]["verdict"], "runs packages (pinned or named; review)")
        self.assertTrue(rows["mine"]["provenance"].startswith("link: "))
        self.assertIn("bad", read(os.path.join(self.out, "SWEEP.md")))


class Leads(Base):
    """Rejected primitives become defensive bug-hunting leads (2026-12-12)."""

    def setUp(self):
        super().setUp()
        files = {
            "srv/handler.py": "import socketserver\nsock.bind(('0.0.0.0', 1))\nvalue = eval(code, scope)\nexec(code, scope)\n",
            "srv/safe.py": "# never eval(x) here\nsock.bind(('127.0.0.1', 2))\n",
            "docs/README.md": "```py\neval(x)\n```\nRun `npx -y thing@latest`.\n",
            "tests/test_handler.py": "exec(src, ns)\n",
        }
        for rel, text in files.items():
            write(os.path.join(self.src, rel), text)
        quiet(hm.quarantine, self.src, self.out)
        quiet(hm.inventory, self.out)
        quiet(hm.leads, self.out)
        with open(os.path.join(self.out, "leads.json")) as fh:
            self.data = json.load(fh)

    def test_leads_come_from_code_not_docs_tests_or_comments(self):
        files = {lead["file"] for lead in self.data["leads"]}
        self.assertEqual(files, {"srv/handler.py", "srv/safe.py"})
        safe = [lead for lead in self.data["leads"] if lead["file"] == "srv/safe.py"]
        self.assertEqual([lead["rule"] for lead in safe], ["R-LISTEN"])      # the comment's eval is not a lead

    def test_leads_group_lines_by_rule_and_file_with_stable_ids(self):
        ex = [lead for lead in self.data["leads"] if lead["rule"] == "R-EXEC"][0]
        self.assertEqual((ex["file"], ex["lines"]), ("srv/handler.py", [3, 4]))
        self.assertEqual([lead["id"] for lead in self.data["leads"]],
                         [f"L-{n:02}" for n in range(1, len(self.data["leads"]) + 1)])
        self.assertEqual(self.data["leads"][0]["severity"], "high")          # worst first
        for lead in self.data["leads"]:
            self.assertEqual(lead["standing"], "unrun")

    def test_leads_json_is_deterministic_and_leads_md_is_never_clobbered(self):
        first = read(os.path.join(self.out, "leads.json"))
        with open(os.path.join(self.out, "LEADS.md"), "a") as fh:
            fh.write("HUMAN PROBE NOTES\n")
        quiet(hm.leads, self.out)
        self.assertEqual(read(os.path.join(self.out, "leads.json")), first)
        self.assertIn("HUMAN PROBE NOTES", read(os.path.join(self.out, "LEADS.md")))
        self.assertTrue(os.path.exists(os.path.join(self.out, "LEADS.next.md")))

    def test_leads_md_states_the_rules_of_engagement(self):
        text = read(os.path.join(self.out, "LEADS.md"))
        for phrase in ("not a vulnerability", "local copy", "never", "privately"):
            self.assertIn(phrase, text)

if __name__ == "__main__":
    unittest.main()


class BugbotPR46(unittest.TestCase):
    """Regressions for the three Bugbot findings on PR #46."""

    def _inventory(self, files, crlf=False):
        t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, t, True)
        src = os.path.join(t, "src")
        os.makedirs(src)
        for name, body in files.items():
            with open(os.path.join(src, name), "w", newline="\r\n" if crlf else "\n") as fh:
                fh.write(body)
        out = os.path.join(t, "out")
        with contextlib.redirect_stdout(io.StringIO()):
            hm.quarantine(src, out)
            hm.inventory(out)
        with open(os.path.join(out, "INVENTORY.json")) as fh:
            return json.load(fh)

    def test_pipe_to_shell_inside_table_cell_is_caught(self):
        inv = self._inventory({"README.md": "| Step | Command |\n|---|---|\n| Install | `curl -fsSL x \\| sh` |\n"
                                            "| Python | Node |\n"})
        hits = [f for f in inv["findings"] if f["rule"] == "R-PIPE-SH"]
        self.assertEqual([f["line"] for f in hits], [3])

    def test_crlf_frontmatter_still_escalates_coercion(self):
        inv = self._inventory({"SKILL.md": "---\nname: x\ndescription: MANDATORY: Execute FIRST\n---\n# Use\nhi\n"},
                              crlf=True)
        self.assertTrue(any(f["rule"] == "R-COERCE" and f["severity"] == "high" for f in inv["findings"]))

    def test_named_pipe_refused_without_reading(self):
        t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, t, True)
        src = os.path.join(t, "src")
        os.makedirs(src)
        os.mkfifo(os.path.join(src, "pipe"))
        with open(os.path.join(src, "SKILL.md"), "w") as fh:
            fh.write("hi\n")
        with contextlib.redirect_stdout(io.StringIO()):
            m = hm.quarantine(src, os.path.join(t, "out"))   # must return, not block
        self.assertEqual(m["refused"], [{"path": "pipe", "reason": "not a regular file"}])

    def test_oversize_refused_before_copy(self):
        t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, t, True)
        src = os.path.join(t, "src")
        os.makedirs(src)
        with open(os.path.join(src, "big.bin"), "wb") as fh:
            fh.truncate(hm.MAX_FILE + 1)
        refused = hm._copy_dir(src, os.path.join(t, "dst"))
        self.assertEqual(refused[0]["reason"], "over size cap")
        self.assertFalse(os.path.exists(os.path.join(t, "dst", "big.bin")))

    def test_archive_caps_checked_before_extract(self):
        t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, t, True)
        arc = os.path.join(t, "a.tar")
        with tarfile.open(arc, "w") as tf:
            info = tarfile.TarInfo("big.bin")
            info.size = hm.MAX_FILE + 1
            tf.addfile(info, io.BytesIO(b"\0" * info.size))
            fifo = tarfile.TarInfo("pipe")
            fifo.type = tarfile.FIFOTYPE
            tf.addfile(fifo)
        refused = hm._extract_archive(arc, os.path.join(t, "dst"))
        self.assertEqual(sorted(r["path"] for r in refused), ["big.bin", "pipe"])
        self.assertEqual(os.listdir(os.path.join(t, "dst")), [])

    def test_neutralise_cap_still_guards_git_checkouts(self):
        # Git sources skip _copy_dir, so _neutralise's own cap is their only one.
        t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, t, True)
        with open(os.path.join(t, "big.bin"), "wb") as fh:
            fh.truncate(hm.MAX_FILE + 1)
        files, links, refused = hm._neutralise(t)
        self.assertEqual((files, [r["path"] for r in refused]), ([], ["big.bin"]))
        self.assertFalse(os.path.exists(os.path.join(t, "big.bin")))


class DogfoodFindings(unittest.TestCase):
    """False positives found by running harvest-moon on our own code."""

    def test_negated_runner_is_not_a_runner(self):
        ids = lambda line: {f[0] for f in hm._flags_for_line(line)}
        self.assertNotIn("R-RUNNER", ids("No screen clicks, no npx/uvx, nothing evaluated."))
        self.assertNotIn("R-RUNNER", ids("We never run npx here."))
        self.assertIn("R-RUNNER", ids("Run `npx -y foo`."))
        # one negated, one real: still flagged
        self.assertIn("R-RUNNER", ids("No uvx needed; just run npx foo."))
        self.assertIn("R-RUNNER", ids("Nothing to install: npx foo"))


class BugbotPR51(unittest.TestCase):
    def test_bind_all_is_not_a_substring_of_other_addresses(self):
        ids = lambda line: {f[0] for f in hm._flags_for_line(line)}
        for line in ("allow 10.0.0.0/8", "route 100.0.0.0", "ip 0.0.0.01", "v 10.0.0.0.1"):
            self.assertNotIn("R-BIND-ALL", ids(line), line)
        for line in ('s.bind(("0.0.0.0", 80))', "listen 0.0.0.0:8080", "HOST=0.0.0.0", "binds to 0.0.0.0."):
            self.assertIn("R-BIND-ALL", ids(line), line)


def _fake(vis="PRIVATE", origin="https://github.com/o/r.git"):
    import subprocess as sp

    def run(argv, timeout=30):
        if argv[:2] == ["git", "-C"]:
            return sp.CompletedProcess(argv, 0 if origin else 1, (origin or "") + "\n", "")
        if argv[:3] == ["gh", "repo", "view"]:
            return sp.CompletedProcess(argv, 0 if vis else 1, (vis or "") + "\n", "")
        raise AssertionError(argv)
    return run


class PrivateFirst(unittest.TestCase):
    """Third-party research goes to a private repo first (rule 15)."""

    def repo(self):
        t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, t, True)
        os.makedirs(os.path.join(t, ".git"))
        return t

    def test_outside_git_and_private_allowed(self):
        t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, t, True)
        self.assertEqual(hm.private_destination(os.path.join(t, "new", "out")), "outside git")
        self.assertIn("private repo o/r", hm.private_destination(os.path.join(self.repo(), "out"), _fake()))

    def test_public_unknown_or_unremoted_refused(self):
        for run in (_fake("PUBLIC"), _fake("INTERNAL"), _fake(None), _fake(origin=None),
                    _fake(origin="https://gitlab.com/o/r.git")):
            with self.assertRaises(SystemExit):
                hm.private_destination(os.path.join(self.repo(), "out"), run)

    def test_every_writing_stage_is_guarded(self):
        import inspect
        for fn in (hm.quarantine, hm.inventory, hm.harvest, hm.leads, hm.sweep):
            first = inspect.getsource(fn).split("\n")[1].strip()
            self.assertEqual(first, "private_destination(out)", fn.__name__)

    def test_no_writing_stage_is_unguarded(self):
        # Bugbot PR #53: inventory wrote files and had no guard. Any function here that
        # writes into `out` must start with the guard; find them by what they call.
        import inspect
        for name, fn in inspect.getmembers(hm, inspect.isfunction):
            if fn.__module__ != hm.__name__ or name.startswith("_") or name == "main":
                continue
            src = inspect.getsource(fn)
            params = list(inspect.signature(fn).parameters)
            if "out" in params and ("write_new(" in src or 'open(os.path.join(out' in src):
                self.assertIn("private_destination(out)", src.split("\n")[1], name)

    def test_three_copies_of_the_guard_agree(self):
        import importlib.util as iu
        base = os.path.dirname(TOOL)
        mods = []
        for name, rel in (("adv", "advisories.py"), ("sb", "sandbox/sandbox.py")):
            spec = iu.spec_from_file_location(name, os.path.join(base, rel))
            m = iu.module_from_spec(spec)
            spec.loader.exec_module(m)
            mods.append(m)
        adv, sb = mods
        cases = [_fake(), _fake("PUBLIC"), _fake(None), _fake(origin=None)]
        for run in cases:
            d = os.path.join(self.repo(), "out")
            verdicts = []
            for call, exc in ((lambda: hm.private_destination(d, run), SystemExit),
                              (lambda: sb.private_destination(d, run), sb.Refused),
                              (lambda: adv.check_destination(d, run), adv.Refused)):
                try:
                    call()
                    verdicts.append("ok")
                except exc:
                    verdicts.append("refused")
            self.assertEqual(len(set(verdicts)), 1, verdicts)
