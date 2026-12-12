#!/usr/bin/env -S python3 -I
"""harvest-moon advisories: Dependabot alerts on our own repos, read as leads.

    advisories.py limits
    advisories.py self-test
    advisories.py fetch --out DIR (--owner OWNER | --repo OWNER/REPO ...)
    advisories.py ledger DIR

Each open alert is a bug primitive someone else has already confirmed in code
we ship. `fetch` reads them (GET only, through `gh api`) and keeps just the
fields the ledger needs. `ledger` groups them by advisory and package, orders
them deterministically, and writes:

  advisories.json   the grouped rows (byte-identical for the same input)
  ADVISORIES.md     write-once triage sheet; later runs go to ADVISORIES.next.md

Every row names its CWE and a hint for the variant hunt in our own code. The
first such hunt (GHSA-r3h5, a case-variant path read in Astro) found the same
class in the harvest-moon sandbox's home guard.

The output lists private repos and their open vulnerabilities, so `fetch`
refuses any destination that is not a repo confirmed PRIVATE on GitHub or a
directory outside git. claude-code-skills itself is public.
"""
import argparse
import json
import os
import re
import subprocess
import sys

VERSION = "0.1.0"
SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "moderate": 2, "low": 3}
SAFE_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
GITHUB_REMOTE = re.compile(r"github\.com[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$")
MAX_SUMMARY = 120

# CWE -> where to look in our own code. A hint for the hunt, not a finding.
HUNT = {
    "CWE-22": "paths joined from input; containment checked by string prefix",
    "CWE-23": "paths joined from input; containment checked by string prefix",
    "CWE-178": "path or name compared as strings on a case-insensitive filesystem (compare st_dev/st_ino)",
    "CWE-79": "untrusted text written into HTML without escaping (innerHTML, raw templates)",
    "CWE-80": "untrusted text written into HTML without escaping (innerHTML, raw templates)",
    "CWE-116": "output built from input without encoding for its context (HTML, CSS, shell, SQL)",
    "CWE-94": "code built from data and run (eval, exec, new Function, pickle)",
    "CWE-95": "code built from data and run (eval, exec, new Function, pickle)",
    "CWE-400": "work or memory driven by input with no cap (buffers, queues, replies)",
    "CWE-770": "work or memory driven by input with no cap (buffers, queues, replies)",
    "CWE-674": "recursion depth driven by input (parsers, serializers, tree walks)",
    "CWE-1333": "regexes with nested quantifiers run on untrusted input",
    "CWE-918": "URLs taken from input and fetched server-side",
    "CWE-352": "state-changing endpoints without an origin or token check",
    "CWE-347": "signatures or integrity checks skipped or optional",
    "CWE-20": "external input used before a schema or bounds check",
    # Added from the first fleet run (2026-12-12): the most frequent CWEs left unhinted.
    "CWE-407": "work that grows faster than input size (nested loops, sorts, parsers) on untrusted input",
    "CWE-248": "exceptions from parsing untrusted input that escape and kill a server or loop",
    "CWE-200": "secrets, paths or internals echoed in errors, logs or responses",
    "CWE-78": "shell commands assembled from input (subprocess with shell=True, string argv)",
    "CWE-59": "files opened by path without refusing symlinks (lstat, O_NOFOLLOW)",
    "CWE-367": "check-then-use on a path (lstat or exists, then open by name): use the opened fd",
    "CWE-93": "CR/LF from input written into headers, logs or line protocols",
    "CWE-295": "TLS verification disabled, or certificates trusted without checking",
    "CWE-1321": "objects merged from input without blocking __proto__/constructor keys",
    "CWE-755": "error paths that fail open (catch-all that continues)",
    "CWE-732": "files or sockets created with group/world access (umask, chmod, mode args)",
    "CWE-444": "two parsers disagreeing on where a request or line ends",
    "CWE-345": "data trusted because of where it came from, not a check on it",
    "CWE-863": "authorization checked on the wrong subject or skipped on one path",
    "CWE-835": "loops whose exit depends on input that may never arrive",
    "CWE-362": "shared state touched from threads or processes without a lock",
}

