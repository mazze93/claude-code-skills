#!/usr/bin/env -S python3 -I
"""harvest-moon sandbox: run a probe against specimen code in a container that
has no network, no privileges and nothing of ours to read.

    sandbox.py limits
    sandbox.py self-test
    sandbox.py pull [--resolve TAG]       # base image by the Dockerfile's digest
    sandbox.py build                      # offline, from the pulled base
    sandbox.py check                      # locks closed; a control proves they can open
    sandbox.py run SPECIMEN --probe FILE --evidence DIR [-- ARGS...]

SPECIMEN is a quarantined specimen directory (harvest-moon's DIR/specimen).
FILE is a probe script of ours. DIR must not exist yet; the container may
write into it, and nothing else of ours is writable.

Every `docker run` this tool makes is built by plan(), one function, so every
guard can be tested without docker. Inside, locks.py proves the locks from
the kernel's side before the probe starts. Each stage prints one
`STAGE sandbox-<name>: <result>` line and writes its record next to the
evidence as <DIR>.run.json (write-once).
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import uuid

VERSION = "0.1.0"
HERE = os.path.dirname(os.path.abspath(__file__))
TAG = f"harvest-moon-sandbox:{VERSION}"
IMAGE_ID = re.compile(r"^sha256:[0-9a-f]{64}$")
BASE_PIN = re.compile(r"^FROM\s+\S+@sha256:[0-9a-f]{64}\s*$", re.M)
UNSAFE_PATH = re.compile(r"[,\"'\n\r\x00=]")   # --mount is CSV: a comma would add options
TIMEOUT = 120
# Every docker call uses this empty client config: no credential helpers, no
# registry logins, nothing from ~/.docker is read. Pulls are anonymous.
CLIENT_CONFIG = os.path.join(HERE, "docker-client")
BASE_REF = re.compile(r"^FROM\s+(\S+@sha256:[0-9a-f]{64})\s*$", re.M)
MAX_CAPTURE = 64 << 10

# The fixed part of every run. Kept as one constant so tests and the mutation
# check can see each flag.
FLAGS = (
    "--rm",
    "--pull", "never",                       # never fetch; run only what is local
    "--network", "none",
    "--read-only",
    "--cap-drop", "ALL",
    "--security-opt", "no-new-privileges=true",
    "--user", "10001:10001",
    "--pids-limit", "64",
    "--memory", "256m", "--memory-swap", "256m",
    "--cpus", "1",
    "--ulimit", "nofile=256:256",
    "--ulimit", "fsize=16777216:16777216",    # 16 MiB per file written
    "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=16m",
    "--hostname", "sandbox",
    "--no-healthcheck",
    "--env", "PYTHONDONTWRITEBYTECODE=1",
    "--env", "HOME=/tmp",
    "--workdir", "/tmp",
    "--entrypoint", "python3",
)

LIMITS = """\
harvest-moon sandbox {v}: what it is and is not

STRONG AT
- Running a probe with no network (--network none, verified from inside:
  only loopback, no route out), as uid 10001 with every capability dropped,
  no-new-privileges, docker's default seccomp filter, a read-only root, and
  caps on processes, memory, CPU, open files and file size.
- Mounting only what the run needs: the specimen and our harness read-only,
  one fresh evidence directory writable. No home directory, no docker socket.
- Refusing to run unless the image is a content address (sha256:...), the
  Dockerfile's base is pinned by digest, and locks.py reports every lock shut.
- A control in `check`: the same lock check run with networking left on must
  report the network lock open. A check that can't fail proves nothing.

BLIND TO / NOT A DEFENCE AGAINST
- Kernel exploits. Every OrbStack container shares one Linux VM kernel. This
  isolates ordinary hostile code, not a kernel 0-day. And an escape lands in
  a VM that, by OrbStack's default (machine.docker.isolated: false), sees the
  Mac's /Users: that is how our bind mounts work at all. So an escape is
  probably an escape to the home folder, not to a throwaway VM. `check`
  records OrbStack's sharing state and warns when it is the default.
- Run only specimens worth this risk: code we have already read, whose
  attack surface is the thing we are measuring. Never an unread binary.
