#!/usr/bin/env python3
"""Tests skills/whatsup/look: a throwaway board (LANEX_HOME), repos and lanes made with the real bin/lanex, a fake
`lanex-msg` and a fake jobs command. Holds what a session relies on: each fact is there, a thing that could not be
looked at is said and never counts as well, `--saved` refuses for every single reason, and nothing is written.
Usage: python3 tests/whatsup_test.py (by tests/whatsup_test.sh). Exit codes: 0 all pass, 1 not."""
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = ROOT / "skills" / "whatsup" / "look"
SKILL = ROOT / "skills" / "whatsup" / "SKILL.md"
LANEX = ROOT / "bin" / "lanex"
SID = "11111111-aaaa-bbbb-cccc-000000000001"

FAKE_MSG = """#!/bin/sh
# the messages of $LANEX_HOME/fake.<lane>; box.down: exit 3. Every call but list is noted: look may only list
[ "$1" = list ] || echo "$*" >> "$LANEX_HOME/msg.calls"
[ ! -e "$LANEX_HOME/box.down" ] || { echo "lanex-msg: the database cannot be reached" >&2; exit 3; }
[ "$1" != list ] || cat "$LANEX_HOME/fake.$2" 2>/dev/null
exit 0
"""


class Look(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="whatsup-test."))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / "home"
        (self.home / "sessions").mkdir(parents=True)
        (self.home / "things").write_text("host-a pool1\nhost-b pool1\n")
        bindir = self.tmp / "bin"
        bindir.mkdir()
        (bindir / "lanex").symlink_to(LANEX)
        (bindir / "lanex-msg").write_text(FAKE_MSG)
        (bindir / "lanex-msg").chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "LANEX", "GIT_"))}
        self.env.update(LANEX_HOME=str(self.home), CLAUDE_CODE_SESSION_ID=SID, LANEX_DISPLAY_TZ="America/New_York",
                        PATH=f"{bindir}:/usr/bin:/bin", HOME=str(self.tmp), GIT_CONFIG_GLOBAL="/dev/null",
                        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
        self.run_("git", "init", "-q", "--bare", "-b", "main", str(self.tmp / "origin.git"))
        self.run_("git", "clone", "-q", str(self.tmp / "origin.git"), str(self.tmp / "shop"))
        self.shop = self.tmp / "shop"
        (self.shop / "docs" / "log").mkdir(parents=True)
        (self.shop / "docs" / "log" / ".gitkeep").write_text("")
        self.commit(self.shop, "start")
        self.run_("git", "push", "-q", "origin", "main", cwd=self.shop)
        self.lanex("open", "one", "--repo", str(self.shop), "--task", "the search page")
        self.wt = self.tmp / "shop-one"

    def run_(self, *cmd, cwd=None, ok=True):
        r = subprocess.run(cmd, cwd=cwd or self.tmp, env=self.env, capture_output=True, text=True, timeout=60)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def lanex(self, *args, **kw):
        return self.run_("lanex", *args, **kw)

    def commit(self, where, text):
        self.run_("git", "add", "-A", cwd=where)
        self.run_("git", "commit", "-qm", text, cwd=where)

    def look(self, *args, cwd=None):
        r = self.run_(sys.executable, str(LOOK), *args, cwd=cwd or self.wt, ok=False)
        self.assertNotIn("Traceback", r.stderr)
        return r

    def saved_lane(self):
        """The lane one as a finished one leaves it: work merged, the board says stopped."""
        (self.wt / "page.py").write_text("x\n")
        self.commit(self.wt, "the page")
        self.run_("git", "push", "-q", "origin", "HEAD:main", cwd=self.wt)
        self.lanex("state", "one", "stopped", "Task 1 done; next: Task 2, opus")

    def refuses(self, reason, *args):
        r = self.look("--saved", *args)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertRegex(r.stdout, reason)
        return r

    # -- the facts
    def test_the_board_and_the_claims(self):
        self.lanex("state", "one", "running", "step 2 of 4")
        self.lanex("claim", "host-a", "--lane", "one", "--for", "the trial")
        out = self.look().stdout
        self.assertRegex(out, r"(?m)^lane one: running since \d{4}-\d\d-\d\d \d\d:\d\d UTC/\d\d:\d\d [AP]M E[SD]T "
                              r"\(0 min\): step 2 of 4$")
        self.assertIn("the search page", out)
        self.assertRegex(out, r"claims: host-a \(since .*: the trial\)")

    def test_no_claims_is_said(self):
        self.assertIn("claims: none", self.look().stdout)

    def test_uncommitted_unpushed_unmerged(self):
        (self.wt / "a.py").write_text("1\n")
        self.commit(self.wt, "first half")
        (self.wt / "a.py").write_text("2\n")
        (self.wt / "new file.py").write_text("2\n")
        out = self.look().stdout
        self.assertRegex(out, r"uncommitted: 2 files: .*a\.py.*new file\.py")
        self.assertRegex(out, r"not on main: 1 commit \(1 of them pushed nowhere\)")
        self.assertIn("first half", out)
        self.run_("git", "push", "-q", "origin", "one", cwd=self.wt)
        self.assertRegex(self.look().stdout, r"not on main: 1 commit \(all pushed\)")

    def test_a_commit_on_main_under_another_hash_is_merged(self):
        (self.wt / "a.py").write_text("1\n")
        self.commit(self.wt, "the page")
        other = self.tmp / "other"
        self.run_("git", "clone", "-q", str(self.tmp / "origin.git"), str(other))
        (other / "b").write_text("b\n")
        self.commit(other, "other work")
        self.run_("git", "fetch", "-q", str(self.wt), "one", cwd=other)
        self.run_("git", "cherry-pick", "FETCH_HEAD", cwd=other)
        self.run_("git", "push", "-q", "origin", "main", cwd=other)
        self.run_("git", "fetch", "-q", cwd=self.wt)
        self.assertIn("not on main: nothing", self.look().stdout)

    def test_a_stash_of_the_branch(self):
        (self.wt / "docs" / "log" / ".gitkeep").write_text("x")
        self.run_("git", "stash", "-q", cwd=self.wt)
        self.assertRegex(self.look().stdout, r"stashed on one: 1")
        self.refuses("stash")

    def test_newest_log_entry(self):
        p = self.wt / "docs" / "log" / "2026-01-02-0304-one-page.md"
        p.write_text("# page\n")
        self.assertIn(str(p), self.look().stdout)

    def test_the_lane_is_the_sessions_own(self):
        """A session bound to a lane by the hooks, standing elsewhere; and a lane named wins."""
        (self.home / "sessions" / SID).write_text("start=/x\nlane=one\n")
        self.assertIn("lane one: open", self.look(cwd=self.tmp).stdout)
        self.lanex("open", "two", "--repo", str(self.shop))
        out = self.look("one", "two").stdout
        self.assertIn("lane one:", out)
        self.assertIn("lane two:", out)

    def test_background(self):
        p = subprocess.Popen(["sleep", "300"], env=self.env)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        other = subprocess.Popen(["sleep", "301"], env={**self.env, "CLAUDE_CODE_SESSION_ID": "another"})
        self.addCleanup(other.wait)
        self.addCleanup(other.kill)
        time.sleep(0.2)
        out = self.look().stdout
        self.assertRegex(out, rf"(?m)^  {p.pid}, 0 min: sleep 300$")
        self.assertNotIn("sleep 301", out)
        self.assertNotIn("look", out.split("background", 1)[1])

    def test_messages(self):
        (self.home / "msg.conf").write_text("service=x\n")
        (self.home / "fake.one").write_text(
            "7 2026-12-30 10:00 coordinator -> one answer next shown yes: 10% over 50\n"
            "8 2026-12-30 10:01 coordinator -> one note next shown fyi\n"
            "9 2026-12-30 10:02 coordinator -> one question next acked still there?\n"
            "10 2026-12-30 10:03 coordinator -> one note next unshown new note\n")
        out = self.look().stdout
        self.assertIn("7 2026-12-30 10:00", out)
        self.assertIn("10 2026-12-30 10:03", out)
        self.assertNotIn("fyi", out)
        self.assertNotIn("still there", out)
        self.assertFalse((self.home / "msg.calls").exists(), "look called more than list")

    def test_jobs(self):
        (self.home / "whatsup.conf").write_text(f"# a comment\njobs=cat {self.tmp}/queue\n")
        (self.tmp / "queue").write_text(
            "chain fill · lane one · docs/p.md · 2 tasks · abc · running\n  Task 1: the fill\n     41  one:1  running\n"
            "chain x · lane one-more · docs/p.md · 2 tasks · abc · running\n  Task 1: not mine\n"
            "    43  one-20261230-1548:script   script         running\n"
            "    44  one-more-20261230-1548:script   script         running\n")
        out = self.look().stdout
        self.assertIn("the fill", out)
        self.assertIn("    43  one-2026", out)
        self.assertNotIn("one-more", out)
        self.assertNotIn("not mine", out)
        self.refuses("job")

    def test_jobx_without_a_job_runner_is_no_queue(self):
        """jobx lies beside lanex in this repo's bin/, so it can be on the PATH of a host with no job runner."""
        jobx = self.tmp / "bin" / "jobx"
        jobx.write_text("#!/bin/sh\necho 'jobx: no settings' >&2\nexit 3\n")
        jobx.chmod(0o755)
        self.env["JOBX_CONF"] = str(self.tmp / "jobx.json")
        self.assertNotIn("jobs", self.look().stdout)
        (self.tmp / "jobx.json").write_text("{}")
        self.assertIn("jobs: not looked at: jobx: no settings", self.look().stdout)

    # -- what could not be looked at
    def test_a_box_that_is_down_is_said(self):
        (self.home / "msg.conf").write_text("service=x\n")
        (self.home / "box.down").write_text("")
        r = self.look()
        self.assertEqual(r.returncode, 0)
        self.assertRegex(r.stdout, "messages: not looked at: .*cannot be reached")
        self.saved_lane()
        self.refuses("messages: not looked at")

    def test_a_jobs_command_that_fails_is_said(self):
        (self.home / "whatsup.conf").write_text("jobs=false\n")
        self.assertIn("jobs: not looked at", self.look().stdout)

    def test_no_lane(self):
        r = self.look(cwd=self.tmp)
        self.assertEqual(r.returncode, 0)
        self.assertIn("lane: none", r.stdout)
        self.assertIn("no repository here", r.stdout)
        self.assertRegex(r.stdout, "background")
        (self.shop / "x").write_text("x")
        out = self.look(cwd=self.shop).stdout
        self.assertIn("lane: none", out)
        self.assertRegex(out, r"uncommitted: 1 file: ")

    def test_no_board_and_no_lanex(self):
        shutil.rmtree(self.home)
        (self.tmp / "bin" / "lanex").unlink()
        r = self.look(cwd=self.tmp)
        self.assertEqual(r.returncode, 0)
        self.assertIn("lane: none", r.stdout)

    def test_an_unknown_lane(self):
        self.assertRegex(self.look("nope").stdout, "lane nope: not on the board")
        self.refuses("nope", "nope")

    def test_usage(self):
        self.assertEqual(self.look("--what").returncode, 2)
        self.assertEqual(self.look("../x").returncode, 2)

    # -- saved
    def test_saved(self):
        self.saved_lane()
        r = self.look("--saved")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("saved: yes", r.stdout)

    def test_saved_refuses_for_each_reason(self):
        self.saved_lane()
        (self.wt / "y").write_text("y")
        self.refuses("uncommitted")
        self.commit(self.wt, "y")
        self.refuses("not on main")
        self.run_("git", "push", "-q", "origin", "HEAD:main", cwd=self.wt)
        self.lanex("claim", "host-b", "--lane", "one")
        self.refuses("holds host-b")
        self.lanex("release", "host-b")
        self.lanex("state", "one", "running", "x")
        self.refuses("the board says running")
        self.lanex("state", "one", "waiting", "a?")
        self.refuses("the board says waiting")
        self.lanex("state", "one", "stopped", "x")
        self.assertEqual(self.look("--saved").returncode, 0)
        p = subprocess.Popen(["sleep", "300"], env=self.env)
        self.refuses("still running")
        p.kill()
        p.wait()
        (self.home / "msg.conf").write_text("service=x\n")
        (self.home / "fake.one").write_text("10 2026-12-30 10:03 coordinator -> one note next unshown new\n")
        self.refuses("message")

    def test_every_lane_named_counts(self):
        self.saved_lane()
        self.lanex("open", "two", "--repo", str(self.shop))
        self.refuses("two", "one", "two")

    def test_a_closed_lane_is_saved(self):
        """Closed: its worktree, branch and record are gone, and the session's own folder with them."""
        self.saved_lane()
        (self.home / "sessions" / SID).write_text("start=/x\nlane=one\n")
        self.run_("git", "pull", "-q", cwd=self.shop)
        self.lanex("close", "one", cwd=self.shop)
        r = self.look("--saved", cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertRegex(r.stdout, "lane one: closed")

    def test_the_folder_is_gone(self):
        gone = self.tmp / "gone"
        gone.mkdir()
        r = self.run_("sh", "-c", f"cd {gone} && rmdir {gone} && {sys.executable} {LOOK}", ok=False)
        self.assertEqual(r.returncode, 0, r.stderr)

    # -- the coordinator
    def test_the_coordinator_gets_the_board(self):
        self.lanex("open", "two", "--repo", str(self.shop))
        self.lanex("state", "one", "stopped", "done")
        self.lanex("state", "two", "waiting", "which rule?")
        (self.home / "sessions" / "coordinator").write_text(f"session={SID}\n")
        out = self.look(cwd=self.tmp).stdout
        self.assertIn("this session is the coordinator", out)
        self.assertLess(out.index("two  "), out.index("one  "))
        self.assertIn("which rule?", out)
        self.assertEqual(self.look("--saved", cwd=self.tmp).returncode, 1)

    def test_nothing_is_written(self):
        def tree():
            return {str(p): p.stat().st_mtime_ns for p in self.tmp.rglob("*") if p.is_file() and p.name != "index"}
        (self.wt / "x").write_text("x")
        before = tree()
        self.look()
        self.look("--saved")
        self.assertEqual(before, tree())


class Skill(unittest.TestCase):
    """The skill's text: what the session program needs, and the rules it carries."""

    def test_head(self):
        text = SKILL.read_text()
        m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
        self.assertTrue(m)
        head = dict(l.split(": ", 1) for l in m.group(1).splitlines() if ": " in l)
        self.assertEqual(head["name"], "whatsup")
        self.assertIn("what's up", head["description"])
        self.assertLess(len(head["description"]), 1024)
        self.assertLessEqual(len(m.group(2).split()), 900)

    def test_rules(self):
        text = " ".join(SKILL.read_text().split())
        for phrase in ("In progress", "Waiting on the owner", "Done and saved", "Stopped", "Waiting on something else",
                       "lanex msg read --answer", "--saved", "Shall I tell the coordinator and archive myself?",
                       "no hand-over block", "never a question box", "Not run"):
            self.assertIn(phrase, text)
        self.assertNotRegex(text, r"\bLee\b|\bkord\b")

    def test_look_runs(self):
        self.assertTrue(os.access(LOOK, os.X_OK))


if __name__ == "__main__":
    unittest.main()