LIMITS = """\
harvest-moon advisories {v}: what it is and is not

STRONG AT
- Turning the fleet's open Dependabot alerts into one ordered, diffable
  ledger: same alerts in, same bytes out.
- Naming the primitive (CWE) and where to hunt for the same class in our own
  code, so an alert on a dependency becomes a question about our code.
- Keeping private-repo vulnerability data private: `fetch` writes only into a
  repo GitHub reports as PRIVATE, or outside git.

BLIND TO
- Reachability. `scope` (runtime/development) is Dependabot's guess from the
  manifest. Whether our code calls the vulnerable path is for a human or a probe.
- Alerts Dependabot doesn't raise: unscanned ecosystems, vendored code, repos
  with alerts turned off (recorded as `unavailable`, not as clean).
- The variant hunt itself. The CWE hint says where to look, not what is there.
- Anything closed, dismissed or fixed: only open alerts are read.
""".format(v=VERSION)


class Refused(Exception):
    pass


def _run(argv, timeout=120):
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout)


# -- destination guard ---------------------------------------------------------

def git_top(path):
    p = os.path.realpath(path)
    while True:
        if os.path.exists(os.path.join(p, ".git")):
            return p
        up = os.path.dirname(p)
        if up == p:
            return None
        p = up


def gh_visibility(slug, run=_run):
    r = run(["gh", "repo", "view", slug, "--json", "visibility", "-q", ".visibility"], timeout=30)
    return r.stdout.strip() if r.returncode == 0 else None


def check_destination(out, run=_run):
    """Refuse unless `out` is outside git, or inside a repo GitHub reports PRIVATE."""
    parent = out if os.path.isdir(out) else os.path.dirname(os.path.abspath(out)) or "."
    top = git_top(parent)
    if top is None:
        return "outside git"
    r = run(["git", "-C", top, "remote", "get-url", "origin"], timeout=30)
    m = GITHUB_REMOTE.search(r.stdout.strip()) if r.returncode == 0 else None
    if not m:
        raise Refused(f"{top} has no GitHub origin, so its visibility can't be confirmed; write outside git")
    slug = m.group(1)
    vis = gh_visibility(slug, run)
    if vis != "PRIVATE":
        raise Refused(f"{slug} is {vis or 'of unknown visibility'}; fleet vulnerability data stays private")
    return f"private repo {slug}"


# -- fetch -----------------------------------------------------------------------

FIELDS = ('.[] | {ghsa: .security_advisory.ghsa_id, cve: .security_advisory.cve_id, '
          'severity: .security_advisory.severity, cwes: [.security_advisory.cwes[]?.cwe_id], '
          'summary: .security_advisory.summary, ecosystem: .dependency.package.ecosystem, '
          'package: .dependency.package.name, manifest: .dependency.manifest_path, '
          'scope: .dependency.scope, relationship: .dependency.relationship, '
          'range: .security_vulnerability.vulnerable_version_range, '
          'patched: .security_vulnerability.first_patched_version.identifier}')


def alert_key(a):
    return (a.get("ghsa") or "", a.get("ecosystem") or "", a.get("package") or "", a.get("manifest") or "")


def fetch_repo(slug, run=_run):
    """(alerts, None) or (None, reason). GET only: no method or field flags."""
    if not SAFE_REPO.match(slug) or any(part.strip(".") == "" for part in slug.split("/")):
        raise Refused(f"not an owner/repo slug: {slug!r}")
    r = run(["gh", "api", "--paginate", f"repos/{slug}/dependabot/alerts?state=open&per_page=100",
             "--jq", FIELDS])
    if r.returncode != 0:
        return None, (r.stderr.strip().splitlines() or ["gh api failed"])[0][:160]
    alerts = []
    for line in r.stdout.splitlines():
        if line.strip():
            alerts.append(json.loads(line))
    return sorted(alerts, key=alert_key), None


def list_repos(owner, run=_run):
    if not re.match(r"^[A-Za-z0-9_.-]+$", owner):
        raise Refused(f"not an owner: {owner!r}")
    r = run(["gh", "repo", "list", owner, "--limit", "500", "--json", "nameWithOwner,isArchived",
             "-q", ".[] | select(.isArchived | not) | .nameWithOwner"])
    if r.returncode != 0:
        raise Refused(f"gh repo list failed: {r.stderr.strip()[:160]}")
    return sorted(l.strip() for l in r.stdout.splitlines() if l.strip())


