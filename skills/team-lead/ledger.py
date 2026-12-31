#!/usr/bin/env python3
"""Evidence Ledger: the team's memory, kept in .team-reports/ledger.json.

It decides what is worth reading, refuses findings that do not match the code,
and brings a session back up to speed. Python 3.8+, no dependencies.
"""
import argparse
import contextlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path

SEVERITIES = ["Critical", "High", "Medium", "Low"]
STATUSES = ["open", "approved", "fixed", "rejected", "changed"]
PREFIX = {
    "security": "SEC", "backend": "BE", "frontend": "FE", "database": "DB", "devops": "OPS",
    "qa": "QA", "performance": "PERF", "compliance": "COMP", "architect": "ARCH", "business": "BA",
}
AGENT = {
    "security": "team-security-engineer", "backend": "team-backend-engineer",
    "frontend": "team-frontend-engineer", "database": "team-database-engineer",
    "devops": "team-devops-sre", "qa": "team-qa-engineer",
    "performance": "team-performance-engineer", "compliance": "team-compliance-analyst",
    "architect": "team-solution-architect", "business": "team-business-analyst",
}

CODE = re.compile(r"\.(py|js|jsx|ts|tsx|mjs|cjs|vue|svelte|go|rs|java|kt|kts|scala|rb|php|cs|swift|dart|c|cc|cpp|h|hpp|ex|exs|sql|sh|graphql|proto)$", re.I)
UI = re.compile(r"\.(jsx|tsx|vue|svelte|css|scss|sass|less|html|dart)$", re.I)
DATA = re.compile(r"\.(sql|prisma)$|(^|/)(migrations?|schema|models?|entities|repositor(y|ies)|quer(y|ies)|db|database)(/|\.)", re.I)
OPS = re.compile(r"(^|/)(Dockerfile[^/]*|Makefile|Procfile|package\.json|pyproject\.toml|vercel\.json|[^/]*compose[^/]*\.ya?ml)$|\.(tf|ya?ml|sh)$|(^|/)\.github/", re.I)
TEST = re.compile(r"(^|/)(tests?|__tests__|spec|e2e)/|[._-](test|spec)\.|(^|/)test_", re.I)
PERSONAL = re.compile(r"user|customer|client|lead|contact|profile|account|privacy|consent|email|mail|export|audit|log|pay|billing|invoice", re.I)
SENSITIVE = re.compile(r"auth|login|session|password|token|secret|crypt|permission|role|admin|pay|billing|invoice|checkout|upload|webhook|middleware|migration|api", re.I)
SKIP = re.compile(
    r"(^|/)(node_modules|vendor|dist|build|out|coverage|\.next|__snapshots__|\.team-reports)/"
    r"|(^|/)(package-lock\.json|npm-shrinkwrap\.json|pnpm-lock\.yaml|yarn\.lock|[^/]+\.lock|go\.sum)$"
    r"|\.(min\.(js|css)|map|snap|png|jpe?g|gif|webp|avif|ico|svg|pdf|woff2?|ttf|otf|zip|gz|mp4|mp3|wasm)$"
    r"|(^|/)[^/]*(\.generated\.|\.gen\.|_pb2\.|\.pb\.|database\.types\.)", re.I)
ENV_FILE = re.compile(r"(^|/)\.env(\.(?!example$|sample$|template$)[^/]+)?$")
SECRET = re.compile(r"AKIA[0-9A-Z]{16}|gh[pousr]_\w{20,}|sk[-_][\w-]{16,}|xox[abp]-\S{10,}|-----BEGIN|eyJ[\w-]{10,}\.[\w-]{10,}"
                    r"|(?:secret|passw(?:or)?d|token|api_?key)\w*[\"']?\s*[:=]\s*[\"'][^\"'\s]{8,}[\"']", re.I)

ROLE_FILES = {
    "security": lambda p: bool(CODE.search(p) or OPS.search(p)) and not TEST.search(p),
    "backend": lambda p: bool(CODE.search(p)) and not UI.search(p) and not TEST.search(p),
    "frontend": lambda p: bool(UI.search(p)) and not TEST.search(p),
    "database": lambda p: bool(DATA.search(p) and CODE.search(p) or p.endswith(".prisma")) and not TEST.search(p),
    "devops": lambda p: bool(OPS.search(p)),
    "qa": lambda p: bool(TEST.search(p) and CODE.search(p)),
    "performance": lambda p: bool(CODE.search(p)) and not TEST.search(p),
    "compliance": lambda p: bool(CODE.search(p) and PERSONAL.search(p)) and not TEST.search(p),
    "architect": lambda p: bool(CODE.search(p) or OPS.search(p)) and not TEST.search(p),
    "business": lambda p: bool(CODE.search(p)) and not TEST.search(p),
}


