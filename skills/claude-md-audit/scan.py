#!/usr/bin/env python3
"""Deterministic CLAUDE.md staleness scan. Usage: scan.py [--json] <root>
Flags dead path refs, stale roots, old model strings, and dates. Verify hits
by hand: shorthand component refs and enum-like tokens are false positives.

<root> is the workspace (scans <root>/CLAUDE.md and <root>/*/*/CLAUDE.md) or a
single project. The SessionStart drift hook runs this unattended against
whatever repository a session opens, so the repository is untrusted input:
  - only regular, non-symlinked files whose real path stays inside <root> are
    read, capped at MAX_BYTES and decoded with errors="replace";
  - paths are escaped before printing, so a file or directory name can't
    start a line of its own (forging a finding);
  - --json emits structured findings for machine consumers; the hook parses
    that, never the human-readable text.

Dead-path lists are never truncated here (`count` rides along); consumers
that need brevity, like the hook, cap their own display and say so.

Cross-repo refs (audit 2026-12-08, fix G): a token whose first segment names a
repo registered in WORKSPACE.md (found at <root> or above), or one in a
sentence that names `mazze93/<repo>`, is checked inside that repo, not this
one. If that repo isn't cloned here the token is listed under
`cross_repo_unverified`, never silently dropped and never called dead.
Text mode does not label that file clean while any of those tokens remain.
A `...` placeholder (`bench/results/...`) is checked by its concrete prefix."""
import glob
import json
import os
import re
import sys

MAX_BYTES = 1 << 20     # a CLAUDE.md is a few KB; anything bigger is not one

CHECKS = [
    (r"🚀 PROJECTS", "old root 🚀 PROJECTS"),
    (r"submodule", "submodule-era reference"),
    (r"claude-3|claude 3|sonnet[- ]3|opus[- ]3|haiku[- ]3", "old Claude model gen"),
]

EXT = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,5}$")      # a file extension, not ".3" or "..."
DOMAIN = re.compile(r"^[\w-]+\.[a-z]{2,}$")             # github.com, ghcr.io, gcr.io
TOKEN = re.compile(r"`([\w./-]+/[\w./-]+)`")
OWNERS = ("mazze93",)                                   # GitHub owners whose slugs name a sibling repo
SLUG = re.compile(r"(?<![\w./-])(?:" + "|".join(OWNERS) + r")/([\w.-]+)(?![\w/-])")
# Sentence boundaries: end punctuation + space, a blank line, or a list item.
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n[ \t]*\n|\n[ \t]*(?:[-*+]|\d+\.)[ \t]")
RANK = {"ok": 0, "unverified": 1, "dead": 2}


def not_a_path_claim(tok, repo_dir):
    """True for backticked tokens that can't be a claim about this repo's
    filesystem: owner/repo slugs, branch names, platforms, prose (try/catch),
    registry or domain refs, slash-separated enums. Structure-based: a token
    is dropped only if it has no file extension AND its first segment is not
    an existing directory here. Anything that could be a real path is kept."""
    if tok.endswith("/"):
        return False                                    # an explicit directory claim
    segs = tok.split("/")
    if DOMAIN.match(segs[0]):
        return True
    if os.path.isdir(os.path.join(repo_dir, segs[0])) or EXT.search(segs[-1]):
        return False
    return len(segs) == 2 or len(segs) >= 4


def load_registry(start):
    """{repo basename: absolute path or None if ambiguous} from the nearest
    WORKSPACE.md at or above <start>. Rows look like `| name | `path` | ...`;
    relative paths are relative to WORKSPACE.md. Missing registry -> {}."""
    d = start
    while True:
        cand = os.path.join(d, "WORKSPACE.md")
        if os.path.isfile(cand) and not os.path.islink(cand) and os.path.getsize(cand) <= MAX_BYTES:
            break
        parent = os.path.dirname(d)
        if parent == d:
            return {}
        d = parent
    reg = {}
    for m in re.finditer(r"^\|[^|\n]+\|\s*`([^`\n]+)`\s*\|", read_text(cand), re.M):
        path = os.path.expanduser(m.group(1).rstrip("/"))
        path = os.path.normpath(path if os.path.isabs(path) else os.path.join(d, path))
        name = os.path.basename(path)
        reg[name] = path if reg.get(name, path) == path else None
    return reg


def classify(tok, slugs, repo_dir, registry):
    """One occurrence of a backticked token -> ok | dead | unverified, or None
    when it isn't a filesystem claim at all."""
    if tok.startswith(("http", "~", "/")) or SLUG.fullmatch(tok):
        return None                                     # a URL, home path, or owner/repo slug
    check = tok
    if "..." in tok:                                    # placeholder: test the concrete part
        check = tok.split("...")[0]
        if "/" not in check.rstrip("/"):
            return None
    if os.path.exists(os.path.join(repo_dir, check)) or os.path.exists(check):
        return "ok"
    segs = check.split("/")
    first_is_repo = (segs[0] in registry and len(segs) > 1
                     and not os.path.isdir(os.path.join(repo_dir, segs[0])))
    if not first_is_repo and not_a_path_claim(check, repo_dir):
        return None
    if ".." in segs:                                    # never resolve upward into another tree
        return "dead"
    if first_is_repo:
        base = registry[segs[0]]
        if not base or not os.path.isdir(base):
            return "unverified"
        return "ok" if os.path.exists(os.path.join(base, *segs[1:])) else "dead"
    if slugs:
        bases = [registry.get(n) for n in slugs]
        if any(b and os.path.exists(os.path.join(b, check)) for b in bases):
            return "ok"
        if all(b and os.path.isdir(b) for b in bases):
            return "dead"
        return "unverified"
    return "dead"