- Anything that needs macOS or Ableton Live. Live's modules are stubbed by the
  probe, so what a stubbed run shows is weaker evidence than a real one.
- Denial of the evidence directory: the probe can fill it up to the file-size
  cap per file. Read evidence as untrusted data; symlinks in it are recorded,
  never followed.
- Docker itself. Whoever can talk to the docker daemon already controls this.
- Whether a real browser would deliver a request. That's a different probe.
""".format(v=VERSION)


class Refused(Exception):
    pass


def _ident(path):
    st = os.stat(path)
    return st.st_dev, st.st_ino


def _within(child, parent):
    """child is parent or below it, by (device, inode) along child's ancestry."""
    target = _ident(parent)
    p = child
    while True:
        if _ident(p) == target:
            return True
        up = os.path.dirname(p)
        if up == p:
            return False
        p = up


def _holds_home(real):
    """True if `real` is / or the home directory or any ancestor of it,
    judged by (device, inode) so case or spelling can't disguise it."""
    target = _ident(real)
    p = os.path.realpath(os.path.expanduser("~"))
    while True:
        if _ident(p) == target:
            return True
        parent = os.path.dirname(p)
        if parent == p:
            return False
        p = parent


def _real_dir(path, what):
    if UNSAFE_PATH.search(path):
        raise Refused(f"{what}: path has a character --mount would misread: {path!r}")
    real = os.path.realpath(path)
    if not os.path.isdir(real):
        raise Refused(f"{what}: not a directory: {path}")
    # Compare identities, not strings: APFS is case-insensitive, so "/USERS" is
    # /Users and realpath() keeps the case it was given. Found by harvesting
    # Dependabot alert GHSA-r3h5-4585-7x3w (Astro, case-variant path read).
    if _holds_home(real):
        raise Refused(f"{what}: refuses to mount {real} (it is, or holds, the home directory)")
    if any(os.path.lexists(os.path.join(real, s)) for s in ("docker.sock", ".docker")):
        raise Refused(f"{what}: refuses a directory holding docker state: {real}")
    return real


def plan(image, specimen, harness, probe_dir, evidence, probe=None, args=(), name=None):
    """Build the docker argv. Pure apart from path checks; raises Refused."""
    if not IMAGE_ID.match(image or ""):
        raise Refused(f"image must be a content address sha256:<64 hex>, got {image!r}")
    specimen = _real_dir(specimen, "specimen")
    harness = _real_dir(harness, "harness")
    probe_dir = _real_dir(probe_dir, "probe dir")
    evidence = _real_dir(evidence, "evidence")
    if os.listdir(evidence):
        raise Refused(f"evidence: must start empty: {evidence}")
    for ro in (specimen, harness, probe_dir):
        if _within(evidence, ro):
            raise Refused(f"evidence: inside a read-only mount ({ro}); it would be writable")
    if probe is not None and (os.path.basename(probe) != probe or probe.startswith(".")):
        raise Refused(f"probe must be a plain file name inside the probe dir, got {probe!r}")
    argv = ["docker", "run", "--name", name or f"hm-sandbox-{uuid.uuid4().hex[:12]}", *FLAGS,
            "--mount", f"type=bind,source={specimen},target=/specimen,readonly",
            "--mount", f"type=bind,source={harness},target=/harness,readonly",
            "--mount", f"type=bind,source={probe_dir},target=/probe,readonly",
            "--mount", f"type=bind,source={evidence},target=/evidence",
            image, "-I", "/harness/locks.py"]
    if probe is not None:
        argv += [f"/probe/{probe}", *args]
    return argv


def base_pinned(dockerfile_text):
    return bool(BASE_PIN.search(dockerfile_text))


def parse_locks(stdout):
    for line in stdout.splitlines():
        if line.startswith("LOCKS "):
            try:
                return json.loads(line[6:])
            except ValueError:
                return None
    return None


def evidence_listing(root):
    """Hash what the container left, without following anything it planted."""
    rows = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for n in sorted(dirnames + filenames):
            p = os.path.join(dirpath, n)
            rel = os.path.relpath(p, root)
            st = os.lstat(p)
            if os.path.islink(p):
                rows.append({"path": rel, "symlink": os.readlink(p)})
            elif os.path.isfile(p):
                h = hashlib.sha256()
                with open(p, "rb") as fh:
                    for chunk in iter(lambda: fh.read(1 << 16), b""):
                        h.update(chunk)
                rows.append({"path": rel, "bytes": st.st_size, "sha256": h.hexdigest()})
        dirnames.sort()
    return sorted(rows, key=lambda r: r["path"])


