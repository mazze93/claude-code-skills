"""Run a unittest directory with tracemalloc on and fail if any file, socket or process leaks.
    python3 -I tests/leak_check.py [tests-dir ...]        (default: this directory)

unittest prints a ResourceWarning and still exits 0, and `-W error` can't turn one red
because it is raised inside a destructor. So this reads the child's stderr instead. The
output includes where each leaked object was allocated.
Limits: sees only what ResourceWarning covers, in code the tests run. A leak inside a
subprocess whose stderr a test captures is not seen.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = "import unittest\nclass T(unittest.TestCase):\n    def test_t(self):\n        %s\n"
LEAKY = CASE % "open(__file__).read()"
CLEAN = CASE % "with open(__file__) as fh: fh.read()"


def run(tests):
    """(tests passed, leaks reported, stderr)"""
    tests = os.path.abspath(tests)
    r = subprocess.run([sys.executable, "-X", "dev", "-X", "tracemalloc=25", "-W", "always::ResourceWarning",
                        "-m", "unittest", "discover", "-s", tests],
                       cwd=os.path.dirname(tests), capture_output=True, text=True, timeout=300)
    return r.returncode == 0, r.stderr.count("ResourceWarning: "), r.stderr


def main(argv):
    # Control first: a check that can't see a planted leak proves nothing about ours.
    for name, body, want in (("leaky", LEAKY, True), ("clean", CLEAN, False)):
        with tempfile.TemporaryDirectory() as t:
            with open(os.path.join(t, "test_fixture.py"), "w", encoding="utf-8") as fh:
                fh.write(body)
            ok, leaks, err = run(t)
        if not ok or bool(leaks) != want:
            print(f"CONTROL FAILED: {name} fixture gave passed={ok} leaks={leaks}\n{err[-2000:]}")
            return 1
    bad = 0
    for tests in argv or [HERE]:
        ok, leaks, err = run(tests)
        if not ok or leaks:
            bad = 1
            print(err)
        print(f"STAGE leak-check: {tests}: tests {'ok' if ok else 'FAILED'}, {leaks} leaks")
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
