"""Regression tests for scripts/check_crossroads.py.

Run from the skill directory:  python3 -m unittest discover -s tests -v

Each test starts from the worked example (which must pass) and breaks one
rule, so a red test names the guard that stopped working.
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))

import check_crossroads as cc  # noqa: E402

EXAMPLE = SKILL / "examples" / "ch01-waystation.crossroads.md"
FIXTURE = SKILL / "tests" / "fixtures" / "ch01-waystation.json"
FIXTURE_SHA256 = "8aa87dbe366ab87ac1a10b11fbb31cd0e38c03e4d83558547c861a82e42f3ebe"
CFG = json.loads((SKILL / "config" / "crossroads.config.json").read_text(encoding="utf-8"))
GOOD = EXAMPLE.read_text(encoding="utf-8")
CHAPTER = cc.chapter_text(FIXTURE)


def run(text: str, chapter: str | None = CHAPTER) -> cc.Report:
    return cc.check(text, CFG, chapter)


def swap(old: str, new: str, text: str = GOOD) -> str:
    assert old in text, f"test setup: {old!r} not in example"
    return text.replace(old, new, 1)


class Baseline(unittest.TestCase):
    def test_worked_example_passes(self):
        rep = run(GOOD)
        self.assertEqual(rep.errors, [])

    def test_fixture_is_the_pinned_chapter(self):
        digest = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
        self.assertEqual(digest, FIXTURE_SHA256, "fixture drifted from the pinned copy")


class CanonicalBlock(unittest.TestCase):
    def test_order_must_be_two_cresting_then_two_deferred(self):
        bad = swap("- Cresting: Harlan's", "- Deferred: Harlan's")
        self.assertTrue(any("order" in e for e in run(bad).errors))

    def test_extra_pressure_bullet_is_an_error(self):
        bad = swap("**Bedrock:**", "- Deferred: an extra one sneaks in.\n\n**Bedrock:**")
        self.assertTrue(any("order" in e for e in run(bad).errors))

    def test_template_placeholder_is_an_error(self):
        bad = swap("- Cresting: Harlan's household stands in the path, with a bright dime "
                   "left at their crossing for whoever picks it up.", "- Cresting: [pressure B]")
        self.assertTrue(any("placeholder" in e for e in run(bad).errors))

    def test_unfilled_slot_warns_but_does_not_fail(self):
        bad = swap("- Deferred: The bargain's beauty keeps her unchanged in a place that rots, "
                   "and the price of staying the same is still unspoken.", "- Deferred: [none evidenced]")
        rep = run(bad)
        self.assertEqual(rep.errors, [])
        self.assertTrue(any("none evidenced" in w for w in rep.warnings))

    def test_duplicate_pressure_is_an_error(self):
        line = ("The contract's monthly claim falls due tonight, and the Devil is already "
                "on the road toward her.")
        bad = swap("- Deferred: The bargain's beauty keeps her unchanged in a place that rots, "
                   "and the price of staying the same is still unspoken.", f"- Deferred: {line}")
        self.assertTrue(any("duplicates" in e for e in run(bad).errors))

    def test_bedrock_verdict_must_be_holds_or_fractures(self):
        bad = swap("**Bedrock:** Fractures because", "**Bedrock:** Wobbles because")
        self.assertTrue(any("verdict" in e for e in run(bad).errors))

    def test_bedrock_needs_a_because_clause(self):
        bad = swap("**Bedrock:** Fractures because Satina", "**Bedrock:** Fractures. Satina")
        self.assertTrue(any("Bedrock" in e for e in run(bad).errors))

    def test_missing_heading(self):
        bad = swap("### Stratigraphic Crossroads — Ch. 1", "### Crossroads, Ch. 1")
        self.assertTrue(any("heading" in e for e in run(bad).errors))


class SourcingAndEvidence(unittest.TestCase):
    def test_source_outside_the_five_categories(self):
        bad = swap("| C1 | contract |", "| C1 | vibes |")
        self.assertTrue(any("C1: source" in e for e in run(bad).errors))

    def test_filled_pressure_without_a_row(self):
        bad = "\n".join(ln for ln in GOOD.splitlines() if not ln.startswith("| D2 |"))
        self.assertTrue(any("D2: no row" in e for e in run(bad).errors))

    def test_fabricated_evidence_is_caught(self):
        bad = swap('"He was early."', '"He came at midnight with a fiddle."')
        self.assertTrue(any("not found in the chapter" in e for e in run(bad).errors))

    def test_unquoted_evidence_is_an_error(self):
        bad = swap('| C1 | contract | "One night each month. Until the moon forgets how to rise." '
                   '/ "He was early." |', "| C1 | contract | the clasp, roughly |")
        self.assertTrue(any("double quotes" in e for e in run(bad).errors))

    def test_too_short_evidence_is_an_error(self):
        bad = swap('"He was early."', '"He"')
        self.assertTrue(any("under 3 words" in e for e in run(bad, chapter=None).errors))

    def test_curly_quotes_in_evidence_still_match(self):
        ok = swap('"Tell your children coins that bright are never free."',
                  "“Tell your children coins that bright are never free.”")
        self.assertEqual(run(ok).errors, [])

    def test_without_chapter_evidence_is_not_checked(self):
        bad = swap('"He was early."', '"He came at midnight with a fiddle."')
        self.assertEqual(run(bad, chapter=None).errors, [])


class FolkloreProvenance(unittest.TestCase):
    def test_folklore_item_without_status(self):
        bad = swap("Provenance: Named, unresolved. The Almanac's", "Provenance: trust me. The Almanac's")
        self.assertTrue(any("lacks a provenance status" in e for e in run(bad).errors))

    def test_missing_folklore_section(self):
        bad = swap("#### Folklore surfaced", "#### Folk notes")
        self.assertTrue(any("Folklore surfaced" in e for e in run(bad).errors))

    def test_dead_citation_token_is_refused(self):
        bad = swap("keep as symbolic mechanics.\"", "keep as symbolic mechanics.\" citeturn7search0")
        self.assertTrue(any("dead citation" in e for e in run(bad).errors))

    def test_strict_term_in_a_claim_needs_provenance(self):
        bad = swap("on the road toward her.", "on the road toward her with hoodoo in his pocket.")
        self.assertTrue(any("'hoodoo'" in e for e in run(bad).errors))

    def test_soft_term_only_warns(self):
        bad = swap("on the road toward her.", "on the road toward her through salt marsh.")
        rep = run(bad)
        self.assertEqual(rep.errors, [])
        self.assertTrue(any("'salt'" in w for w in rep.warnings))

    def test_instruction_register_warns(self):
        bad = swap("on the road toward her.", "on the road toward her; here is how to call him.")
        self.assertTrue(any("instruction" in w for w in run(bad).warnings))


class Stamp(unittest.TestCase):
    def test_missing_stamp(self):
        bad = "\n".join(ln for ln in GOOD.splitlines() if not ln.startswith("<!-- crossroads:"))
        self.assertTrue(any("stamp" in e for e in run(bad).errors))

    def test_stamp_must_name_the_engine_version(self):
        bad = swap("engine 0.1.0 ·", "engine 9.9.9 ·")
        self.assertTrue(any("engine 0.1.0" in e for e in run(bad).errors))

    def test_stamp_must_say_who_read_it(self):
        bad = swap("reading: inferred ·", "reading: canon ·")
        self.assertTrue(any("reading:" in e for e in run(bad).errors))


class Cli(unittest.TestCase):
    def call(self, *args: str) -> int:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return cc.main(list(args))

    def test_exit_zero_on_the_example(self):
        self.assertEqual(self.call(str(EXAMPLE), "--chapter", str(FIXTURE)), 0)

    def test_exit_two_on_unreadable_input(self):
        self.assertEqual(self.call(str(SKILL / "no-such-file.md")), 2)

    def test_exit_one_on_errors(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d) / "bad_reading.md"
            tmp.write_text(swap("**Bedrock:** Fractures because", "**Bedrock:** Maybe because"),
                           encoding="utf-8")
            self.assertEqual(self.call(str(tmp)), 1)


if __name__ == "__main__":
    unittest.main()
