"""Disable each guard in harvest_moon.py on its own, in a scratch copy, and
require the test suite to go red. A guard whose removal leaves the suite green
is a guard nothing tests. Exit 1 if any mutant survives.

    python3 -I tests/mutation_check.py      (from incubator/harvest-moon)
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(os.path.dirname(HERE), "harvest_moon.py")

# (name, exact source text, replacement). Each text must occur exactly once.
MUTANTS = [
    ("tar data filter", 'tf.extractall(dest, members=keep, filter="data")', 'tf.extractall(dest, members=keep, filter="fully_trusted")'),
    ("symlink removal", "                os.unlink(p)\n                continue\n            if name in dirnames:",
                        "                continue\n            if name in dirnames:"),
    ("exec-bit strip", "            os.chmod(p, 0o444)", "            pass"),
    ("size cap", "            if st.st_size > MAX_FILE or", "            if False and st.st_size > MAX_FILE or"),
    ("https-only git", 'if not url.startswith("https://"):', 'if False:'),
    ("git hooks off", '"core.hooksPath=" + os.devnull, ', ''),
    ("overwrite refusal", 'if os.path.exists(out) and os.listdir(out):\n        raise SystemExit(f"quarantine:',
                          'if False:\n        raise SystemExit(f"quarantine:'),
    ("hidden-unicode rule", "    if HIDDEN.search(line):", "    if False:"),
    ("description escalation", 'if rid == "R-COERCE" and n <= fm_end:', "if False:"),
    ("unit masking", "masked=worst >= SEVERITIES.index(MASK_AT))", "masked=False)"),
    ("fence-aware headings", "m = None if in_fence else HEADING.match(line)", "m = HEADING.match(line)"),
    ("never clobber HARVEST.md", 'target = os.path.join(out, "HARVEST.next.md")', "pass"),
    ("logical-OR exclusion", r"(?<!\|)\|(?!\|)\s*(?:sudo\s+)?(?-i:python3?", r"\|\s*(?:sudo\s+)?(?-i:python3?"),
    ("HTML comment fence scope", 'if rid == "R-HTML-COMMENT" and (not is_md or in_fence):', "if False:"),
    ("coercion SKILL.md scope", 'if rid == "R-COERCE" and not is_skill:', "if False:"),
    ("prose-only candidates", "or not is_markdown(u[\"file\"])", "or False"),
    ("method units listed", 'and os.path.basename(u["file"]) == "SKILL.md"]', 'and False]'),
    ("sweep same-pattern verdict", 'if high & {"R-UNPINNED", "R-AUTOYES"}:', "if False:"),
    ("URLs blanked before rules", 'bare = URL_FULL.sub(" ", line)', "bare = line"),
    ("pinned auto-yes downgrade", 'if rid == "R-AUTOYES" and PINNED.search(bare)', "if False and PINNED.search(bare)"),
    ("table-row pipe exclusion", 'if rid == "R-PIPE-SH" and table_row and not _cell_pipes_to_shell(scan):', "if False:"),
    ("leading BOM exclusion", 'scan = line[1:] if n == 1 and line.startswith("\\ufeff") else line', "scan = line"),
    ("stdin-program -c exclusion", r"(?!\s+-c\b)(?!\s+[\w./-]+\.sh\b)", ""),
    ("R-EXEC rule", '("R-EXEC", "exec", "high",', '("R-EXEC-OFF", "exec", "high",'),
    ("R-SUBPROCESS rule", '("R-SUBPROCESS", "exec", "high",', '("R-SUBPROCESS-OFF", "exec", "high",'),
    ("R-BIND-ALL rule", '("R-BIND-ALL", "network", "high",', '("R-BIND-ALL-OFF", "network", "high",'),
    ("R-LISTEN socket-shaped arg", r"\.bind\s*\(\s*[(\d{]", r"\.bind\s*\("),
    ("code-rule comment downgrade", "if rid in CODE_RULES and not is_md and COMMENT.match(line):", "if False:"),
    ("leads skip Markdown", "if is_markdown(x[\"file\"]) or TEST_PATH.search(x[\"file\"]):", "if TEST_PATH.search(x[\"file\"]):"),
    ("leads skip tests", "if is_markdown(x[\"file\"]) or TEST_PATH.search(x[\"file\"]):", "if is_markdown(x[\"file\"]):"),
    ("leads severity floor", 'sev_at_least(x["severity"], "high"))):', 'sev_at_least(x["severity"], "info"))):'),
    ("LEADS.md never clobbered", 'target = os.path.join(out, "LEADS.next.md")', "pass"),
    ("table cell pipe-to-shell", 'if rid == "R-PIPE-SH" and table_row and not _cell_pipes_to_shell(scan):',
     'if rid == "R-PIPE-SH" and table_row:'),
    ("CRLF frontmatter", '    text = text.replace("\\r\\n", "\\n")', '    pass'),
    ("copy refuses specials first", '            elif not stat.S_ISREG(st.st_mode):\n                refused.append({"path": rel, "reason": "not a regular file"})\n            elif st.st_size',
     '            elif False:\n                pass\n            elif st.st_size'),
    ("copy caps before read", "            elif st.st_size > MAX_FILE or total + st.st_size > MAX_TOTAL:\n                refused.append({\"path\": rel, \"reason\": \"over size cap\", \"size\": st.st_size})\n            else:\n                total += st.st_size\n                fd",
     "            else:\n                total += st.st_size\n                fd"),
    ("archive caps before extract", "elif m.isfile() and (m.size > MAX_FILE or total + m.size > MAX_TOTAL):", "elif False:"),
    ("archive specials before extract", "if not (m.isfile() or m.isdir() or m.issym()):", "if False:"),
    ("negated runner exclusion", 'if rid == "R-RUNNER" and all(', 'if False and all('),
    ("negation must be all runners", "and all(NEGATED.search", "and any(NEGATED.search"),
    ("bind-all address boundary", "(?<![\\d.])0\\.0\\.0\\.0(?!\\.?\\d)", "0\\.0\\.0\\.0"),
    ("private-first: public refused", '    if vis != "PRIVATE":\n        raise SystemExit', '    if False:\n        raise SystemExit'),
    ("private-first: unremoted refused", "    if not m:\n        raise SystemExit(f\"refusing {out}", "    if False:\n        raise SystemExit(f\"refusing {out}"),
    ("private-first: leads guarded", "def leads(out):\n    private_destination(out)\n", "def leads(out):\n"),
    ("private-first: quarantine guarded", "def quarantine(source, out, ref=None):\n    private_destination(out)\n", "def quarantine(source, out, ref=None):\n"),
    ("private-first: inventory guarded", "def inventory(out, fail_on=None):\n    private_destination(out)\n", "def inventory(out, fail_on=None):\n"),
    ("translations skipped", 'if TRANSLATED.search(u["file"]):', "if False:"),
    ("repeated units collapsed", "if frozenset(terms) in seen:", "if False:"),
    ("Persian joiner allowed", 'line = PERSIAN_JOINER.sub("", line)', "pass"),
    ("Persian joiner stays narrow", 'line = PERSIAN_JOINER.sub("", line)', 'line = line.replace("\\u200c", "")'),
    ("score hidden from the reviewer", "`{_md_cell(closest)}` | |\")", "`{_md_cell(closest)}` | {r['overlap']} |\")"),
    ("empty corpus error", "    if not corpus:\n        raise SystemExit", "    if False:\n        raise SystemExit"),
]


def main():
    with open(TOOL, encoding="utf-8") as fh:
        src = fh.read()
    # Control: the unmutated tool must pass, or every "killed" below is meaningless
    # (found on the ableton-live plugin: a flaky test was "killing" mutants).
    control = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", HERE],
                             cwd=os.path.dirname(HERE), capture_output=True, text=True, timeout=300,
                             env={**os.environ, "HARVEST_MOON_TOOL": TOOL})
    if control.returncode != 0:
        print("CONTROL FAILED: the unmutated tool is red; fix that first\n" + control.stderr[-2000:])
        return 1
    print("control  unmutated tool is green")
    survivors = 0
    for name, old, new in MUTANTS:
        if src.count(old) != 1:
            print(f"BROKEN mutant {name!r}: source text found {src.count(old)} times")
            survivors += 1
            continue
        with tempfile.TemporaryDirectory() as t:
            mutant = os.path.join(t, "harvest_moon.py")
            with open(mutant, "w", encoding="utf-8") as fh:
                fh.write(src.replace(old, new))
            r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", HERE],
                               cwd=os.path.dirname(HERE), capture_output=True, text=True,
                               env={**os.environ, "HARVEST_MOON_TOOL": mutant}, timeout=300)
        killed = r.returncode != 0
        survivors += not killed
        print(f"{'killed  ' if killed else 'SURVIVED'} {name}")
    print(f"mutation check: {len(MUTANTS) - survivors}/{len(MUTANTS)} guards are tested")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
