"""Runs INSIDE the sandbox container, before any specimen code.

    python3 -I /harness/locks.py [PROBE [ARGS...]]

Proves every lock is closed, from the inside, and prints one line:

    LOCKS {"ok": true, "locks": [[name, ok, detail], ...]}

If every lock is closed and a PROBE is given, it replaces itself with
`python3 -I PROBE ARGS...` in the same process (os.execv), so the probe runs
under exactly the conditions that were just checked. If any lock is open it
exits 3 and the probe never starts.

The checks read what the kernel says about this process (/proc/self/status,
/proc/self/mounts, /sys/class/net), not what the docker command line asked for:
a flag that was silently ignored shows up here as an open lock.

Stdlib only; no imports from the harness directory (run with -I).
"""
import json
import os
import socket
import sys

READ_ONLY_MOUNTS = ("/", "/specimen", "/harness", "/probe")
WRITABLE_MOUNTS = ("/evidence",)
DOCKER_SOCKETS = ("/var/run/docker.sock", "/run/docker.sock", "/run/containerd/containerd.sock")
LOCKED = 3


def status_fields(text):
    out = {}
    for line in text.splitlines():
        k, sep, v = line.partition(":")
        if sep:
            out[k.strip()] = v.strip()
    return out


def mount_options(text):
    """Map mount point -> option set, from /proc/self/mounts. The last entry
    for a mount point wins (later mounts shadow earlier ones)."""
    out = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 4:
            point = parts[1].replace("\\040", " ")
            out[point] = set(parts[3].split(","))
    return out


def check(status_text, mounts_text, net_ifaces, uid, euid, sockets_present, udp_error):
    """Pure: every input is data, so tests can feed a container that lies.
    Returns [(lock, ok, detail)]; ok is a bool."""
    st = status_fields(status_text)
    mounts = mount_options(mounts_text)
    locks = []

    locks.append(("not-root", uid != 0 and euid != 0, f"uid={uid} euid={euid}"))

    def hexzero(key):
        v = st.get(key)
        try:
            return v is not None and int(v, 16) == 0
        except ValueError:
            return False
    locks.append(("no-capabilities", hexzero("CapEff") and hexzero("CapPrm") and hexzero("CapBnd"),
                  f"CapEff={st.get('CapEff')} CapPrm={st.get('CapPrm')} CapBnd={st.get('CapBnd')}"))
    locks.append(("no-new-privileges", st.get("NoNewPrivs") == "1", f"NoNewPrivs={st.get('NoNewPrivs')}"))
    locks.append(("seccomp-filter", st.get("Seccomp") == "2", f"Seccomp={st.get('Seccomp')}"))

    ifaces = sorted(net_ifaces)
    locks.append(("loopback-only", ifaces == ["lo"], "interfaces=" + ",".join(ifaces)))
    # A UDP connect sends nothing; with no route it fails at once. Any success
    # means a route out exists, whatever /sys says.
    locks.append(("no-route-out", udp_error is not None, f"udp connect: {udp_error or 'succeeded'}"))

    for point in READ_ONLY_MOUNTS:
        opts = mounts.get(point)
        locks.append((f"read-only {point}", opts is not None and "ro" in opts,
                      "missing" if opts is None else ",".join(sorted(opts & {"ro", "rw"}))))
    for point in WRITABLE_MOUNTS:
        opts = mounts.get(point)
        locks.append((f"mounted {point}", opts is not None and "rw" in opts,
                      "missing" if opts is None else ",".join(sorted(opts & {"ro", "rw"}))))

    locks.append(("no-docker-socket", not sockets_present, ",".join(sockets_present) or "none"))
    return locks


def gather():
    def read(path):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                return fh.read()
        except OSError:
            return ""
    try:
        ifaces = os.listdir("/sys/class/net")
    except OSError:
        ifaces = []
    udp_error = None
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))   # TEST-NET-1: never routed, never answered
    except OSError as e:
        udp_error = e.strerror or str(e)
    finally:
        s.close()
    present = [p for p in DOCKER_SOCKETS if os.path.lexists(p)]
    return check(read("/proc/self/status"), read("/proc/self/mounts"), ifaces,
                 os.getuid(), os.geteuid(), present, udp_error)


def main(argv):
    locks = gather()
    ok = all(l[1] for l in locks)
    print("LOCKS " + json.dumps({"ok": ok, "locks": [list(l) for l in locks]}, sort_keys=True), flush=True)
    if not ok:
        return LOCKED
    if argv:
        os.execv(sys.executable, [sys.executable, "-I", *argv])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
