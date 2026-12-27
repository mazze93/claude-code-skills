"""Tests for the harvest-moon sandbox. No docker needed. From incubator/harvest-moon/sandbox:
    python3 -m unittest discover -s tests -v
    python3 -I tests/mutation_check.py
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SANDBOX_DIR = os.environ.get("SANDBOX_DIR", os.path.dirname(HERE))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SANDBOX_DIR, name + ".py"))
    assert spec and spec.loader, name
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sb = load("sandbox")
lk = load("locks")

GOOD_STATUS = "Name:\tpython3\nNoNewPrivs:\t1\nSeccomp:\t2\nCapPrm:\t0000000000000000\n" \
              "CapEff:\t0000000000000000\nCapBnd:\t0000000000000000\n"
GOOD_MOUNTS = "\n".join([
    "overlay / overlay ro,relatime 0 0",
    "/dev/vda1 /specimen ext4 ro,relatime 0 0",
    "/dev/vda1 /harness ext4 ro,relatime 0 0",
    "/dev/vda1 /probe ext4 ro,relatime 0 0",
    "/dev/vda1 /evidence ext4 rw,relatime 0 0",
    "tmpfs /tmp tmpfs rw,nosuid,nodev,noexec 0 0",
])
IID = "sha256:" + "b" * 64


def good(**over):
    kw = dict(status_text=GOOD_STATUS, mounts_text=GOOD_MOUNTS, net_ifaces=["lo"], uid=10001, euid=10001,
              sockets_present=[], udp_error="Network is unreachable")
    kw.update(over)
    return lk.check(**kw)


def opened(locks):
    return {l[0] for l in locks if not l[1]}


class Locks(unittest.TestCase):
    def test_all_shut(self):
        self.assertEqual(opened(good()), set())

    def test_root(self):
        self.assertEqual(opened(good(uid=0, euid=0)), {"not-root"})
        self.assertEqual(opened(good(euid=0)), {"not-root"})

    def test_capabilities(self):
        for key in ("CapEff", "CapPrm", "CapBnd"):
            st = GOOD_STATUS.replace(f"{key}:\t0000000000000000", f"{key}:\t00000000a80425fb")
            self.assertEqual(opened(good(status_text=st)), {"no-capabilities"}, key)
        self.assertEqual(opened(good(status_text="NoNewPrivs:\t1\nSeccomp:\t2\n")), {"no-capabilities"})

    def test_no_new_privs_and_seccomp(self):
        self.assertEqual(opened(good(status_text=GOOD_STATUS.replace("NoNewPrivs:\t1", "NoNewPrivs:\t0"))),
                         {"no-new-privileges"})
        self.assertEqual(opened(good(status_text=GOOD_STATUS.replace("Seccomp:\t2", "Seccomp:\t0"))),
                         {"seccomp-filter"})

    def test_network(self):
        self.assertEqual(opened(good(net_ifaces=["lo", "eth0"])), {"loopback-only"})
        self.assertEqual(opened(good(udp_error=None)), {"no-route-out"})

    def test_mounts(self):
        self.assertEqual(opened(good(mounts_text=GOOD_MOUNTS.replace("overlay / overlay ro", "overlay / overlay rw"))),
                         {"read-only /"})
        no_spec = "\n".join(l for l in GOOD_MOUNTS.splitlines() if " /specimen " not in l)
        self.assertEqual(opened(good(mounts_text=no_spec)), {"read-only /specimen"})
        shadow = GOOD_MOUNTS + "\n/dev/vda1 /specimen ext4 rw,relatime 0 0"
        self.assertEqual(opened(good(mounts_text=shadow)), {"read-only /specimen"})
        no_ev = "\n".join(l for l in GOOD_MOUNTS.splitlines() if " /evidence " not in l)
        self.assertEqual(opened(good(mounts_text=no_ev)), {"mounted /evidence"})

    def test_docker_socket(self):
        self.assertEqual(opened(good(sockets_present=["/var/run/docker.sock"])), {"no-docker-socket"})

    def test_open_lock_never_execs_probe(self):
        with mock.patch.object(lk, "gather", return_value=good(uid=0)), \
             mock.patch.object(lk.os, "execv") as ex, mock.patch("sys.stdout"):
            self.assertEqual(lk.main(["/probe/p.py"]), lk.LOCKED)
        ex.assert_not_called()

    def test_shut_locks_exec_probe_isolated(self):
        with mock.patch.object(lk, "gather", return_value=good()), \
             mock.patch.object(lk.os, "execv") as ex, mock.patch("sys.stdout"):
            lk.main(["/probe/p.py", "x"])
        ex.assert_called_once_with(sys.executable, [sys.executable, "-I", "/probe/p.py", "x"])


class Plan(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = {k: os.path.join(self.t.name, k) for k in ("spec", "harn", "prb", "ev")}
        for p in self.d.values():
            os.mkdir(p)

    def tearDown(self):
        self.t.cleanup()

    def plan(self, **over):
        kw = dict(image=IID, specimen=self.d["spec"], harness=self.d["harn"], probe_dir=self.d["prb"],
                  evidence=self.d["ev"], probe="p.py")
        kw.update(over)
        return sb.plan(**kw)

    def flag(self, argv, f):
        return argv[argv.index(f) + 1]

    def test_fixed_flags(self):
        a = self.plan()
        self.assertEqual(self.flag(a, "--network"), "none")
        self.assertEqual(self.flag(a, "--cap-drop"), "ALL")
        self.assertEqual(self.flag(a, "--security-opt"), "no-new-privileges=true")
        self.assertEqual(self.flag(a, "--user"), "10001:10001")
        self.assertEqual(self.flag(a, "--pull"), "never")
        self.assertEqual(self.flag(a, "--pids-limit"), "64")
        self.assertEqual(self.flag(a, "--memory"), self.flag(a, "--memory-swap"))
        self.assertIn("--read-only", a)
        self.assertIn("--rm", a)
        self.assertIn("noexec", self.flag(a, "--tmpfs"))

    def test_mounts(self):
        a = self.plan()
        mounts = [a[i + 1] for i, x in enumerate(a) if x == "--mount"]
        ro = {m.split("target=")[1].split(",")[0] for m in mounts if m.endswith(",readonly")}
        rw = {m.split("target=")[1] for m in mounts if not m.endswith(",readonly")}
        self.assertEqual(ro, {"/specimen", "/harness", "/probe"})
        self.assertEqual(rw, {"/evidence"})
        self.assertFalse(any("docker.sock" in x for x in a))

    def test_locks_before_probe(self):
        a = self.plan(args=("--case", "1"))
        i = a.index(IID)
        self.assertEqual(a[i:], [IID, "-I", "/harness/locks.py", "/probe/p.py", "--case", "1"])
        self.assertEqual(self.flag(a, "--entrypoint"), "python3")

    def refused(self, **over):
        with self.assertRaises(sb.Refused):
            self.plan(**over)

    def test_image_must_be_content_address(self):
        self.refused(image="python:3.11-slim")
        self.refused(image="sha256:" + "b" * 63)
        self.refused(image="sha256:" + "B" * 64)

    def test_home_and_its_parents_refused(self):
        home = os.path.expanduser("~")
        self.refused(specimen=home)
        self.refused(specimen=os.path.dirname(home))
        self.refused(specimen="/")
        self.refused(harness=home)

    def test_case_variant_of_home_refused(self):
        # GHSA-r3h5 variant: a case-insensitive filesystem makes /USERS == /Users.
        home = os.path.expanduser("~")
        for p in (home.upper(), os.path.dirname(home).upper(), home.swapcase()):
            if os.path.isdir(p):
                self.refused(specimen=p)

    def test_holds_home_by_identity(self):
        home = os.path.realpath(os.path.expanduser("~"))
        self.assertTrue(sb._holds_home(home))
        self.assertTrue(sb._holds_home("/"))
        self.assertFalse(sb._holds_home(self.d["spec"]))
        # Same folder, different spelling: works on case-sensitive Linux too (CI
        # found the case-only test skipped there and the identity mutant survived).
        self.assertTrue(sb._holds_home(home + "/."))
        self.assertTrue(sb._holds_home(os.path.dirname(home) + "/./"))

    def test_mount_syntax_injection_refused(self):
        # Real directories, so only the character check can refuse them.
        for bad in (",readonly=false", "=x", '"q', "\n"):
            d = os.path.join(self.t.name, "s" + bad)
            os.mkdir(d)
            self.refused(specimen=d)
            self.refused(evidence=d)

    def test_docker_state_refused(self):
        os.mkdir(os.path.join(self.d["spec"], ".docker"))
        self.refused()

    def test_evidence_rules(self):
        open(os.path.join(self.d["ev"], "old"), "w").close()
        self.refused()
        os.remove(os.path.join(self.d["ev"], "old"))
        inner = os.path.join(self.d["spec"], "ev")
        os.mkdir(inner)
        self.refused(evidence=inner)
        variant = os.path.join(self.d["spec"].swapcase(), "ev2")   # same dir on a case-insensitive fs
        if os.path.isdir(self.d["spec"].swapcase()):
            os.mkdir(variant)
            self.refused(evidence=variant)

    def test_probe_name(self):
        self.refused(probe="../p.py")
        self.refused(probe="sub/p.py")
        self.refused(probe=".hidden.py")

    def test_missing_dir_refused(self):
        self.refused(specimen=os.path.join(self.t.name, "nope"))


class Records(unittest.TestCase):
    def test_dockerfile_base_pinned(self):
        with open(os.path.join(SANDBOX_DIR, "Dockerfile"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertTrue(sb.base_pinned(text), "Dockerfile FROM must carry @sha256:<64 hex>")
        self.assertFalse(sb.base_pinned("FROM python:3.11-slim\n"))
        self.assertIsNone(re.search(r"(?im)^#\s*syntax\s*=", text), "no BuildKit frontend pull")
        self.assertNotIn("|| true", text, "a failed pip removal must fail the build")
        self.assertIn("USER 10001:10001", text)

    def test_parse_locks(self):
        self.assertEqual(sb.parse_locks('x\nLOCKS {"ok": true, "locks": []}\n'), {"ok": True, "locks": []})
        self.assertIsNone(sb.parse_locks("nothing"))
        self.assertIsNone(sb.parse_locks("LOCKS {bad"))

    def test_check_verdict_needs_control(self):
        shut = {"ok": True, "locks": []}
        ctrl = {"ok": False, "locks": [["loopback-only", False, ""], ["no-route-out", False, ""]]}
        self.assertTrue(sb.check_verdict(shut, ctrl)[0])
        self.assertFalse(sb.check_verdict(shut, {"ok": True, "locks": []})[0])   # control never opened
        self.assertFalse(sb.check_verdict({"ok": False, "locks": []}, ctrl)[0])
        self.assertFalse(sb.check_verdict(None, ctrl)[0])

    def test_evidence_listing_does_not_follow_symlinks(self):
        with tempfile.TemporaryDirectory() as t:
            with open(os.path.join(t, "a.json"), "w") as fh:
                fh.write("{}")
            os.symlink("/etc/passwd", os.path.join(t, "leak"))
            rows = sb.evidence_listing(t)
        self.assertEqual(rows[0]["path"], "a.json")
        self.assertEqual(rows[1], {"path": "leak", "symlink": "/etc/passwd"})

    def test_record_is_write_once(self):
        with tempfile.TemporaryDirectory() as t:
            ev = os.path.join(t, "ev")
            sb.write_record(ev, {"a": 1})
            with self.assertRaises(FileExistsError):
                sb.write_record(ev, {"a": 2})
            with open(ev + ".run.json") as fh:
                self.assertEqual(json.load(fh), {"a": 1})

    def test_timeout_reports_and_kills(self):
        argv = [sys.executable, "-c", "import time; time.sleep(5)", "--name", "hm-x"]
        with mock.patch.object(sb, "_docker") as d:
            r = sb.execute(argv, timeout=0.5)
        self.assertTrue(r["timed_out"])
        self.assertIsNone(r["exit"])
        d.assert_called_once_with("kill", "hm-x", timeout=30)

    def test_orbstack_sharing_default_is_flagged(self):
        self.assertTrue(sb.sharing_from_config("machine.docker.isolated: false\nmachine.docker.mounts: \n")
                        ["vm_sees_whole_mac"])
        self.assertTrue(sb.sharing_from_config("cpu: 1\n")["vm_sees_whole_mac"])   # unknown = assume worst
        self.assertFalse(sb.sharing_from_config("machine.docker.isolated: true\n")["vm_sees_whole_mac"])
        self.assertIn("/Users", sb.LIMITS)

    def test_stopped_daemon_is_not_a_missing_image(self):
        down = subprocess.CompletedProcess([], 1, "", "Cannot connect to the Docker daemon")
        with mock.patch.object(sb, "_docker", return_value=down):
            with self.assertRaisesRegex(sb.Refused, "daemon not reachable"):
                sb.image_id()

    def test_capture_is_clipped(self):
        self.assertTrue(sb._clip("x" * (sb.MAX_CAPTURE + 10)).endswith("[clipped]"))

    def test_self_test_passes(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(SANDBOX_DIR, "sandbox.py"), "self-test"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()


class PrivateFirst(unittest.TestCase):
    def test_run_and_check_refuse_public_evidence_before_docker(self):
        import subprocess as sp
        t = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, t, True)
        os.makedirs(os.path.join(t, ".git"))

        def public(argv, timeout=30):
            out = "https://github.com/o/pub.git\n" if argv[:2] == ["git", "-C"] else "PUBLIC\n"
            return sp.CompletedProcess(argv, 0, out, "")
        with mock.patch.object(sb, "_cmd", side_effect=public), \
             mock.patch.object(sb, "image_id", side_effect=AssertionError("docker touched first")):
            with self.assertRaises(sb.Refused):
                sb.run(t, __file__, os.path.join(t, "ev"), [])
            with self.assertRaises(sb.Refused):
                sb.check(os.path.join(t, "chk"))