def fail(message):
    sys.exit("ledger: " + message)


def git(*args, stdin=None, check=True):
    r = subprocess.run(["git", *args], input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       encoding="utf-8", errors="replace")
    if check and r.returncode:
        fail("git %s failed: %s" % (args[0], r.stderr.strip()))
    return r.stdout if r.returncode == 0 else ""


def find_root():
    top = git("rev-parse", "--show-toplevel", check=False).strip()
    return Path(top) if top else None


def role_name(value):
    v = value.lower().replace("team-", "")
    for role, agent in AGENT.items():
        if v == role or agent == "team-" + v or PREFIX[role].lower() == v:
            return role
    fail("unknown role '%s'. Use one of: %s" % (value, ", ".join(AGENT)))


class Ledger:
    def __init__(self, root):
        self.root = root
        self.path = root / ".team-reports" / "ledger.json"
        self.data = {"version": 1, "task": {}, "notes": [], "findings": [], "reviewed": {}, "plan": {}}
        # The ledger is private working memory. One that came with the repo is someone else's text.
        if self.path.parent.is_symlink() or self.path.is_symlink():
            fail(".team-reports must not be a symlink. Nothing was read or written.")
        if git("ls-files", "--", str(self.path)).strip():
            fail(".team-reports/ledger.json is committed in this repo, so it is not trusted. Remove it from git first.")
        if self.path.exists():
            try:
                self.data.update(json.loads(self.path.read_text(encoding="utf-8")))
            except ValueError:
                fail("%s is not valid JSON. Fix or move it; it was not changed." % self.path)

    def save(self):
        self.path.parent.mkdir(exist_ok=True)
        exclude = Path(git("rev-parse", "--git-path", "info/exclude").strip())
        text = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
        if ".team-reports/" not in text.splitlines():
            exclude.parent.mkdir(parents=True, exist_ok=True)
            exclude.write_text(text + ("" if not text or text.endswith("\n") else "\n") + ".team-reports/\n", encoding="utf-8")
        handle, tmp = tempfile.mkstemp(dir=self.path.parent, prefix="ledger-")
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(self.data, out, indent=1, ensure_ascii=False)
        os.replace(tmp, self.path)

    def finding(self, fid):
        for f in self.data["findings"]:
            if f["id"].lower() == fid.lower():
                return f
        fail("no finding with ID %s" % fid)


# --- what to read -----------------------------------------------------------

def list_files():
    names = git("ls-files", "-co", "--exclude-standard", "-z").split("\0")
    return sorted({n for n in names if n and "\n" not in n and os.path.isfile(n) and not os.path.islink(n)})


def hashes(files):
    if not files:
        return {}
    out = git("hash-object", "--stdin-paths", stdin="\n".join(files) + "\n").split()
    return dict(zip(files, out))


def history():
    """Commits and fix commits per file over the last year (at most 1000 commits)."""
    churn, fixes, is_fix = Counter(), Counter(), False
    log = git("-c", "core.quotepath=off", "log", "-n1000", "--since=1.year", "--no-merges", "--name-only", "--format=%x01%s", check=False)
    for line in log.splitlines():
        if line.startswith("\x01"):
            is_fix = bool(re.search(r"\b(fix\w*|bug\w*|hotfix|revert\w*|regression)\b", line, re.I))
        elif line:
            churn[line] += 1
            fixes[line] += is_fix
    return churn, fixes


def risk(role, path, churn, fixes):
    """Sensitive files, then files that keep breaking, then files that keep changing.

    History is capped, so a file bumped in every release does not win on that alone.
    Except for the frontend role, server code goes ahead of UI code.
    """
    past = min(6, 2 * math.log2(1 + fixes[path]) + math.log2(1 + churn[path]))
    return round(4 * bool(SENSITIVE.search(path)) + past - 3 * (role != "frontend" and bool(UI.search(path))), 1)