def escape(s):
    """Render a repository-controlled string on one line: control and format
    characters (newline, CR, bidi overrides, zero-width) become escapes."""
    return "".join(c if c.isprintable() else ascii(c)[1:-1] for c in s)


def unsafe_reason(rel, root_real):
    """Why <rel> must not be read, or None if it is safe. Symlinks are refused
    at every component, so neither a symlinked CLAUDE.md (to /dev/zero, a
    FIFO, or a file elsewhere) nor a symlinked directory is followed."""
    parts = rel.split(os.sep)
    for i in range(1, len(parts) + 1):
        if os.path.islink(os.path.join(*parts[:i])):
            return "symlink"
    real = os.path.realpath(rel)
    if os.path.commonpath([real, root_real]) != root_real:
        return "outside root"
    if not os.path.isfile(real):
        return "not a regular file"
    if os.path.getsize(real) > MAX_BYTES:
        return "over size cap"
    return None


def read_text(rel):
    with open(rel, encoding="utf-8", errors="replace") as fh:
        return fh.read(MAX_BYTES)


def scan_file(rel, registry=None):
    registry = registry or {}
    txt = read_text(rel)
    repo_dir = os.path.dirname(rel) or "."
    issues = []
    lines = txt.splitlines()
    for pat, label in CHECKS:
        hits = [i + 1 for i, l in enumerate(lines) if re.search(pat, l)]
        if hits:
            issues.append({"kind": "pattern", "label": label, "lines": hits[:6]})
    verdict = {}                                        # token -> worst verdict over its occurrences
    here = os.path.realpath(repo_dir)
    is_self = lambda n: n == os.path.basename(here) or registry.get(n) == here
    for sentence in SENTENCE.split(txt):
        slugs = sorted({n for n in SLUG.findall(sentence) if not is_self(n)})
        for tok in TOKEN.findall(sentence):
            v = classify(tok, slugs, repo_dir, registry)
            if v and RANK[v] >= RANK[verdict.get(tok, "ok")]:
                verdict[tok] = v
    dead = sorted(t for t, v in verdict.items() if v == "dead")
    unverified = sorted(t for t, v in verdict.items() if v == "unverified")
    if dead:
        issues.append({"kind": "dead_paths", "tokens": dead, "count": len(dead)})
    dates = re.findall(r"(?:Last updated|Updated|reconciled)[:\s·]*(\d{4}-\d{2}-\d{2})", txt)
    out = {"path": rel, "lines": len(lines), "date": dates[-1] if dates else None,
           "issues": issues}
    if unverified:
        out["cross_repo_unverified"] = unverified
    return out


def scan(root):
    os.chdir(root)
    root_real = os.path.realpath(".")
    registry = load_registry(root_real)
    out = []
    for rel in sorted(glob.glob("*/*/CLAUDE.md") + glob.glob("CLAUDE.md")):
        reason = unsafe_reason(rel, root_real)
        if reason:
            out.append({"path": rel, "skipped": reason, "issues": []})
        else:
            out.append(scan_file(rel, registry))
    return out


def issue_text(i):
    if i["kind"] == "pattern":
        return f"{i['label']}: lines {i['lines']}"
    return "dead path refs (verify each): " + ", ".join(i["tokens"])


def main(argv):
    as_json = "--json" in argv
    args = [a for a in argv if a != "--json"]
    root = args[0] if args else "."
    files = scan(root)
    if as_json:
        print(json.dumps({"root": os.path.realpath("."), "files": files}))
        return
    for f in files:
        if "skipped" in f:
            print(f"\n## {escape(f['path'])}  (skipped: {f['skipped']})")
            continue
        tag = f", dated {f['date']}" if f["date"] else ""
        print(f"\n## {escape(f['path'])}  ({f['lines']} lines{tag})")
        # Unchecked cross-repo refs are findings. An empty issues list is
        # clean only when nothing was left unchecked.
        unverified = f.get("cross_repo_unverified") or []
        if f["issues"]:
            print("\n".join(f"   - {issue_text(i)}" for i in f["issues"]))
        elif not unverified:
            print("   clean")
        if unverified:
            print("   · cross-repo refs not checked (repo not cloned here): "
                  + ", ".join(escape(t) for t in unverified))
    home_claude = os.path.expanduser("~/.claude/CLAUDE.md")
    print(f"\n## ~/.claude/CLAUDE.md: {'EXISTS' if os.path.exists(home_claude) else 'MISSING — critical, reconstruct it'}")


if __name__ == "__main__":
    main(sys.argv[1:])
