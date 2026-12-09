#!/usr/bin/env python3
"""ground_truth.py: measure repo state and find referenced work, read-only.

Two subcommands, each printing a short text report (or --json):

  repo    Where a repository actually stands after a fetch: current branch vs
          upstream and trunk, dirty/untracked/ignored-but-present paths, open PR
          for the branch, and every local branch ahead of trunk with each commit
          classed as
              landed_via_pr    listed in a MERGED PR from that branch
              landed_by_patch  identical patch-id already on trunk
              unmerged         neither
          The PR check exists because patch-id tools (git cherry) cannot see a
          squash merge: a branch whose commits were squashed into trunk still
          reads as entirely "unique" to them.

  recent  The newest files under given roots, INCLUDING gitignored ones (an
          inbox, a scratch dir, generated evidence), optionally filtered by a
          regex on path or content. For "read the work on X" when you don't know
          where X was written down.

Read-only apart from `git fetch` (skip with --no-fetch). GitHub lookups need an
authenticated `gh`; without it, PR attribution is reported as unavailable, never
guessed.

Exit: 0 ok; 2 usage or repository error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".wrangler", "__pycache__", ".venv", "dist", ".astro"}


class GTError(Exception):
    pass


def git(repo: Path, *args: str, check: bool = True) -> str:
    cp = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and cp.returncode != 0:
        raise GTError(f"git {' '.join(args)}: {cp.stderr.strip()}")
    return cp.stdout


def patch_id(repo: Path, commit: str) -> str | None:
    diff = git(repo, "show", "--format=", "--no-color", commit)
    if not diff.strip():
        return None
    out = subprocess.run(["git", "patch-id", "--stable"], input=diff,
                         capture_output=True, text=True).stdout.split()
    return out[0] if out else None


def gh_lines(repo: Path, endpoint: str, jq: str) -> list[str] | None:
    """Paginated REST via gh. None means "unavailable", which callers report."""
    try:
        cp = subprocess.run(["gh", "api", "--paginate", endpoint, "--jq", jq],
                            cwd=repo, capture_output=True, text=True)
    except FileNotFoundError:
        return None
    return cp.stdout.split() if cp.returncode == 0 else None


def merged_pr_commits(repo: Path, branch: str) -> dict[str, int] | None:
    prs = gh_lines(repo, f"repos/{{owner}}/{{repo}}/pulls?state=closed&per_page=100&head={{owner}}:{branch}",
                   ".[] | select(.merged_at != null) | .number")
    if prs is None:
        return None
    found: dict[str, int] = {}
    for n in prs:
        shas = gh_lines(repo, f"repos/{{owner}}/{{repo}}/pulls/{n}/commits?per_page=100", ".[].sha")
        if shas is None:
            return None
        for s in shas:
            found[s] = int(n)
    return found


def classify(repo: Path, ref: str, trunk: str, by_pr: dict[str, int] | None) -> list[dict]:
    ahead = git(repo, "rev-list", "--reverse", "--no-merges", f"{trunk}..{ref}").split()
    if not ahead:
        return []
    base = git(repo, "merge-base", trunk, ref).strip()
    trunk_pids = {p for c in git(repo, "rev-list", "--no-merges", f"{base}..{trunk}").split()
                  if (p := patch_id(repo, c))}
    out = []
    for c in ahead:
        subject = git(repo, "log", "-1", "--format=%s", c).strip()
        if by_pr is not None and c in by_pr:
            cls, pr = "landed_via_pr", by_pr[c]
        elif (p := patch_id(repo, c)) and p in trunk_pids:
            cls, pr = "landed_by_patch", None
        else:
            cls, pr = ("unmerged" if by_pr is not None else "unmerged_or_squashed"), None
        out.append({"commit": c[:12], "class": cls, "pr": pr, "subject": subject})
    return out


def repo_report(repo: Path, trunk: str, fetch: bool, use_gh: bool) -> dict:
    if fetch:
        git(repo, "fetch", "--prune", "--quiet", "origin")
    branch = git(repo, "branch", "--show-current").strip() or "(detached)"
    upstream = git(repo, "rev-parse", "--abbrev-ref", "@{upstream}", check=False).strip() or None
    def counts(a: str, b: str) -> dict | None:
        out = git(repo, "rev-list", "--left-right", "--count", f"{a}...{b}", check=False).split()
        return {"ahead": int(out[0]), "behind": int(out[1])} if len(out) == 2 else None
    status = git(repo, "status", "--porcelain=v1", "--ignored", "--untracked-files=normal").splitlines()
    tracked_changes = [l[3:] for l in status if l[:2] not in ("??", "!!")]
    untracked = [l[3:] for l in status if l.startswith("??")]
    ignored = [l[3:] for l in status if l.startswith("!!") and not l[3:].rstrip("/").endswith(tuple(SKIP_DIRS))]

    branches = []
    for name in git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").split():
        ref = f"origin/{name}" if git(repo, "rev-parse", "--verify", "--quiet", f"origin/{name}", check=False).strip() else name
        if not git(repo, "rev-list", "--max-count=1", f"{trunk}..{ref}").strip():
            continue
        by_pr = merged_pr_commits(repo, name) if use_gh else None
        commits = classify(repo, ref, trunk, by_pr)
        branches.append({
            "branch": name, "ref": ref, "pr_lookup": "ok" if by_pr is not None else "unavailable",
            "unmerged": sum(c["class"].startswith("unmerged") for c in commits), "commits": commits,
        })

    open_pr = None
    if use_gh and branch != "(detached)":
        nums = gh_lines(repo, f"repos/{{owner}}/{{repo}}/pulls?state=open&head={{owner}}:{branch}", ".[].number")
        open_pr = "unavailable" if nums is None else ([int(n) for n in nums] or None)

    return {
        "repo": str(repo), "branch": branch, "upstream": upstream,
        "vs_upstream": counts("HEAD", upstream) if upstream else None,
        "trunk": trunk, "vs_trunk": counts("HEAD", trunk),
        "tracked_changes": tracked_changes, "untracked": untracked, "ignored_present": ignored,
        "open_pr_for_branch": open_pr, "branches_ahead_of_trunk": branches,
    }


def recent_report(roots: list[Path], days: float, pattern: str | None, limit: int) -> dict:
    cutoff = time.time() - days * 86400
    rx = re.compile(pattern, re.I) if pattern else None
    hits = []
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for f in filenames:
                p = Path(dirpath) / f
                try:
                    st = p.stat()
                except OSError:
                    continue
                if st.st_mtime < cutoff:
                    continue
                where = None
                if rx:
                    if rx.search(str(p)):
                        where = "path"
                    elif st.st_size <= 512_000:
                        try:
                            if rx.search(p.read_text(errors="ignore")):
                                where = "content"
                        except OSError:
                            pass
                    if not where:
                        continue
                hits.append({"path": str(p), "mtime": int(st.st_mtime), "bytes": st.st_size, "match": where})
    hits.sort(key=lambda h: (-h["mtime"], h["path"]))
    return {"roots": [str(r) for r in roots], "days": days, "pattern": pattern, "files": hits[:limit],
            "truncated": len(hits) > limit}


def render_repo(r: dict) -> str:
    out = [f"{r['repo']}  on {r['branch']}  upstream={r['upstream']} {r['vs_upstream']}  vs {r['trunk']} {r['vs_trunk']}",
           f"  tracked changes {len(r['tracked_changes'])}, untracked {r['untracked']}, ignored-present {len(r['ignored_present'])}",
           f"  open PR for this branch: {r['open_pr_for_branch']}"]
    for b in r["branches_ahead_of_trunk"]:
        out.append(f"  {b['branch']}: {len(b['commits'])} ahead, {b['unmerged']} unmerged (PR lookup {b['pr_lookup']})")
        for c in b["commits"]:
            tag = f"{c['class']}#{c['pr']}" if c["pr"] else c["class"]
            out.append(f"    {c['commit'][:7]} {tag:<22} {c['subject']}")
    return "\n".join(out)


def render_recent(r: dict) -> str:
    out = [f"newest files, last {r['days']}d, pattern={r['pattern']!r}" + ("  (truncated)" if r["truncated"] else "")]
    for h in r["files"]:
        t = time.strftime("%Y-%m-%d %H:%M", time.localtime(h["mtime"]))
        out.append(f"  {t}  {h['match'] or '-':<7} {h['path']}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Measure repo state / find referenced work (read-only).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("repo")
    rp.add_argument("--repo", type=Path, default=Path("."))
    rp.add_argument("--trunk", default="origin/main")
    rp.add_argument("--no-fetch", action="store_true")
    rp.add_argument("--no-gh", action="store_true")
    rp.add_argument("--json", action="store_true")
    rc = sub.add_parser("recent")
    rc.add_argument("roots", nargs="+", type=Path)
    rc.add_argument("--days", type=float, default=14)
    rc.add_argument("--grep")
    rc.add_argument("--limit", type=int, default=30)
    rc.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "repo":
            r = repo_report(a.repo.resolve(), a.trunk, not a.no_fetch, not a.no_gh)
            print(json.dumps(r, indent=2) if a.json else render_repo(r))
        else:
            r = recent_report([p.expanduser().resolve() for p in a.roots], a.days, a.grep, a.limit)
            print(json.dumps(r, indent=2) if a.json else render_recent(r))
    except GTError as e:
        print(f"ground_truth: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