def cmd_plan(led, a):
    everything = list_files()
    env = [f for f in everything if ENV_FILE.search(f)]
    files = [f for f in everything if not SKIP.search(f) and f not in env and os.path.getsize(f) < 400_000]
    if a.scope:
        scopes = [os.path.relpath(os.path.join(a.cwd, s), led.root).replace(os.sep, "/") for s in a.scope]
        files = [f for f in files if any(s == "." or f == s or f.startswith(s + "/") for s in scopes)]
        if not files:
            fail("no files in scope: %s" % " ".join(a.scope))
    now, (churn, fixes) = hashes(files), history()
    tokens = {f: os.path.getsize(f) // 4 + 1 for f in files}
    roles = [role_name(r) for r in a.roles.split(",")] if a.roles else list(AGENT)
    skipped_roles = []
    for role in roles:
        mine = [f for f in files if ROLE_FILES[role](f)]
        seen = {} if a.full else led.data["reviewed"].get(role, {})
        todo = sorted((f for f in mine if seen.get(f) != now[f]), key=lambda f: (-risk(role, f, churn, fixes), f))
        if not todo:
            led.data["plan"].pop(role, None)
            skipped_roles.append("%s (%s)" % (AGENT[role], "nothing changed since its last review" if mine else "no files for it"))
            continue
        picked, used = [], 0
        for f in todo:
            if used + tokens[f] <= a.budget or not picked:
                picked.append(f)
                used += tokens[f]
        led.data["plan"][role] = {f: now[f] for f in picked}
        done = [f for f in mine if f not in todo]
        print("\n## %s: %d files, about %dk tokens" % (AGENT[role], len(picked), round(used / 1000)))
        if done:
            print("unchanged since last review, skipped: %d files, about %dk tokens" % (len(done), round(sum(tokens[f] for f in done) / 1000)))
        if len(todo) > len(picked):
            print("over budget, NOT covered this time: %d files" % (len(todo) - len(picked)))
        for f in picked:
            print("%5.1f  %s%s" % (risk(role, f, churn, fixes), f, "  (changed)" if f in seen else ""))
    if skipped_roles:
        print("\nDo not start: " + "; ".join(skipped_roles))
    if env:
        print("\nWarning, env files not ignored by git (do not open them): " + ", ".join(env))
    led.save()


def cmd_reviewed(led, a):
    role = role_name(a.role)
    plan = led.data["plan"].get(role)
    if not plan:
        fail("no plan for %s. Run plan first." % role)
    unread = {f.replace(os.sep, "/") for f in a.unread}
    unknown = unread - set(plan)
    if unknown:
        fail("not in the plan: " + ", ".join(sorted(unknown)))
    # The hash is the one from planning, so a file edited during the review is read again.
    done = {f: h for f, h in plan.items() if f not in unread}
    led.data["reviewed"].setdefault(role, {}).update(done)
    del led.data["plan"][role]
    led.save()
    print("%s: %d files recorded as reviewed, %d left for next time" % (role, len(done), len(unread)))


# --- findings ---------------------------------------------------------------

def squash(text):
    return re.sub(r"\s+", "", text)


def locate(root, file, quote, near=1):
    """Line where the quote starts, ignoring whitespace; the match closest to `near`. None if absent."""
    path = (root / file).resolve()
    if root.resolve() not in path.parents or not path.is_file():
        return None
    want, text, line_of = squash(quote), [], []
    for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        s = squash(line)
        text.append(s)
        line_of.extend([number] * len(s))
    text, hits, at = "".join(text), [], -1
    while want:
        at = text.find(want, at + 1)
        if at < 0:
            break
        hits.append(line_of[at])
    return min(hits, key=lambda n: abs(n - near)) if hits else None


def reject_reason(led, f):
    if not isinstance(f, dict):
        return "not an object"
    missing = [k for k in ("role", "severity", "file", "quote", "problem", "fix") if not str(f.get(k) or "").strip()]
    if missing:
        return "missing " + ", ".join(missing)
    if f["severity"] not in SEVERITIES:
        return "severity must be one of " + ", ".join(SEVERITIES)
    if len(squash(f["quote"])) < 8:
        return "quote is too short to prove anything"
    if SECRET.search(f["quote"]):
        return "quote looks like it contains a secret; quote the code around it instead"
    if not isinstance(f.get("line", 1), int):
        return "line must be a number"
    if locate(led.root, f["file"], f["quote"]) is None:
        return "the quoted code is not in %s" % f["file"]
    return None


def cmd_add(led, a):
    raw = sys.stdin.read() if a.file == "-" else Path(a.cwd, a.file).read_text(encoding="utf-8")
    try:
        items = json.loads(raw)
    except ValueError as e:
        fail("findings must be a JSON array: %s" % e)
    items = items if isinstance(items, list) else [items]
    known = {(f["role"], f["file"], squash(f["quote"])): f for f in led.data["findings"]}
    rejected = 0
    for n, item in enumerate(items, 1):
        reason = reject_reason(led, item)
        if reason:
            rejected += 1
            label = item.get("problem", "") if isinstance(item, dict) else ""
            print("REJECTED item %d: %s | %s" % (n, reason, str(label)[:80]))
            continue
        role = role_name(item["role"])
        file = os.path.normpath(item["file"]).replace(os.sep, "/")
        key = (role, file, squash(item["quote"]))
        old = known.get(key)
        if old and old["status"] not in ("fixed", "changed"):
            print("KNOWN %s (%s)" % (old["id"], old["status"]))
            continue
        line = locate(led.root, file, item["quote"], item.get("line", 1))
        if old:
            old.update(status="open", line=line, note="reported again after it was marked " + old["status"])
            print("REOPENED %s" % old["id"])
            continue
        near = [f["id"] for f in led.data["findings"] if f["file"] == file and abs(f["line"] - line) <= 3 and f["status"] != "rejected"]
        number = 1 + max([int(f["id"].split("-")[1]) for f in led.data["findings"] if f["role"] == role] or [0])
        f = {"id": "%s-%d" % (PREFIX[role], number), "role": role, "severity": item["severity"], "status": "open",
             "confirmed": bool(item.get("confirmed")), "file": file, "line": line, "quote": item["quote"].strip(),
             "problem": item["problem"], "impact": item.get("impact", ""), "fix": item["fix"], "effort": item.get("effort", "?")}
        led.data["findings"].append(f)
        known[key] = f
        print("ADDED %s %s %s:%d%s" % (f["id"], f["severity"], file, line, "  same place as " + ", ".join(near) if near else ""))
    led.save()
    if rejected:
        sys.exit(1)


def cmd_check(led, a):
    """Do the recorded findings still match the code?"""
    moved = gone = back = 0
    for f in led.data["findings"]:
        if f["status"] not in ("open", "approved", "changed"):
            continue
        line = locate(led.root, f["file"], f["quote"], f["line"])
        if line is None and f["status"] != "changed":
            f.update(status="changed", was=f["status"])
            gone += 1
            print("CHANGED %s: the code at %s is different now. Look again before you act on it." % (f["id"], f["file"]))
        elif line is not None:
            if f["status"] == "changed":
                f["status"] = f.pop("was", "open")
                back += 1
            if line != f["line"]:
                f["line"] = line
                moved += 1
    led.save()
    print("%d changed, %d back, %d moved to a new line" % (gone, back, moved))


def one_line(f):
    return "%s | %s | %s | %s:%d | %s" % (f["id"], f["severity"], f["status"], f["file"], f["line"], f["problem"])


def by_severity(findings):
    return sorted(findings, key=lambda f: (SEVERITIES.index(f["severity"]), f["id"]))


def cmd_list(led, a):
    for f in by_severity(led.data["findings"]):
        if (not a.status or f["status"] == a.status) and (not a.severity or f["severity"] == a.severity):
            print(one_line(f))


def cmd_show(led, a):
    for f in [led.finding(i) for i in a.ids]:
        print("%s\n  confirmed: %s | effort: %s\n  code: %s\n  impact: %s\n  fix: %s%s" % (
            one_line(f), "yes" if f["confirmed"] else "no, suspected", f["effort"], f["quote"], f["impact"], f["fix"],
            "\n  note: " + f["note"] if f.get("note") else ""))


def cmd_set(led, a):
    for f in [led.finding(i) for i in a.ids]:
        f["status"] = a.status
        f.pop("was", None)
        if a.note:
            f["note"] = a.note
        print(one_line(f))
    led.save()


# --- memory -----------------------------------------------------------------

def cmd_step(led, a):
    task = led.data["task"]
    if a.task:
        task = led.data["task"] = {"name": a.task}
    if a.done:
        task.clear()
    else:
        task.update(step=a.text, date=str(date.today()), branch=git("branch", "--show-current").strip(),
                    commit=git("rev-parse", "--short", "HEAD", check=False).strip())
    led.save()
    print("saved")


def cmd_note(led, a):
    led.data["notes"].append({"date": str(date.today()), "text": a.text})
    led.save()
    print("saved")


def cmd_resume(led, a):
    if not led.path.exists():
        if not a.quiet:
            print("No ledger in this repo yet: this is a fresh start.")
        return
    d, task = led.data, led.data["task"]
    print("Team ledger (record of earlier work; check it against the code before acting)")
    if task:
        print("Task: %s\nLast step (%s, branch %s at %s): %s" % (
            task.get("name", "not named"), task["date"], task["branch"] or "none", task["commit"] or "none", task["step"]))
        branch = git("branch", "--show-current").strip()
        if branch != task["branch"]:
            print("Careful: you are on branch %s now." % (branch or "none"))
    else:
        print("No task in progress.")
    if d["notes"]:
        print("Decisions:")
        for n in d["notes"][-12:]:
            print("- %s: %s" % (n["date"], n["text"][:300]))
        if len(d["notes"]) > 12:
            print("- (%d older ones in %s)" % (len(d["notes"]) - 12, led.path.relative_to(led.root)))
    counts = Counter(f["status"] for f in d["findings"])
    if counts:
        print("Findings: " + ", ".join("%d %s" % (counts[s], s) for s in STATUSES if counts[s]))
        live = by_severity(f for f in d["findings"] if f["status"] in ("approved", "changed", "open"))
        live.sort(key=lambda f: f["status"] != "approved")
        for f in live[:10]:
            print("- " + one_line(f)[:200])
        if len(live) > 10:
            print("- (%d more: use list)" % (len(live) - 10))
    if d["plan"]:
        print("Planned but not recorded as reviewed: " + ", ".join(sorted(d["plan"])))


def cmd_hook(led, a):
    """Called by the /team-* commands' hooks. After a compaction, gives Claude the current state, once.

    Compaction hooks do not run from a skill, so this looks for the compaction mark in the part of
    the session log written since the last call.
    """
    try:
        event = json.load(sys.stdin)
        log = Path(event["transcript_path"])
        size = log.stat().st_size
    except (ValueError, KeyError, TypeError, OSError):
        return
    if event.get("agent_id") or not led.path.exists():
        return
    memo = led.path.parent / "session.json"
    try:
        seen = json.loads(memo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seen = {}
    start = seen.get("at", size) if seen.get("session") == event.get("session_id") else size
    with log.open("rb") as f:
        f.seek(min(start, size))
        new = f.read()
    new = new[:new.rfind(b"\n") + 1]
    if not memo.is_symlink():
        memo.write_text(json.dumps({"session": event.get("session_id"), "at": min(start, size) + len(new)}), encoding="utf-8")
    if re.search(rb'"subtype": ?"compact_boundary"', new):
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            cmd_resume(led, argparse.Namespace(quiet=True))
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": event.get("hook_event_name", "PostToolUse"),
            "additionalContext": "The conversation was just compacted. This is the current state and replaces any older snapshot:\n" + text.getvalue()}}))