def fetch(out, repos=None, owner=None, run=_run):
    where = check_destination(out, run)
    repos = sorted(set(repos or [])) or list_repos(owner, run)
    raw = os.path.join(out, "raw")
    os.makedirs(raw, exist_ok=True)
    status = {}
    for slug in repos:
        alerts, why = fetch_repo(slug, run)
        if alerts is None:
            status[slug] = {"unavailable": why}
            continue
        status[slug] = {"open": len(alerts)}
        with open(os.path.join(raw, slug.replace("/", "__") + ".jsonl"), "w", encoding="utf-8") as fh:
            for a in alerts:
                fh.write(json.dumps(a, sort_keys=True) + "\n")
    with open(os.path.join(out, "FETCH.json"), "w", encoding="utf-8") as fh:
        json.dump({"tool": f"advisories {VERSION}", "destination": where, "repos": status},
                  fh, indent=2, sort_keys=True)
        fh.write("\n")
    n = sum(s.get("open", 0) for s in status.values())
    na = sum("unavailable" in s for s in status.values())
    print(f"STAGE advisories-fetch: {n} open alerts in {len(repos) - na} repos, {na} unavailable, into {where}")
    return status


# -- ledger ------------------------------------------------------------------------

def _cell(s, limit=MAX_SUMMARY):
    s = re.sub(r"[\x00-\x1f\x7f]", " ", str(s or ""))
    s = s.replace("|", "\\|").replace("`", "'").replace("<", "&lt;")
    return s if len(s) <= limit else s[: limit - 1] + "…"


def hunt_for(cwes):
    hints = [HUNT[c] for c in cwes if c in HUNT]
    return "; ".join(dict.fromkeys(hints)) or "read the advisory and name the primitive by hand"


def group(alerts_by_repo):
    rows = {}
    for slug, alerts in alerts_by_repo.items():
        for a in alerts:
            k = (a.get("ghsa") or "?", a.get("ecosystem") or "?", a.get("package") or "?")
            r = rows.setdefault(k, {
                "ghsa": k[0], "ecosystem": k[1], "package": k[2], "cve": a.get("cve"),
                "severity": (a.get("severity") or "unknown").lower(), "cwes": sorted(set(a.get("cwes") or [])),
                "summary": a.get("summary") or "", "range": a.get("range"), "patched": a.get("patched"),
                "scope": set(), "relationship": set(), "where": set()})
            r["scope"].add(a.get("scope") or "unknown")
            r["relationship"].add(a.get("relationship") or "unknown")
            r["where"].add(f"{slug}:{a.get('manifest') or '?'}")
    out = []
    for r in rows.values():
        r.update(scope=sorted(r["scope"]), relationship=sorted(r["relationship"]), where=sorted(r["where"]),
                 hunt=hunt_for(r["cwes"]))
        out.append(r)
    out.sort(key=lambda r: (SEV_ORDER.get(r["severity"], 9), "runtime" not in r["scope"], r["ghsa"], r["package"]))
    for i, r in enumerate(out, 1):
        r["id"] = f"A-{i:02d}"
    return out


HEADER = """# Advisories as leads

Open Dependabot alerts on our own repos, grouped by advisory and package. Each is a
bug primitive already confirmed in code we ship. Triage, per row:

- **Reachable?** Does our code call the vulnerable path, in production? `scope`
  is Dependabot's guess from the manifest, not an answer.
- **Fix:** bump to `patched`, or say why not.
- **Variant hunt:** look for the same primitive in our own code (the `hunt`
  column says where). A hunt that was not run counts for nothing.
- **This file lists private repos' open vulnerabilities. It stays in a private repo.**

"""