_HOST = []


def docker_env():
    """Empty client config, plus the daemon endpoint of the current context
    (context metadata only; credentials are never read)."""
    env = {**os.environ, "DOCKER_CONFIG": CLIENT_CONFIG}
    if "DOCKER_HOST" not in os.environ:
        if not _HOST:
            r = subprocess.run(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
                               capture_output=True, text=True, timeout=30)
            _HOST.append(r.stdout.strip() if r.returncode == 0 else "")
        if _HOST[0]:
            env["DOCKER_HOST"] = _HOST[0]
    return env


def _docker(*args, timeout=60):
    return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout, env=docker_env())


def image_id(ref=TAG):
    # A stopped daemon must not read as a missing image (found dogfooding: OrbStack
    # had stopped, and "run build first" would have sent us the wrong way).
    try:
        up = _docker("version", "--format", "{{.Server.Version}}", timeout=20)
    except (OSError, subprocess.SubprocessError):
        up = None
    if up is None or up.returncode != 0:
        raise Refused("docker daemon not reachable; on this Mac start OrbStack with `open -g -a OrbStack`")
    r = _docker("image", "inspect", "--format", "{{.Id}}", ref)
    iid = r.stdout.strip()
    if r.returncode != 0 or not IMAGE_ID.match(iid):
        raise Refused(f"image {ref} not present locally; run `sandbox.py build` first")
    return iid


def _clip(s):
    b = s.encode("utf-8", "replace")
    return s if len(b) <= MAX_CAPTURE else b[:MAX_CAPTURE].decode("utf-8", "replace") + "\n[clipped]"


def execute(argv, timeout=TIMEOUT):
    name = argv[argv.index("--name") + 1]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, env=docker_env())
        return {"exit": r.returncode, "stdout": _clip(r.stdout), "stderr": _clip(r.stderr), "timed_out": False}
    except subprocess.TimeoutExpired as e:
        try:
            _docker("kill", name, timeout=30)
        except (OSError, subprocess.SubprocessError):
            pass
        out = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return {"exit": None, "stdout": _clip(out), "stderr": "", "timed_out": True}


def write_record(evidence, record):
    path = evidence.rstrip("/") + ".run.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(record, indent=2, sort_keys=True) + "\n")
    return path


# -- stages ----------------------------------------------------------------------

def pull(resolve=None):
    """Pull the base by the digest the Dockerfile pins. --resolve TAG instead
    pulls a tag once and prints the digest to pin (the first pin, or a bump)."""
    with open(os.path.join(HERE, "Dockerfile"), encoding="utf-8") as fh:
        text = fh.read()
    ref = resolve or (BASE_REF.search(text).group(1) if BASE_REF.search(text) else None)
    if not ref:
        raise Refused("Dockerfile base is not pinned by digest; use --resolve TAG to find the digest")
    r = _docker("pull", ref, timeout=600)
    if r.returncode != 0:
        print(r.stderr[-2000:], file=sys.stderr)
        print(f"STAGE sandbox-pull: failed for {ref}")
        return 1
    digests = _docker("image", "inspect", "--format", "{{json .RepoDigests}}", ref).stdout.strip()
    print(f"STAGE sandbox-pull: ok, {ref} -> {digests}")
    return 0


def build():
    with open(os.path.join(HERE, "Dockerfile"), encoding="utf-8") as fh:
        text = fh.read()
    if not base_pinned(text):
        raise Refused("Dockerfile base image is not pinned by digest")
    # --network none: the build's RUN steps get no network either.
    r = subprocess.run(["docker", "build", "--network", "none", "--pull=false", "-t", TAG, HERE],
                       capture_output=True, text=True, timeout=600, env=docker_env())
    if r.returncode != 0:
        print(r.stderr[-3000:], file=sys.stderr)
        print("STAGE sandbox-build: failed")
        return 1
    print(f"STAGE sandbox-build: ok, {TAG} = {image_id()}")
    return 0


