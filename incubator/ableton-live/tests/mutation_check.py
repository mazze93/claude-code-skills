"""Break each guard on its own, in a scratch copy of the plugin, and require
the test suite to go red. A guard whose removal leaves the suite green is a
guard nothing tests. Exit 1 if any mutant survives.

    python3 -I tests/mutation_check.py      (from incubator/ableton-live)
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CORE = "remote_script/ClaudeLive/core.py"
SERVER = "mcp/server.py"
INSTALL = "scripts/install.py"

# (name, file, exact source text, replacement). Each text must occur exactly once.
MUTANTS = [
    ("loopback only", CORE, 'HOST = "127.0.0.1"', 'HOST = "0.0.0.0"'),
    ("token compared", CORE, "not hmac.compare_digest(given.encode(), token.encode())", "False"),
    ("unknown command refused", CORE, "    if cmd not in COMMANDS:\n        return err(", "    if False:\n        return err("),
    ("arguments checked", CORE, "        _check_object(args, schema, cmd)\n", ""),
    ("token file owner-only", CORE, "if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o077:", "if not stat.S_ISREG(st.st_mode):"),
    ("token file not followed through a link", CORE, "os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK", "os.O_RDONLY | os.O_NONBLOCK"),
    ("token FIFO cannot block", CORE, "os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK", "os.O_RDONLY | os.O_NOFOLLOW"),
    ("token judged by the open fd (CWE-367)", CORE, "        st = os.fstat(fh.fileno())", "        st = os.lstat(path)"),
    ("token minimum length", CORE, "MIN_TOKEN_LEN = 32", "MIN_TOKEN_LEN = 0"),
    ("fails closed without a token", CORE, "        if not self.token:\n            self.log(", "        if False:\n            self.log("),
    ("oversize line refused", CORE, "if len(c.inbuf) > MAX_LINE and", "if False and"),
    ("client count bounded", CORE, "while len(self.clients) < MAX_CLIENTS:", "while True:"),
    ("values clamped", CORE, "    return max(param.min, min(param.max, value))", "    return value"),
    ("port file owner-only", CORE, "os.O_TRUNC, 0o600)", "os.O_TRUNC, 0o644)"),
    ("no-arm guard", CORE, "        if not tr.can_be_armed:\n            raise", "        if False:\n            raise"),
    ("audio-track clip guard", CORE, "    if not tr.has_midi_input:\n        raise", "    if False:\n        raise"),
    ("note start inside clip", CORE, "        if start >= length:\n            raise CommandError(", "        if False:\n            raise CommandError("),
    ("clear covers past-end orphans", CORE, "    span = max(float(clip.length), float(MAX_NOTE_START) + 1.0)",
     "    span = float(clip.length)"),
    ("Live errors reported, not raised", CORE, "    except Exception as exc:                 #", "    except ZeroDivisionError as exc:   #"),
    ("installer keeps an existing token", INSTALL, "    if os.path.lexists(path):\n        st = os.lstat(path)",
     "    if False:\n        st = os.lstat(path)"),
    ("installer refuses a loose token", INSTALL, "if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o077:", "if False:"),
    ("installer refuses foreign files", INSTALL, "        if extra:\n            raise", "        if False:\n            raise"),
    ("installer dry run writes nothing", INSTALL, "    if not a.dry_run:\n        os.makedirs(target", "    if True:\n        os.makedirs(target"),
    ("installer state dir 0700", INSTALL, "    os.chmod(state, 0o700)", "    os.chmod(state, 0o755)"),
    ("MCP notifications get no reply", SERVER, "    if mid is None:                                   # a notification: no reply\n        return None\n", ""),
    ("MCP unknown tool refused", SERVER, "        if name not in core.COMMANDS:\n            return", "        if False:\n            return"),
]


def run_copy(edit=None):
    with tempfile.TemporaryDirectory() as t:
        copy = os.path.join(t, "plugin")
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns("__pycache__"))
        if edit:
            rel, text = edit
            with open(os.path.join(copy, rel), "w", encoding="utf-8") as fh:
                fh.write(text)
        try:
            return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", os.path.join(copy, "tests")],
                                  cwd=copy, capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            # A hang is a red result, not a crash of the checker.
            return subprocess.CompletedProcess([], 124, "", "timed out")


def main():
    # Control: the unmutated copy must pass, or every "killed" below is meaningless.
    control = run_copy()
    if control.returncode != 0:
        print("CONTROL FAILED: the unmutated copy is red; fix that first\n" + control.stderr[-2000:])
        return 1
    print("control  unmutated copy is green")
    survivors = 0
    for name, rel, old, new in MUTANTS:
        src = open(os.path.join(ROOT, rel), encoding="utf-8").read()
        if src.count(old) != 1:
            print(f"BROKEN mutant {name!r}: source text found {src.count(old)} times in {rel}")
            survivors += 1
            continue
        r = run_copy((rel, src.replace(old, new)))
        killed = r.returncode != 0
        survivors += not killed
        print(f"{'killed  ' if killed else 'SURVIVED'} {name}")
    print(f"mutation check: {len(MUTANTS) - survivors}/{len(MUTANTS)} guards are tested")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