def ledger_md(rows, status):
    lines = [HEADER, f"Repos read: {sum('open' in s for s in status.values())}; "
             f"unavailable: {sum('unavailable' in s for s in status.values())}.\n\n",
             "| Id | Sev | Advisory | Package | Patched | Scope | CWE | Where | Hunt in our code | Reachable? | Variant hunt | Standing |\n",
             "|---|---|---|---|---|---|---|---|---|---|---|---|\n"]
    for r in rows:
        lines.append(f"| {r['id']} | {r['severity']} | {_cell(r['ghsa'])}: {_cell(r['summary'])} | "
                     f"{_cell(r['ecosystem'])}/{_cell(r['package'])} | {_cell(r['patched'] or 'none')} | "
                     f"{'/'.join(r['scope'])} {'/'.join(r['relationship'])} | {_cell(', '.join(r['cwes']) or '-')} | "
                     f"{_cell('<br>'.join(r['where']), 400)} | {_cell(r['hunt'], 200)} | | | unrun |\n")
    unav = {k: v["unavailable"] for k, v in status.items() if "unavailable" in v}
    if unav:
        lines.append("\n## Not read (alerts off, no access, or archived)\n\n")
        lines += [f"- {_cell(k)}: {_cell(v)}\n" for k, v in sorted(unav.items())]
    return "".join(lines)


def ledger(out):
    raw = os.path.join(out, "raw")
    with open(os.path.join(out, "FETCH.json"), encoding="utf-8") as fh:
        status = json.load(fh)["repos"]
    alerts_by_repo = {}
    # FETCH.json is the authority on what this run read. A raw file left by an
    # earlier fetch, for a repo now unavailable or dropped, must not count
    # (Bugbot PR #52: stale raw files poisoned the ledger).
    for slug in sorted(k for k, v in status.items() if "open" in v):
        with open(os.path.join(raw, slug.replace("/", "__") + ".jsonl"), encoding="utf-8") as fh:
            alerts_by_repo[slug] = [json.loads(l) for l in fh if l.strip()]
    rows = group(alerts_by_repo)
    with open(os.path.join(out, "advisories.json"), "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=2, sort_keys=True)
        fh.write("\n")
    target = os.path.join(out, "ADVISORIES.md")
    if os.path.exists(target):
        target = os.path.join(out, "ADVISORIES.next.md")   # never clobber a human's triage
    with open(target, "w", encoding="utf-8") as fh:
        fh.write(ledger_md(rows, status))
    high = sum(r["severity"] in ("critical", "high") for r in rows)
    rt = sum("runtime" in r["scope"] for r in rows)
    print(f"STAGE advisories-ledger: {len(rows)} advisories ({high} critical/high, {rt} runtime), "
          f"wrote {os.path.basename(target)}")
    return rows


# -- self-test, cli --------------------------------------------------------------------

def self_test():
    bad = 0
    a = {"ghsa": "GHSA-x", "severity": "high", "cwes": ["CWE-178"], "package": "p", "ecosystem": "npm",
         "manifest": "m", "scope": "runtime", "relationship": "direct", "summary": "a|b\nc"}
    rows = group({"o/r": [a], "o/s": [dict(a, manifest="n", scope="development")]})
    checks = [
        ("grouped across repos", len(rows) == 1 and rows[0]["where"] == ["o/r:m", "o/s:n"]),
        ("scopes unioned", rows[0]["scope"] == ["development", "runtime"]),
        ("CWE hint", "st_dev" in rows[0]["hunt"]),
        ("cell escapes pipe and newline", _cell("a|b\nc") == "a\\|b c"),
        ("bad slug refused", _refuses(lambda: fetch_repo("o/r;rm"))),
    ]
    for name, ok in checks:
        if not ok:
            bad += 1
            print(f"FAIL {name}")
    print(f"STAGE advisories-self-test: {'ok' if not bad else f'{bad} failure(s)'}, {len(checks)} checks")
    return 1 if bad else 0


def _refuses(fn):
    try:
        fn()
    except Refused:
        return True
    return False


def main(argv=None):
    ap = argparse.ArgumentParser(prog="advisories.py", description=(__doc__ or "").split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("limits")
    sub.add_parser("self-test")
    f = sub.add_parser("fetch")
    f.add_argument("--out", required=True)
    g = f.add_mutually_exclusive_group(required=True)
    g.add_argument("--owner")
    g.add_argument("--repo", action="append")
    ld = sub.add_parser("ledger")
    ld.add_argument("dir")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "limits":
            print(LIMITS, end="")
            return 0
        if a.cmd == "self-test":
            return self_test()
        if a.cmd == "fetch":
            fetch(a.out, a.repo, a.owner)
            return 0
        ledger(a.dir)
        return 0
    except Refused as e:
        print(f"STAGE advisories-{a.cmd}: refused: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
