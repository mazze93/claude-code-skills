#!/usr/bin/env python3
"""token_provision: verify, provision and retire API tokens kept in Proton Pass.

The one rule: a secret value is read into this process, sent only to the
provider's verify endpoint (HTTPS, in-process) or to `gh secret set` (stdin),
and redacted from everything printed. It is never put in argv, the environment,
a file, or output.

Commands
  find TERM...                      Pass items whose title matches (titles, fields, dates)
  inspect  --vault V --item I       field layout of one item, values shown as lengths
  verify   REF --provider P         is the stored token live? (anthropic | cloudflare | github)
  secrets  --repo OWNER/NAME        CI secret names + last-set times; workflows using each
  provision REF --repo R --secret S verify, then set the CI secret from the vault via stdin
  retire   REF [--to VAULT]         move a token item verified dead to the retirement vault
  deploy-paths --repo R             every app that reports a deploy on the trunk head

REF is either --vault V --item I --field F [--account-field A | --account ID]
or --binding NAME, read from the private bindings file (default
~/.config/token-provision/bindings.json, override with TOKEN_PROVISION_BINDINGS).
Vault names, item titles and repos live there, never in the skill.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

REDACTED = "<redacted>"
_SECRETS: list = []  # every value read this run; output is scrubbed of all of them


def remember(value: str) -> str:
    if value and value not in _SECRETS:
        _SECRETS.append(value)
    return value


def scrub(text: str) -> str:
    for s in sorted(_SECRETS, key=len, reverse=True):
        text = text.replace(s, REDACTED)
    return text


def say(*parts) -> None:
    print(scrub(" ".join(str(p) for p in parts)))


def fail(msg: str, code: int = 1) -> int:
    print(scrub(f"× {msg}"), file=sys.stderr)
    return code


# --- runners (patched in tests) ------------------------------------------------

def run(argv: list, stdin: Optional[str] = None) -> subprocess.CompletedProcess:
    env = None
    if argv and argv[0] == "pass-cli" and "PROTON_PASS_AGENT_REASON" not in os.environ:
        # Agent (PAT) sessions refuse item reads without a stated reason.
        env = {**os.environ, "PROTON_PASS_AGENT_REASON": f"token-provision: {' '.join(argv[1:3])}"}
    return subprocess.run(argv, input=stdin, capture_output=True, text=True, env=env)


def http_get(url: str, headers: dict) -> tuple:
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, dict(r.headers), r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read().decode(errors="replace")
    except urllib.error.URLError as e:
        return 0, {}, str(e.reason)


# --- Proton Pass ---------------------------------------------------------------

def pass_json(argv: list) -> dict:
    p = run(["pass-cli", *argv, "--output", "json"])
    if p.returncode:
        raise RuntimeError(f"pass-cli {argv[0]} {argv[1]} failed: {p.stderr.strip()[:200]}")
    return json.loads(p.stdout)


def _title(item: dict) -> str:
    return (item.get("content") or {}).get("title") or item.get("title") or ""


def _items(d) -> list:
    """pass-cli wraps lists under "items" or "vaults" depending on the command."""
    if isinstance(d, dict):
        for k in ("items", "vaults"):
            if isinstance(d.get(k), list):
                return d[k]
        return []
    return d if isinstance(d, list) else []


def read_field(vault: str, item: str, field: str) -> str:
    p = run(["pass-cli", "item", "view", "--vault-name", vault, "--item-title", item, "--field", field])
    if p.returncode:
        raise RuntimeError(f"cannot read field {field!r} of {item!r}: {p.stderr.strip()[:200]}")
    return remember(p.stdout.rstrip("\n"))


def layout(vault: str, item: str) -> list:
    """(path, shown) pairs: names, dates and types verbatim, every value as a length."""
    d = pass_json(["item", "view", "--vault-name", vault, "--item-title", item])
    safe = (".title", ".name", ".type", ".state", "create_time", "modify_time")
    out = []

    def walk(o, p=""):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, f"{p}.{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{p}[{i}]")
        else:
            s = "" if o is None else str(o)
            out.append((p, repr(s) if p.endswith(safe) else f"<{len(s)} chars>"))

    walk(d)
    return out


# --- providers -----------------------------------------------------------------

def verify_cloudflare(token: str, account: Optional[str]) -> dict:
    urls = ([f"https://api.cloudflare.com/client/v4/accounts/{account}/tokens/verify"] if account else [])
    urls.append("https://api.cloudflare.com/client/v4/user/tokens/verify")
    last = {}
    for url in urls:
        code, _h, body = http_get(url, {"Authorization": f"Bearer {token}"})
        try:
            d = json.loads(body)
        except ValueError:
            d = {}
        r = d.get("result") or {}
        last = {
            "live": bool(d.get("success")) and r.get("status") == "active",
            "http": code,
            "status": r.get("status"),
            "expires": r.get("expires_on"),
            "errors": [e.get("code") for e in d.get("errors", [])],
            "scope": "account" if "/accounts/" in url else "user",
        }
        if last["live"]:
            return last
    return last


def verify_github(token: str, _account: Optional[str]) -> dict:
    code, h, _body = http_get("https://api.github.com/rate_limit", {
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "User-Agent": "token-provision",
    })
    low = {k.lower(): v for k, v in h.items()}
    return {
        "live": code == 200, "http": code,
        "expires": low.get("github-authentication-token-expiration"),
        "scopes": low.get("x-oauth-scopes"),
    }


ANTHROPIC_API_PREFIX = "sk-ant-api"


def verify_anthropic(token: str, _account: Optional[str]) -> dict:
    """Standard API keys only. An admin key (or anything else) is refused before any request,
    so it can never be provisioned into CI, nor read as "dead" and retired. A 429, 5xx or
    network failure says nothing about the key, so it raises instead of reporting dead."""
    if not token.startswith(ANTHROPIC_API_PREFIX):
        raise RuntimeError(f"not a standard Anthropic API key (expected a key starting {ANTHROPIC_API_PREFIX}…); "
                           "admin and other key kinds are not verified or provisioned here")
    code, h, body = http_get("https://api.anthropic.com/v1/models?limit=1", {
        "x-api-key": token, "anthropic-version": "2023-06-01", "User-Agent": "token-provision",
    })
    try:
        err = (json.loads(body).get("error") or {}).get("type")
    except (ValueError, AttributeError):
        err = None
    if code == 0 or code == 429 or code >= 500:
        raise RuntimeError(f"inconclusive: Anthropic API answered http {code} ({err or 'no error type'})")
    low = {k.lower(): v for k, v in h.items()}
    return {"live": code == 200, "http": code, "error": err, "request_id": low.get("request-id")}


PROVIDERS: dict = {"cloudflare": verify_cloudflare, "github": verify_github, "anthropic": verify_anthropic}


# --- references ----------------------------------------------------------------

def bindings_path() -> Path:
    return Path(os.environ.get("TOKEN_PROVISION_BINDINGS",
                               "~/.config/token-provision/bindings.json")).expanduser()


def resolve(a) -> dict:
    ref = {}
    if getattr(a, "binding", None):
        path = bindings_path()
        if not path.exists():
            raise RuntimeError(f"no bindings file at {path}")
        all_b = json.loads(path.read_text())
        if a.binding not in all_b:
            raise RuntimeError(f"binding {a.binding!r} not in {path} (have: {', '.join(sorted(all_b))})")
        ref.update(all_b[a.binding])
    for k in ("vault", "item", "field", "account_field", "account", "provider", "repo", "secret"):
        v = getattr(a, k, None)
        if v:
            ref[k] = v
    for k in ("vault", "item", "field"):
        if not ref.get(k):
            raise RuntimeError(f"missing --{k} (or a binding that supplies it)")
    return ref


def account_of(ref: dict) -> Optional[str]:
    if ref.get("account"):
        return ref["account"]
    if ref.get("account_field"):
        return read_field(ref["vault"], ref["item"], ref["account_field"])
    return None


def check(ref: dict) -> dict:
    prov = ref.get("provider")
    if prov not in PROVIDERS:
        raise RuntimeError(f"provider must be one of {sorted(PROVIDERS)}; got {prov!r}")
    token = read_field(ref["vault"], ref["item"], ref["field"])
    if not token:
        raise RuntimeError("field is empty")
    return PROVIDERS[prov](token, account_of(ref))


def show(result: dict) -> str:
    return " | ".join(f"{k}: {v}" for k, v in result.items() if v not in (None, [], ""))


# --- commands ------------------------------------------------------------------

def cmd_find(a) -> int:
    vaults = [v.get("name") for v in _items(pass_json(["vault", "list"])) if v.get("name")]
    if a.vault:
        vaults = [v for v in vaults if v in a.vault]
    rx = re.compile("|".join(re.escape(t) for t in a.term), re.I)
    for v in vaults:
        for i in _items(pass_json(["item", "list", v])):
            t = _title(i)
            if rx.search(t):
                say(f"{v} | {t} | modified {i.get('modify_time') or (i.get('content') or {}).get('modify_time') or '?'}")
    return 0


def cmd_inspect(a) -> int:
    for p, shown in layout(a.vault, a.item):
        say(p, "=", shown)
    return 0


def cmd_verify(a) -> int:
    ref = resolve(a)
    r = check(ref)
    say(("✓ live" if r["live"] else "× not live"), "|", show(r))
    return 0 if r["live"] else 2


def secret_times(repo: str) -> dict:
    p = run(["gh", "secret", "list", "--repo", repo, "--json", "name,updatedAt"])
    if p.returncode:
        raise RuntimeError(f"gh secret list failed: {p.stderr.strip()[:200]}")
    return {s["name"]: s["updatedAt"] for s in json.loads(p.stdout)}


def cmd_secrets(a) -> int:
    times = secret_times(a.repo)
    users: dict = {}
    if a.checkout:
        for wf in sorted(Path(a.checkout, ".github", "workflows").glob("*.y*ml")):
            text = wf.read_text(errors="replace")
            for name in times:
                if re.search(r"secrets\.%s\b" % re.escape(name), text):
                    users.setdefault(name, []).append(wf.name)
    for name, at in sorted(times.items()):
        say(f"{name} | set {at}" + (f" | used by {', '.join(users[name])}" if name in users else ""))
    return 0


def cmd_provision(a) -> int:
    ref = resolve(a)
    for k in ("repo", "secret"):
        if not ref.get(k):
            return fail(f"missing --{k} (or a binding that supplies it)")
    if not a.no_verify:
        r = check(ref)
        if not r["live"]:
            return fail(f"refusing: the stored token is not live ({show(r)}). Mint a new one first.", 2)
        say("✓ stored token live |", show(r))
    before = secret_times(ref["repo"]).get(ref["secret"])
    value = read_field(ref["vault"], ref["item"], ref["field"])
    p = run(["gh", "secret", "set", ref["secret"], "--repo", ref["repo"]], stdin=value)
    if p.returncode:
        return fail(f"gh secret set failed: {p.stderr.strip()[:200]}")
    if a.account_secret:
        acct = account_of(ref)
        if not acct:
            return fail("--account-secret needs --account-field or --account")
        p = run(["gh", "secret", "set", a.account_secret, "--repo", ref["repo"]], stdin=acct)
        if p.returncode:
            return fail(f"gh secret set {a.account_secret} failed: {p.stderr.strip()[:200]}")
    after = secret_times(ref["repo"]).get(ref["secret"])
    if after == before:
        return fail(f"{ref['secret']} timestamp did not change ({after}); the write is unconfirmed")
    say(f"✓ {ref['secret']} set {after} (was {before})" + (f"; {a.account_secret} set too" if a.account_secret else ""))
    say("→ prove it: re-run the last workflow that failed on this secret")
    return 0


def cmd_retire(a) -> int:
    ref = resolve(a)
    if not a.force:
        r = check(ref)
        if r["live"]:
            return fail(f"refusing: this token is still live ({show(r)}). Retire only what is verified dead, or pass --force.", 2)
        say("✓ verified dead |", show(r))
    p = run(["pass-cli", "item", "move", "--from-vault-name", ref["vault"],
             "--item-title", ref["item"], "--to-vault-name", a.to])
    if p.returncode:
        return fail(f"pass-cli item move failed: {p.stderr.strip()[:200]}")
    left = [_title(i) for i in _items(pass_json(["item", "list", ref["vault"]])) if _title(i) == ref["item"]]
    arrived = [_title(i) for i in _items(pass_json(["item", "list", a.to])) if _title(i) == ref["item"]]
    if left or not arrived:
        return fail(f"move unconfirmed: still in {ref['vault']}={bool(left)}, in {a.to}={bool(arrived)}")
    say(f"✓ {ref['item']!r} moved {ref['vault']} → {a.to}")
    return 0


DEPLOYER = re.compile(r"deploy|pages|workers|vercel|netlify|render|fly", re.I)


def cmd_deploy_paths(a) -> int:
    p = run(["gh", "api", f"repos/{a.repo}/commits/{a.ref}/check-runs", "--paginate",
             "--jq", ".check_runs[] | [.name, .app.slug, .conclusion, .started_at] | @tsv"])
    if p.returncode:
        return fail(f"gh api check-runs failed: {p.stderr.strip()[:200]}")
    rows = [l.split("\t") for l in p.stdout.splitlines() if l.strip()]
    deployers = [r for r in rows if DEPLOYER.search(r[0]) or DEPLOYER.search(r[1])]
    for r in rows:
        say(("! " if r in deployers else "  ") + " | ".join(r))
    apps = {r[1] for r in deployers}
    if len(apps) > 1:
        say(f"! {len(apps)} apps deploy this ref ({', '.join(sorted(apps))}). "
            "One of them may ship without the test gate; compare its time with the test job's.")
    return 0


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(prog="token_provision", description=(__doc__ or "").split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def refargs(p, with_target=False):
        p.add_argument("--binding")
        p.add_argument("--vault"); p.add_argument("--item"); p.add_argument("--field")
        p.add_argument("--account-field", dest="account_field"); p.add_argument("--account")
        p.add_argument("--provider", choices=sorted(PROVIDERS))
        if with_target:
            p.add_argument("--repo"); p.add_argument("--secret")

    p = sub.add_parser("find"); p.add_argument("term", nargs="+"); p.add_argument("--vault", action="append")
    p.set_defaults(fn=cmd_find)
    p = sub.add_parser("inspect"); p.add_argument("--vault", required=True); p.add_argument("--item", required=True)
    p.set_defaults(fn=cmd_inspect)
    p = sub.add_parser("verify"); refargs(p); p.set_defaults(fn=cmd_verify)
    p = sub.add_parser("secrets"); p.add_argument("--repo", required=True); p.add_argument("--checkout")
    p.set_defaults(fn=cmd_secrets)
    p = sub.add_parser("provision"); refargs(p, True)
    p.add_argument("--account-secret", dest="account_secret", help="also set this CI secret from the account field")
    p.add_argument("--no-verify", action="store_true"); p.set_defaults(fn=cmd_provision)
    p = sub.add_parser("retire"); refargs(p); p.add_argument("--to", default="Deprecated")
    p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_retire)
    p = sub.add_parser("deploy-paths"); p.add_argument("--repo", required=True); p.add_argument("--ref", default="HEAD")
    p.set_defaults(fn=cmd_deploy_paths)

    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except (RuntimeError, ValueError, OSError) as e:
        return fail(str(e))


if __name__ == "__main__":
    sys.exit(main())
