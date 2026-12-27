"""Disable each guard in advisories.py on its own and require the tests to go
red, after a control run of the unmutated tool. Exit 1 if any mutant survives.

    python3 -I tests/mutation_check_advisories.py      (from incubator/harvest-moon)
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(os.path.dirname(HERE), "advisories.py")

MUTANTS = [
    ("public destination refused", '    if vis != "PRIVATE":\n', "    if False:\n"),
    ("no GitHub origin refused", "    if not m:\n        raise Refused(f\"{top} has no GitHub origin",
     "    if False:\n        raise Refused(f\"{top} has no GitHub origin"),
    ("guard runs before reading", "    where = check_destination(out, run)\n", '    where = "unchecked"\n'),
    ("slug charset", "    if not SAFE_REPO.match(slug) or", "    if False or"),
    ("dot-only slug parts", ' or any(part.strip(".") == "" for part in slug.split("/")):', ":"),
    ("only open alerts", "dependabot/alerts?state=open&per_page=100", "dependabot/alerts?per_page=100"),
    ("paginated", '["gh", "api", "--paginate", f"repos/', '["gh", "api", f"repos/'),
    ("unavailable recorded", '            status[slug] = {"unavailable": why}\n            continue\n',
     "            continue\n"),
    ("raw sorted", "    return sorted(alerts, key=alert_key), None", "    return alerts, None"),
    ("cell escapes pipes", '.replace("|", "\\\\|")', ""),
    ("cell strips newlines", r're.sub(r"[\x00-\x1f\x7f]", " ", str(s or ""))', 'str(s or "")'),
    ("cell escapes html", '.replace("<", "&lt;")', ""),
    ("severity order", '(SEV_ORDER.get(r["severity"], 9), "runtime" not in r["scope"], r["ghsa"], r["package"])',
     '(r["ghsa"], r["package"])'),
    ("scopes unioned", '            r["scope"].add(a.get("scope") or "unknown")\n', ""),
    ("ADVISORIES.md write-once", '        target = os.path.join(out, "ADVISORIES.next.md")', "        pass"),
    ("FETCH.json is the authority", 'for slug in sorted(k for k, v in status.items() if "open" in v):',
     'for slug in sorted(n[:-6].replace("__", "/", 1) for n in os.listdir(raw) if n.endswith(".jsonl")):'),
    ("CWE hunt hints", "    hints = [HUNT[c] for c in cwes if c in HUNT]", "    hints = []"),
]


def suite(tool):
    return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", HERE, "-p", "test_advisories.py"],
                          cwd=os.path.dirname(HERE), capture_output=True, text=True, timeout=300,
                          env={**os.environ, "ADVISORIES_TOOL": tool})


def main():
    if suite(TOOL).returncode != 0:
        print("CONTROL FAILED: the unmutated tool is red; fix that first")
        return 1
    print("control  unmutated tool is green")
    with open(TOOL, encoding="utf-8") as fh:
        src = fh.read()
    survivors = 0
    for name, old, new in MUTANTS:
        if src.count(old) != 1:
            print(f"BROKEN   {name}: text found {src.count(old)} times")
            survivors += 1
            continue
        with tempfile.TemporaryDirectory() as t:
            m = os.path.join(t, "advisories.py")
            with open(m, "w", encoding="utf-8") as fh:
                fh.write(src.replace(old, new))
            killed = suite(m).returncode != 0
        survivors += not killed
        print(f"{'killed ' if killed else 'SURVIVED'} {name}")
    print(f"mutation check: {len(MUTANTS) - survivors}/{len(MUTANTS)} guards are tested")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
