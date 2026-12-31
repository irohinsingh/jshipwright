#!/usr/bin/env python3
"""Install or update the team in ~/.claude (or in one project), and keep it in step.

python3 install.py              install or update, and turn on auto-update for this clone
python3 install.py --check      say whether the installed copy matches this repo
python3 install.py --project P  install in P/.claude only
python3 install.py --uninstall  remove what was installed
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent
MANIFEST = ".jshipwright.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    r = subprocess.run(["git", "-C", str(REPO), *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8")
    return r.stdout.strip() if r.returncode == 0 else ""


def source():
    found = {}
    for top in ("agents", "skills"):
        for p in sorted((REPO / top).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store":
                found[p.relative_to(REPO).as_posix()] = p
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--project", type=Path)
    ap.add_argument("--hook", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()

    # Work in progress on a branch must not reach every other repo.
    if a.hook and git("branch", "--show-current") != "main":
        return
    if a.project:
        if not a.project.is_dir():
            sys.exit("No such folder: %s" % a.project)
        target = a.project / ".claude"
    else:
        target = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    manifest = target / MANIFEST
    old = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    if a.hook and not old:
        return
    new = source()
    different = [n for n, p in new.items() if not (target / n).is_file() or digest(target / n) != digest(p)]
    stale = [n for n in old if n not in new and (target / n).is_file()]

    if a.check:
        for n in different:
            print("differs  " + n)
        for n in stale:
            print("removed  " + n)
        print("Up to date." if not different + stale else "Run install.py to update.")
        sys.exit(1 if different + stale else 0)

    writing = [] if a.uninstall else different
    removing = [n for n in old if (target / n).is_file()] if a.uninstall else stale
    # Keep a copy of anything that is not exactly what we installed last time.
    edited = [n for n in writing + removing if (target / n).is_file() and digest(target / n) != old.get(n)]
    if edited:
        backup = target / "jshipwright-backup" / datetime.now().strftime("%Y%m%d-%H%M%S")
        for n in edited:
            (backup / n).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target / n, backup / n)
        print("Kept a copy of %d files you had changed: %s" % (len(edited), backup))
    for n in writing:
        (target / n).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(new[n], target / n)
    for n in removing:
        (target / n).unlink()
        folder = (target / n).parent
        if folder.name.startswith("team-"):
            shutil.rmtree(folder / "__pycache__", ignore_errors=True)
            if not any(folder.iterdir()):
                folder.rmdir()
    if a.uninstall:
        if manifest.exists():
            manifest.unlink()
        print("Removed %d files from %s" % (len(removing), target))
        return
    target.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps({n: digest(p) for n, p in new.items()}, indent=1), encoding="utf-8")
    if not a.hook and not a.project and git("rev-parse", "--git-dir"):
        current = git("config", "--local", "core.hooksPath")
        if current in ("", ".githooks"):
            git("config", "core.hooksPath", ".githooks")
        else:
            print("Auto-update is off: this clone already uses hooks in %s" % current)
    if writing or removing or not a.hook:
        print("JShipwright: %d files updated, %d removed in %s" % (len(writing), len(removing), target))


if __name__ == "__main__":
    main()