def check_verdict(locked, ctrl):
    """The locked run must report every lock shut AND the control (network
    left on) must report the network locks open. Either alone proves nothing."""
    ctrl_open = {l[0] for l in (ctrl or {}).get("locks", []) if not l[1]}
    ok = (locked or {}).get("ok") is True and {"loopback-only", "no-route-out"} <= ctrl_open
    return ok, ctrl_open


def orbstack_sharing():
    """What OrbStack's docker VM can see of the Mac, from `orb config show`.
    None when orb is absent (CI, plain Linux docker)."""
    try:
        r = subprocess.run(["orb", "config", "show"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return sharing_from_config(r.stdout)


def sharing_from_config(text):
    cfg = {}
    for line in text.splitlines():
        k, sep, v = line.partition(":")
        if sep and k.strip() in ("machine.docker.isolated", "machine.docker.mounts", "mount_hide_shared"):
            cfg[k.strip()] = v.strip()
    whole_mac = cfg.get("machine.docker.isolated", "false") != "true"
    return {"config": cfg, "vm_sees_whole_mac": whole_mac}


# -- private-first destinations --------------------------------------------------
# Records about third-party code (leads above all) are security research. They go
# to a private repo first; a public repo only after disclosure is settled (house
# style rule 15). This guard exists because harvest records were once committed to
# the public claude-code-skills by hand, against that rule (2026-12-12).

_GITHUB_REMOTE = re.compile(r"github\.com[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$")


def _cmd(argv, timeout=30):
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout)


def _git_top(path):
    p = os.path.realpath(path)
    while True:
        if os.path.exists(os.path.join(p, ".git")):
            return p
        up = os.path.dirname(p)
        if up == p:
            return None
        p = up


def private_destination(out, run=None):
    """Return where `out` lives, or refuse: outside git is fine; inside git only a
    repo GitHub reports as PRIVATE. Unknown visibility is refused."""
    run = run or _cmd
    probe = out
    while probe and not os.path.exists(probe):
        probe = os.path.dirname(os.path.abspath(probe))
    top = _git_top(probe or ".")
    if top is None:
        return "outside git"
    r = run(["git", "-C", top, "remote", "get-url", "origin"])
    m = _GITHUB_REMOTE.search(r.stdout.strip()) if r.returncode == 0 else None
    if not m:
        raise Refused(f"refusing {out}: {top} has no GitHub origin, so it can't be confirmed private")
    v = run(["gh", "repo", "view", m.group(1), "--json", "visibility", "-q", ".visibility"])
    vis = v.stdout.strip() if v.returncode == 0 else ""
    if vis != "PRIVATE":
        raise Refused(f"refusing {out}: {m.group(1)} is {vis or 'of unknown visibility'}; "
                         "third-party research goes to a private repo first")
    return f"private repo {m.group(1)}"


def check(workdir):
    """Locks closed under the real plan, and the control: the same check with
    networking left on must see the network locks open."""
    private_destination(workdir)
    iid = image_id()
    os.makedirs(workdir, exist_ok=True)
    results = {}
    for label in ("locked", "control-network-on"):
        ev = os.path.join(workdir, label)
        os.mkdir(ev)
        argv = plan(iid, HERE, HERE, HERE, ev)
        if label == "control-network-on":
            i = argv.index("--network")
            argv[i + 1] = "bridge"
        r = execute(argv, timeout=60)
        results[label] = {"argv": argv, **r, "locks": parse_locks(r["stdout"])}
    locked = results["locked"]["locks"] or {}
    ok, ctrl_open = check_verdict(locked, results["control-network-on"]["locks"])
    sharing = orbstack_sharing()
    rec = {"stage": "check", "version": VERSION, "image": iid, "ok": ok, "runs": results,
           "orbstack_sharing": sharing}
    write_record(os.path.join(workdir, "check"), rec)
    print(f"STAGE sandbox-check: {'ok' if ok else 'FAILED'}, locked run "
          f"{'all shut' if locked.get('ok') else 'OPEN'}, control saw {sorted(ctrl_open) or 'nothing open'}")
    if sharing and sharing["vm_sees_whole_mac"]:
        print("! warning: OrbStack's docker VM shares the whole Mac (machine.docker.isolated is not true); "
              "a kernel escape would reach /Users. See `sandbox.py limits`.")
    return 0 if ok else 1


def run(specimen, probe_path, evidence, args):
    private_destination(evidence)
    iid = image_id()
    if os.path.lexists(evidence):
        raise Refused(f"evidence: must not exist yet: {evidence}")
    probe_path = os.path.realpath(probe_path)
    if not os.path.isfile(probe_path):
        raise Refused(f"probe not found: {probe_path}")
    os.makedirs(evidence)
    argv = plan(iid, specimen, HERE, os.path.dirname(probe_path), evidence,
                probe=os.path.basename(probe_path), args=args)
    with open(probe_path, "rb") as fh:
        probe_sha = hashlib.sha256(fh.read()).hexdigest()
    r = execute(argv)
    locks = parse_locks(r["stdout"])
    rec = {"stage": "run", "version": VERSION, "image": iid, "probe": probe_path, "probe_sha256": probe_sha,
           "argv": argv, **r, "locks": locks, "evidence": evidence_listing(evidence)}
    path = write_record(evidence, rec)
    shut = bool(locks and locks.get("ok"))
    print(f"STAGE sandbox-run: exit {r['exit']}{' (timed out)' if r['timed_out'] else ''}, "
          f"locks {'all shut' if shut else 'OPEN or missing: probe did not run'}, record {path}")
    return 0 if shut and r["exit"] == 0 else 1


def self_test():
    """No docker needed: the plan's guards, checked against throwaway dirs."""
    import tempfile
    bad = 0
    iid = "sha256:" + "a" * 64
    with tempfile.TemporaryDirectory() as t:
        d = {k: os.path.join(t, k) for k in ("spec", "harn", "prb", "ev")}
        for p in d.values():
            os.mkdir(p)
        argv = plan(iid, d["spec"], d["harn"], d["prb"], d["ev"], probe="p.py")
        cases = [
            ("network none", argv[argv.index("--network") + 1] == "none"),
            ("caps dropped", "--cap-drop" in argv and argv[argv.index("--cap-drop") + 1] == "ALL"),
            ("non-root", argv[argv.index("--user") + 1] == "10001:10001"),
            ("specimen read-only", any(a.endswith("target=/specimen,readonly") for a in argv)),
            ("locks run first", argv[-2:] == ["/harness/locks.py", "/probe/p.py"]),
        ]
        for label, fn in [
            ("tag refused", lambda: plan("python:3.11-slim", d["spec"], d["harn"], d["prb"], d["ev"])),
            ("home refused", lambda: plan(iid, os.path.expanduser("~"), d["harn"], d["prb"], d["ev"])),
            ("comma refused", lambda: plan(iid, d["spec"] + ",readonly=false", d["harn"], d["prb"], d["ev"])),
        ]:
            try:
                fn()
                cases.append((label, False))
            except Refused:
                cases.append((label, True))
    for label, ok in cases:
        if not ok:
            bad += 1
            print(f"FAIL {label}")
    print(f"STAGE sandbox-self-test: {'ok' if not bad else f'{bad} failure(s)'}, {len(cases)} plan checks")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sandbox.py", description=(__doc__ or "").split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("limits")
    sub.add_parser("self-test")
    sub.add_parser("build")
    pl = sub.add_parser("pull"); pl.add_argument("--resolve", metavar="TAG")
    c = sub.add_parser("check"); c.add_argument("--out", required=True, help="new directory for the check record")
    r = sub.add_parser("run"); r.add_argument("specimen"); r.add_argument("--probe", required=True)
    r.add_argument("--evidence", required=True); r.add_argument("args", nargs="*")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "limits":
            print(LIMITS, end="")
            return 0
        if a.cmd == "self-test":
            return self_test()
        if a.cmd == "pull":
            return pull(a.resolve)
        if a.cmd == "build":
            return build()
        if a.cmd == "check":
            if os.path.lexists(a.out):
                raise Refused(f"check: --out must not exist yet: {a.out}")
            return check(a.out)
        return run(a.specimen, a.probe, a.evidence, a.args)
    except Refused as e:
        print(f"STAGE sandbox-{a.cmd}: refused: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
