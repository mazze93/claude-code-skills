"""Tests for skills/token-provision/scripts/token_provision.py.

    python3 -m unittest discover -s scripts/tests

The property that matters most is that a secret value never reaches output or
argv, on any path: success, provider failure, a provider that echoes the token
back, and refusals. pass-cli, gh and HTTP are faked; nothing touches a vault.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "token-provision" / "scripts"))
import token_provision as tp  # noqa: E402

TOKEN = "cfut_SECRETVALUE_0123456789abcdefghijklmnopqrstuv"
ACCOUNT = "acct0123456789abcdef0123456789ab"


class Fake:
    """Records every argv and stdin; answers like pass-cli and gh would."""

    def __init__(self, live=True, echo_token=False, secret_set_changes=True):
        self.calls: list = []
        self.live = live
        self.echo_token = echo_token
        self.secret_ts = ["2026-10-16T12:37:36Z"]
        self.changes = secret_set_changes
        self.vaults = {"Src": ["svc deploy"], "Deprecated": []}

    def run(self, argv, stdin=None):
        self.calls.append((list(argv), stdin))
        ok = lambda out="": subprocess.CompletedProcess(argv, 0, out, "")
        if argv[:3] == ["pass-cli", "item", "view"] and "--field" in argv:
            f = argv[argv.index("--field") + 1]
            return ok({"password": TOKEN, "username": ACCOUNT}[f] + "\n")
        if argv[:3] == ["pass-cli", "vault", "list"]:
            return ok(json.dumps({"vaults": [{"name": n} for n in self.vaults]}))
        if argv[:3] == ["pass-cli", "item", "list"]:
            return ok(json.dumps({"items": [{"content": {"title": t}} for t in self.vaults[argv[3]]]}))
        if argv[:3] == ["pass-cli", "item", "move"]:
            src = argv[argv.index("--from-vault-name") + 1]
            dst = argv[argv.index("--to-vault-name") + 1]
            item = argv[argv.index("--item-title") + 1]
            self.vaults[src].remove(item)
            self.vaults[dst].append(item)
            return ok("moved-id")
        if argv[:3] == ["gh", "secret", "list"]:
            return ok(json.dumps([{"name": "CF_TOKEN", "updatedAt": self.secret_ts[-1]}]))
        if argv[:3] == ["gh", "secret", "set"]:
            if self.changes:
                self.secret_ts.append("2026-11-29T22:37:18Z")
            return ok()
        raise AssertionError(f"unexpected call {argv}")

    def http(self, url, headers):
        assert headers["Authorization"] == f"Bearer {TOKEN}"
        if self.live:
            return 200, {}, json.dumps({"success": True, "result": {"status": "active", "expires_on": "2027-10-07"}})
        msg = f"Invalid API Token {TOKEN}" if self.echo_token else "Invalid API Token"
        return 401, {}, json.dumps({"success": False, "errors": [{"code": 1000, "message": msg}]})


REF = ["--vault", "Src", "--item", "svc deploy", "--field", "password",
       "--account-field", "username", "--provider", "cloudflare"]


class Base(unittest.TestCase):
    def go(self, fake, argv):
        tp._SECRETS.clear()
        out, err = io.StringIO(), io.StringIO()
        orig = (tp.run, tp.http_get)
        tp.run, tp.http_get = fake.run, fake.http
        tp.PROVIDERS["cloudflare"] = tp.verify_cloudflare
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = tp.main(argv)
        finally:
            tp.run, tp.http_get = orig
        self.assertNotIn(TOKEN, out.getvalue() + err.getvalue(), "secret reached output")
        self.assertNotIn(ACCOUNT, out.getvalue() + err.getvalue(), "account id reached output")
        for argv_, _stdin in fake.calls:
            self.assertFalse(any(TOKEN in x or ACCOUNT in x for x in argv_), f"secret in argv: {argv_}")
        return code, out.getvalue(), err.getvalue()


class Verify(Base):
    def test_live(self):
        code, out, _ = self.go(Fake(), ["verify", *REF])
        self.assertEqual(code, 0)
        self.assertIn("✓ live", out)
        self.assertIn("2027-10-07", out)

    def test_dead_reports_codes(self):
        code, out, _ = self.go(Fake(live=False), ["verify", *REF])
        self.assertEqual(code, 2)
        self.assertIn("1000", out)

    def test_provider_echoing_the_token_is_scrubbed(self):
        f = Fake(live=False, echo_token=True)
        orig = tp.verify_cloudflare
        # A provider adapter that surfaces the raw error message must still be scrubbed.
        tp.verify_cloudflare = lambda t, a: {**orig(t, a), "msg": f"Invalid API Token {t}"}
        try:
            code, out, _ = self.go(f, ["verify", *REF])
        finally:
            tp.verify_cloudflare = orig
        self.assertEqual(code, 2)
        self.assertIn(tp.REDACTED, out)

    def test_bindings_file_supplies_the_reference(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "b.json")
            p.write_text(json.dumps({"svc": {"vault": "Src", "item": "svc deploy", "field": "password",
                                             "account_field": "username", "provider": "cloudflare"}}))
            os.environ["TOKEN_PROVISION_BINDINGS"] = str(p)
            try:
                code, out, _ = self.go(Fake(), ["verify", "--binding", "svc"])
            finally:
                del os.environ["TOKEN_PROVISION_BINDINGS"]
        self.assertEqual(code, 0)


class Find(Base):
    def test_lists_matching_titles_across_vaults(self):
        code, out, _ = self.go(Fake(), ["find", "deploy"])
        self.assertEqual(code, 0)
        self.assertIn("Src | svc deploy", out)


class Provision(Base):
    def test_sets_via_stdin_and_confirms_timestamp(self):
        f = Fake()
        code, out, _ = self.go(f, ["provision", *REF, "--repo", "o/r", "--secret", "CF_TOKEN",
                                   "--account-secret", "CF_ACCOUNT"])
        self.assertEqual(code, 0, out)
        sets = [(a, s) for a, s in f.calls if a[:3] == ["gh", "secret", "set"]]
        self.assertEqual([s for _a, s in sets], [TOKEN, ACCOUNT])
        self.assertIn("✓ CF_TOKEN set", out)

    def test_refuses_a_dead_token(self):
        f = Fake(live=False)
        code, _out, err = self.go(f, ["provision", *REF, "--repo", "o/r", "--secret", "CF_TOKEN"])
        self.assertEqual(code, 2)
        self.assertIn("refusing", err)
        self.assertFalse(any(a[:3] == ["gh", "secret", "set"] for a, _ in f.calls))

    def test_unchanged_timestamp_is_not_success(self):
        code, _out, err = self.go(Fake(secret_set_changes=False),
                                  ["provision", *REF, "--repo", "o/r", "--secret", "CF_TOKEN"])
        self.assertEqual(code, 1)
        self.assertIn("unconfirmed", err)


class Retire(Base):
    def test_refuses_a_live_token(self):
        f = Fake(live=True)
        code, _out, err = self.go(f, ["retire", *REF])
        self.assertEqual(code, 2)
        self.assertIn("still live", err)
        self.assertEqual(f.vaults["Src"], ["svc deploy"])

    def test_moves_a_dead_token_and_confirms_both_vaults(self):
        f = Fake(live=False)
        code, out, _ = self.go(f, ["retire", *REF])
        self.assertEqual(code, 0)
        self.assertEqual(f.vaults, {"Src": [], "Deprecated": ["svc deploy"]})
        self.assertIn("Src → Deprecated", out)


if __name__ == "__main__":
    unittest.main()