def main():
    p = argparse.ArgumentParser(prog="ledger", description="Evidence Ledger")
    sub = p.add_subparsers(dest="cmd", required=True)

    def command(name, fn, help):
        c = sub.add_parser(name, help=help)
        c.set_defaults(fn=fn)
        return c

    c = command("plan", cmd_plan, "files each role should read, riskiest first")
    c.add_argument("--roles", help="comma separated, default all")
    c.add_argument("--scope", nargs="+", help="files or folders")
    c.add_argument("--budget", type=int, default=60000, help="tokens of code per role")
    c.add_argument("--full", action="store_true", help="read again even if unchanged")
    c = command("reviewed", cmd_reviewed, "record a role's planned files as read")
    c.add_argument("role")
    c.add_argument("--unread", nargs="*", default=[], help="planned files it did not read")
    c = command("add", cmd_add, "add findings from a JSON file, or - for stdin")
    c.add_argument("file")
    command("check", cmd_check, "re-check open findings against the code")
    c = command("list", cmd_list, "findings, one line each")
    c.add_argument("--status", choices=STATUSES)
    c.add_argument("--severity", choices=SEVERITIES)
    c = command("show", cmd_show, "full findings, to paste in a brief")
    c.add_argument("ids", nargs="+")
    c = command("set", cmd_set, "change the status of findings")
    c.add_argument("status", choices=STATUSES)
    c.add_argument("ids", nargs="+")
    c.add_argument("--note")
    c = command("step", cmd_step, "save where the work is")
    c.add_argument("text", nargs="?", default="")
    c.add_argument("--task", help="start a new task with this name")
    c.add_argument("--done", action="store_true", help="the task is finished")
    c = command("note", cmd_note, "save a decision")
    c.add_argument("text")
    c = command("resume", cmd_resume, "everything a new session needs")
    c.add_argument("--quiet", action="store_true", help="print nothing if there is no ledger")

    command("hook", cmd_hook, "used by the commands' own hooks")

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = p.parse_args()
    a.cwd = os.getcwd()
    root = find_root()
    if not root:
        if a.cmd in ("resume", "hook"):
            return
        fail("not inside a git repository")
    os.chdir(root)
    a.fn(Ledger(root), a)


if __name__ == "__main__":
    main()
