#!/usr/bin/env -S python3 -I
"""Install, check or remove the ClaudeLive Remote Script.

    install.py --dry-run            show what would happen; change nothing
    install.py                      copy ClaudeLive into the User Library, create the token
    install.py --check              report what is installed and whether it matches this repo
    install.py --uninstall          remove the files this script installed (the token stays)
    install.py --uninstall --forget-token   also delete the token and port files

It writes only two places:
  <User Library>/Remote Scripts/ClaudeLive/   the script (MANIFEST.json lists each file's sha256)
  ~/Library/Application Support/ClaudeLive/   token (0600) and, while Live runs, port (0600)

It never reads or writes Live's preferences, MIDI ports, sync settings or other
control-surface slots. Enabling the script is a step you take in Live.
"""
import argparse
import hashlib
import json
import os
import secrets
import shutil
import stat
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "remote_script", "ClaudeLive")
FILES = ("__init__.py", "claude_live.py", "core.py")
NEXT_STEP = """\
Next, in Live: Settings > Link, Tempo & MIDI > Control Surface.
  - Pick an EMPTY slot (2-7) and choose ClaudeLive. Leave its Input and Output as None.
  - Leave slot 1 (KeyLab_Essential_mk3) and every MIDI port's Track/Sync/Remote setting as they are.
Live then shows "ClaudeLive: ready on 127.0.0.1:<port>" in its status bar."""


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def paths(a):
    lib = os.path.expanduser(a.user_library)
    state = os.path.expanduser(a.state_dir)
    return lib, os.path.join(lib, "Remote Scripts", "ClaudeLive"), state


def create_token(state, dry):
    path = os.path.join(state, "token")
    if os.path.lexists(path):
        st = os.lstat(path)
        if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o077:
            raise SystemExit(f"refusing: {path} is not an owner-only regular file; inspect it and remove it yourself")
        return "kept existing token"
    if dry:
        return "would create token (0600)"
    os.makedirs(state, mode=0o700, exist_ok=True)
    os.chmod(state, 0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)     # never overwrite, never follow
    with os.fdopen(fd, "w") as fh:
        fh.write(secrets.token_hex(32))
    return "created token (0600)"


def install(a):
    lib, target, state = paths(a)
    if not os.path.isdir(lib):
        raise SystemExit(f"refusing: no User Library at {lib}")
    if os.path.islink(target) or (os.path.exists(target) and not os.path.isdir(target)):
        raise SystemExit(f"refusing: {target} exists and is not a plain directory")
    manifest = {f: sha(os.path.join(SRC, f)) for f in FILES}
    if os.path.isdir(target):
        extra = sorted(set(os.listdir(target)) - set(FILES) - {"MANIFEST.json", "__pycache__"})
        if extra:
            raise SystemExit(f"refusing: {target} holds files this script didn't put there: {extra}")
    actions = [f"{'would copy' if a.dry_run else 'copied'} {f} -> {target}" for f in FILES]
    if not a.dry_run:
        os.makedirs(target, exist_ok=True)
        for f in FILES:
            shutil.copyfile(os.path.join(SRC, f), os.path.join(target, f))
        shutil.rmtree(os.path.join(target, "__pycache__"), ignore_errors=True)
        with open(os.path.join(target, "MANIFEST.json"), "w") as fh:
            json.dump({"files": manifest}, fh, indent=2, sort_keys=True)
    actions.append(create_token(state, a.dry_run))
    for line in actions:
        print(line)
    print(NEXT_STEP)


def check(a):
    lib, target, state = paths(a)
    ok = True
    for f in FILES:
        p = os.path.join(target, f)
        if not os.path.isfile(p):
            print(f"MISSING {p}"); ok = False
        elif sha(p) != sha(os.path.join(SRC, f)):
            print(f"DIFFERS {p} (reinstall to update)"); ok = False
    tok = os.path.join(state, "token")
    if not os.path.isfile(tok) or os.lstat(tok).st_mode & 0o077:
        print(f"TOKEN missing or not owner-only: {tok}"); ok = False
    port = os.path.join(state, "port")
    print(f"port file: {'present (Live is running ClaudeLive)' if os.path.isfile(port) else 'absent (ClaudeLive not running)'}")
    print("check: ok" if ok else "check: problems above")
    return 0 if ok else 1


def uninstall(a):
    lib, target, state = paths(a)
    for f in FILES + ("MANIFEST.json",):
        p = os.path.join(target, f)
        if os.path.isfile(p) and not os.path.islink(p):
            print(f"{'would remove' if a.dry_run else 'removed'} {p}")
            if not a.dry_run:
                os.remove(p)
    if not a.dry_run:
        shutil.rmtree(os.path.join(target, "__pycache__"), ignore_errors=True)
        if os.path.isdir(target) and not os.listdir(target):
            os.rmdir(target)
    if a.forget_token:
        for f in ("token", "port"):
            p = os.path.join(state, f)
            if os.path.isfile(p) and not os.path.islink(p):
                print(f"{'would remove' if a.dry_run else 'removed'} {p}")
                if not a.dry_run:
                    os.remove(p)
    print("Also set ClaudeLive's control-surface slot back to None in Live.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--user-library", default="~/Music/Ableton/User Library")
    ap.add_argument("--state-dir", default="~/Library/Application Support/ClaudeLive")
    ap.add_argument("--dry-run", action="store_true")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--uninstall", action="store_true")
    ap.add_argument("--forget-token", action="store_true")
    a = ap.parse_args(argv)
    if a.check:
        return check(a)
    if a.uninstall:
        uninstall(a)
        return 0
    install(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
