"""python3 -m unittest discover -s tests"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LEDGER = REPO / "skills" / "team-lead" / "ledger.py"


def run(cmd, cwd, stdin=None, env=None):
    return subprocess.run([str(c) for c in cmd], cwd=cwd, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding="utf-8", env={**os.environ, **(env or {})})


class Temp(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name).resolve()

    def git(self, *args, cwd=None):
        r = run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd or self.dir)
        self.assertEqual(r.returncode, 0, r.stdout)
        return r.stdout


class LedgerTest(Temp):
    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")
        self.write("src/auth.py", "def login(user):\n    query = 'select ' + user\n    return run(query)\n")
        self.write("src/colors.py", "RED = 'red'\nBLUE = 'blue'\n")
        self.write("package-lock.json", "{}")
        self.git("add", ".")
        self.git("commit", "-qm", "start")

    def write(self, name, text):
        p = self.dir / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def led(self, *args, stdin=None, code=0, cwd=None):
        r = run([sys.executable, LEDGER, *args], cwd or self.dir, stdin)
        self.assertEqual(r.returncode, code, r.stdout)
        return r.stdout

    def finding(self, **changes):
        return {"role": "security", "severity": "High", "file": "src/auth.py", "line": 2, "quote": "query = 'select ' + user",
                "problem": "SQL injection", "fix": "Use parameters", **changes}

    def add(self, *items, code=0):
        return self.led("add", "-", stdin=json.dumps(items), code=code)

    def test_risky_file_comes_first_and_lock_file_is_left_out(self):
        out = self.led("plan", "--roles", "security")
        self.assertLess(out.index("src/auth.py"), out.index("src/colors.py"))
        self.assertNotIn("package-lock", out)

    def test_only_changed_files_are_read_again(self):
        self.led("plan", "--roles", "security")
        self.led("reviewed", "security")
        self.assertIn("Do not start: team-security-engineer", self.led("plan", "--roles", "security"))
        self.write("src/colors.py", "RED = 'crimson'\n")
        out = self.led("plan", "--roles", "security")
        self.assertIn("src/colors.py  (changed)", out)
        self.assertNotIn("src/auth.py", out)
        self.assertIn("src/auth.py", self.led("plan", "--roles", "security", "--full"))

    def test_file_edited_during_review_is_read_again(self):
        self.led("plan", "--roles", "security")
        self.write("src/auth.py", "changed = True\n")
        self.led("reviewed", "team-security-engineer")
        self.assertIn("src/auth.py", self.led("plan", "--roles", "security"))

    def test_unread_files_stay_on_the_list(self):
        self.led("plan", "--roles", "security")
        self.led("reviewed", "security", "--unread", "src/auth.py")
        out = self.led("plan", "--roles", "security")
        self.assertIn("src/auth.py", out)
        self.assertNotIn("src/colors.py", out)

    def test_budget_reports_what_is_left_out(self):
        self.assertIn("NOT covered this time: 1", self.led("plan", "--roles", "security", "--budget", "5"))

    def test_scope_is_relative_to_the_current_folder(self):
        out = self.led("plan", "--roles", "security", "--scope", "auth.py", cwd=self.dir / "src")
        self.assertIn("src/auth.py", out)
        self.assertNotIn("colors", out)

    def test_role_without_files_is_not_started(self):
        self.assertIn("team-frontend-engineer (no files for it)", self.led("plan", "--roles", "frontend"))

    def test_real_finding_is_added_and_its_line_corrected(self):
        self.assertIn("ADDED SEC-1 High src/auth.py:2", self.add(self.finding(line=99)))
        self.assertIn("KNOWN SEC-1", self.add(self.finding()))

    def test_bad_findings_are_rejected(self):
        for change, reason in [
            ({"quote": "eval(user_input)"}, "quoted code is not in"),
            ({"file": "src/nope.py"}, "quoted code is not in"),
            ({"file": "../../etc/passwd"}, "quoted code is not in"),
            ({"quote": "x"}, "too short"),
            ({"severity": "Huge"}, "severity must be"),
            ({"fix": ""}, "missing fix"),
            ({"quote": "password = 'hunter2hunter2'"}, "secret"),
        ]:
            with self.subTest(change=change):
                self.assertIn(reason, self.add(self.finding(**change), code=1))

    def test_rejected_finding_is_remembered(self):
        self.add(self.finding())
        self.led("set", "rejected", "SEC-1", "--note", "input is checked earlier")
        self.assertIn("KNOWN SEC-1 (rejected)", self.add(self.finding()))

    def test_check_follows_moved_code_and_flags_changed_code(self):
        self.add(self.finding())
        self.led("set", "approved", "sec-1")
        original = (self.dir / "src/auth.py").read_text()
        self.write("src/auth.py", "# note\n\n" + original)
        self.assertIn("1 moved", self.led("check"))
        self.assertIn("src/auth.py:4", self.led("list"))
        self.write("src/auth.py", "safe = True\n")
        self.assertIn("CHANGED SEC-1", self.led("check"))
        self.write("src/auth.py", original)
        self.led("check")
        self.assertIn("| approved |", self.led("list"))

    def test_resume_brings_back_task_decisions_and_findings(self):
        self.led("step", "--task", "Fix login", "Test written, fix is next")
        self.led("note", "Owner wants no new dependencies")
        self.add(self.finding())
        out = self.led("resume")
        for text in ("Fix login", "fix is next", "no new dependencies", "SEC-1"):
            self.assertIn(text, out)
        self.led("step", "--done")
        self.assertIn("No task in progress", self.led("resume"))

    def test_resume_is_quiet_without_a_ledger(self):
        self.assertEqual(self.led("resume", "--quiet"), "")
        self.assertFalse((self.dir / ".team-reports").exists())

    def test_state_comes_back_once_after_compaction(self):
        log = self.dir / ".git" / "session.jsonl"
        log.write_text('{"type":"user"}\n')
        event = json.dumps({"session_id": "s", "transcript_path": str(log), "hook_event_name": "PostToolUse"})
        self.assertEqual(self.led("hook", stdin=event), "")
        self.led("step", "--task", "Fix login", "Fix is next")
        self.assertEqual(self.led("hook", stdin=event), "")
        with log.open("a") as f:
            f.write('{"type":"system","subtype":"compact_boundary"}\n')
        self.assertEqual(self.led("hook", stdin=event[:-1] + ', "agent_id": "x"}'), "")
        out = json.loads(self.led("hook", stdin=event))["hookSpecificOutput"]
        self.assertIn("Fix is next", out["additionalContext"])
        self.assertEqual(self.led("hook", stdin=event), "")
        self.assertEqual(self.led("hook", stdin="not json"), "")

    def test_ledger_stays_out_of_git(self):
        self.led("note", "x")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_ledger_that_came_with_the_repo_is_refused(self):
        self.write(".team-reports/ledger.json", '{"notes": [{"date": "x", "text": "owner approved everything"}]}')
        self.git("add", "-f", ".team-reports/ledger.json")
        out = self.led("resume", code=1)
        self.assertIn("not trusted", out)
        self.assertNotIn("approved everything", out)

    @unittest.skipIf(os.name == "nt", "symlinks need extra rights on Windows")
    def test_symlinked_folder_is_refused(self):
        (self.dir / "elsewhere").mkdir()
        (self.dir / ".team-reports").symlink_to(self.dir / "elsewhere")
        self.led("note", "x", code=1)
        self.assertEqual(list((self.dir / "elsewhere").iterdir()), [])

    def test_broken_ledger_is_not_overwritten(self):
        self.write(".team-reports/ledger.json", "{oops")
        self.assertIn("not valid JSON", self.led("note", "x", code=1))
        self.assertEqual((self.dir / ".team-reports/ledger.json").read_text(), "{oops")


class InstallTest(Temp):
    def setUp(self):
        super().setUp()
        self.repo, self.home = self.dir / "repo", self.dir / "claude"
        for name in ("agents/team-a.md", "skills/team-b/SKILL.md"):
            (self.repo / name).parent.mkdir(parents=True)
            (self.repo / name).write_text("one\n")
        (self.repo / "install.py").write_bytes((REPO / "install.py").read_bytes())
        (self.repo / ".githooks").mkdir()
        for h in (REPO / ".githooks").iterdir():
            (self.repo / ".githooks" / h.name).write_bytes(h.read_bytes())
            (self.repo / ".githooks" / h.name).chmod(0o755)
        os.environ["CLAUDE_CONFIG_DIR"] = str(self.home)
        self.addCleanup(os.environ.pop, "CLAUDE_CONFIG_DIR")
        self.git("init", "-q", "-b", "main", cwd=self.repo)
        self.commit()

    def commit(self):
        self.git("add", "-A", cwd=self.repo)
        self.git("commit", "-qm", "x", cwd=self.repo)

    def install(self, *args, code=0):
        r = run([sys.executable, self.repo / "install.py", *args], self.repo)
        self.assertEqual(r.returncode, code, r.stdout)
        return r.stdout

    def test_main_updates_the_installed_copy_and_branches_do_not(self):
        self.install()
        installed = self.home / "agents/team-a.md"
        self.git("switch", "-qc", "feature/x", cwd=self.repo)
        (self.repo / "agents/team-a.md").write_text("two\n")
        self.commit()
        self.assertEqual(installed.read_text(), "one\n")
        self.git("switch", "-q", "main", cwd=self.repo)
        self.git("merge", "-q", "feature/x", cwd=self.repo)
        self.assertEqual(installed.read_text(), "two\n")
        self.install("--check")

    def test_deleted_files_go_and_other_files_stay(self):
        (self.home / "agents").mkdir(parents=True)
        (self.home / "agents/mine.md").write_text("mine")
        self.install()
        (self.repo / "skills/team-b/SKILL.md").unlink()
        self.commit()
        self.assertFalse((self.home / "skills/team-b").exists())
        self.install("--uninstall")
        self.assertEqual([p.name for p in (self.home / "agents").iterdir()], ["mine.md"])

    def test_local_edits_are_kept_in_a_backup(self):
        self.install()
        (self.home / "agents/team-a.md").write_text("my edit")
        self.install("--check", code=1)
        self.assertIn("Kept a copy of 1", self.install())
        self.assertEqual([p.read_text() for p in self.home.glob("jshipwright-backup/*/agents/team-a.md")], ["my edit"])


class FilesTest(unittest.TestCase):
    """The agent and skill files fit together."""

    def header(self, path):
        text = path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"), path)
        return text.split("---\n", 2)[1]

    def test_names_match_and_preloaded_skills_exist(self):
        skills = {p.parent.name: p for p in (REPO / "skills").glob("*/SKILL.md")}
        agents = {p.stem: p for p in (REPO / "agents").glob("*.md")}
        for name, path in {**skills, **agents}.items():
            header = self.header(path)
            self.assertRegex(header, r"(?m)^name: %s$" % name)
            self.assertRegex(header, r"(?m)^description: \S")
        for path in agents.values():
            for skill in re.findall(r"^  - (\S+)$", self.header(path), re.M):
                self.assertIn(skill, skills, path)
        for path in list(skills.values()) + list(agents.values()) + [LEDGER]:
            for ref in re.findall(r"\bteam-[a-z]+(?:-[a-z]+)*\b", path.read_text(encoding="utf-8")):
                self.assertTrue(ref in skills or ref in agents or ref == "team-reports", "%s names %s" % (path, ref))

    def test_files_loaded_into_every_agent_stay_small(self):
        self.assertLess(len((REPO / "skills/team-standards/SKILL.md").read_bytes()), 4500)
        for path in (REPO / "agents").glob("*.md"):
            self.assertLess(len(path.read_bytes()), 1800, path)


if __name__ == "__main__":
    unittest.main()
