"""Disable each sandbox guard on its own, in a copy, and require the tests to go
red. A control run of the unmutated copy comes first. Exit 1 if any mutant
survives.

    python3 -I tests/mutation_check.py      (from incubator/harvest-moon/sandbox)
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)

# (name, file, exact text, replacement). Each text must occur exactly once.
MUTANTS = [
    ("network none", "sandbox.py", '    "--network", "none",\n', '    "--network", "bridge",\n'),
    ("read-only root", "sandbox.py", '    "--read-only",\n', ""),
    ("caps dropped", "sandbox.py", '"--cap-drop", "ALL",', '"--cap-drop", "NET_RAW",'),
    ("no-new-privileges", "sandbox.py", '"--security-opt", "no-new-privileges=true",', '"--security-opt", "label=disable",'),
    ("non-root user", "sandbox.py", '"--user", "10001:10001",', '"--user", "0:0",'),
    ("pull never", "sandbox.py", '"--pull", "never",', '"--pull", "missing",'),
    ("pids limit", "sandbox.py", '"--pids-limit", "64",', '"--pids-limit", "-1",'),
    ("swap capped", "sandbox.py", '"--memory-swap", "256m",', '"--memory-swap", "-1",'),
    ("tmpfs noexec", "sandbox.py", '"/tmp:rw,noexec,nosuid,nodev,size=16m"', '"/tmp:rw,nosuid,nodev,size=16m"'),
    ("specimen readonly", "sandbox.py", 'f"type=bind,source={specimen},target=/specimen,readonly"',
     'f"type=bind,source={specimen},target=/specimen"'),
    ("image content address", "sandbox.py", 'if not IMAGE_ID.match(image or ""):', "if not image:"),
    ("home refused", "sandbox.py", "    if _holds_home(real):\n", "    if False:\n"),
    ("home by identity, not string", "sandbox.py",
     '    p = os.path.realpath(os.path.expanduser("~"))\n    while True:\n        if _ident(p) == target:',
     '    p = os.path.realpath(os.path.expanduser("~"))\n    while True:\n        if p == real:'),
    ("mount syntax refused", "sandbox.py", "    if UNSAFE_PATH.search(path):\n", "    if False:\n"),
    ("docker state refused", "sandbox.py", 'for s in ("docker.sock", ".docker")', 'for s in ("docker.sock",)'),
    ("evidence starts empty", "sandbox.py", "    if os.listdir(evidence):\n", "    if False:\n"),
    ("evidence not in ro mount", "sandbox.py", "        if _within(evidence, ro):", "        if False:"),
    ("evidence check by identity", "sandbox.py", "    target = _ident(parent)\n    p = child\n", "    target = parent\n    p = child\n"),
    ("probe plain name", "sandbox.py", "if probe is not None and (os.path.basename(probe) != probe or probe.startswith(\".\")):",
     "if False:"),
    ("locks run first", "sandbox.py", 'image, "-I", "/harness/locks.py"]', 'image, "-I"]'),
    ("base pinned check", "sandbox.py", "return bool(BASE_PIN.search(dockerfile_text))", "return True"),
    ("control must open", "sandbox.py", 'and {"loopback-only", "no-route-out"} <= ctrl_open', ""),
    ("symlinks not followed", "sandbox.py", '                rows.append({"path": rel, "symlink": os.readlink(p)})\n',
     '                rows.append({"path": rel})\n'),
    ("record write-once", "sandbox.py", "os.O_WRONLY | os.O_CREAT | os.O_EXCL", "os.O_WRONLY | os.O_CREAT | os.O_TRUNC"),
    ("timeout kills", "sandbox.py", '            _docker("kill", name, timeout=30)\n', "            pass\n"),
    ("capture clipped", "sandbox.py", "return s if len(b) <= MAX_CAPTURE else", "return s if True else"),
    ("sharing unknown = worst", "sandbox.py", 'cfg.get("machine.docker.isolated", "false") != "true"',
     'cfg.get("machine.docker.isolated", "true") != "true"'),
    ("daemon down reported", "sandbox.py", "    if up is None or up.returncode != 0:\n", "    if False:\n"),
    ("private-first: public refused", "sandbox.py", '    if vis != "PRIVATE":\n        raise Refused', '    if False:\n        raise Refused'),
    ("private-first: run guarded", "sandbox.py", "    private_destination(evidence)\n", ""),
    ("private-first: check guarded", "sandbox.py", "    private_destination(workdir)\n", ""),
    ("lock: not root", "locks.py", "uid != 0 and euid != 0", "uid != 0"),
    ("lock: CapBnd", "locks.py", 'and hexzero("CapBnd")', ""),
    ("lock: NoNewPrivs", "locks.py", 'st.get("NoNewPrivs") == "1"', "True"),
    ("lock: seccomp", "locks.py", 'st.get("Seccomp") == "2"', "True"),
    ("lock: loopback only", "locks.py", 'ifaces == ["lo"]', '"lo" in ifaces'),
    ("lock: no route out", "locks.py", "udp_error is not None,", "True,"),
    ("lock: read-only mounts", "locks.py", 'opts is not None and "ro" in opts,', "opts is not None,"),
    ("lock: shadow mount wins", "locks.py", "            out[point] = set(parts[3].split(\",\"))",
     "            out.setdefault(point, set(parts[3].split(\",\")))"),
    ("lock: docker socket", "locks.py", '("no-docker-socket", not sockets_present,', '("no-docker-socket", True,'),
    ("lock: open blocks probe", "locks.py", "    if not ok:\n        return LOCKED\n", ""),
    ("lock: probe isolated", "locks.py", '[sys.executable, "-I", *argv]', "[sys.executable, *argv]"),
]


def suite(d):
    return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", HERE], cwd=SRC,
                          capture_output=True, text=True, timeout=300, env={**os.environ, "SANDBOX_DIR": d})


def main():
    with tempfile.TemporaryDirectory() as t:
        ctl = os.path.join(t, "control")
        shutil.copytree(SRC, ctl, ignore=shutil.ignore_patterns("tests", "__pycache__"))
        r = suite(ctl)
        if r.returncode != 0:
            print("CONTROL FAILED: the unmutated copy is red; fix that first\n" + r.stderr[-2000:])
            return 1
    print("control  unmutated copy is green")
    survivors = 0
    for name, fname, old, new in MUTANTS:
        with open(os.path.join(SRC, fname), encoding="utf-8") as fh:
            src = fh.read()
        if src.count(old) != 1:
            print(f"BROKEN   {name}: text found {src.count(old)} times in {fname}")
            survivors += 1
            continue
        with tempfile.TemporaryDirectory() as t:
            d = os.path.join(t, "m")
            shutil.copytree(SRC, d, ignore=shutil.ignore_patterns("tests", "__pycache__"))
            with open(os.path.join(d, fname), "w", encoding="utf-8") as fh:
                fh.write(src.replace(old, new))
            killed = suite(d).returncode != 0
        survivors += not killed
        print(f"{'killed ' if killed else 'SURVIVED'} {name}")
    print(f"{len(MUTANTS) - survivors}/{len(MUTANTS)} mutants killed")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
