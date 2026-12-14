#!/usr/bin/env python3
"""Tests of bin/lanex-msg against a throwaway PostgreSQL cluster (plan 2026-12-14-msgbus.md).

The cluster is made by initdb in a folder under /tmp (a socket's path has 107 bytes at most), listens on a socket
there and on no port, and is stopped with `pg_ctl -m immediate` at the end. The server's programs are found by
`pg_config --bindir`, else /usr/lib/postgresql/*/bin; when they are not there, or when run as root (initdb refuses
it), the file prints one skip line and exits 0. The tests' PATH starts with a folder holding a stand-in `lanex`
that prints nothing and exits 1, so no test ever asks the real board.

Usage: python3 tests/lanex_msg_test.py (or tests/lanex_msg_test.sh, or ./test).
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(REPO, "bin", "lanex-msg")
SKIP = "skip: no PostgreSQL server programs: tests/lanex_msg_test.py not run"

COLUMNS = ["id", "sent", "from_lane", "from_session", "from_host", "to_lane", "kind", "urgency", "body",
           "reply_to", "owner_words", "shown", "shown_by", "shown_to", "reshown", "acked", "ack_note", "expires"]


def server_bindir():
    """The folder holding initdb and pg_ctl, or None."""
    try:
        out = subprocess.run(["pg_config", "--bindir"], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        out = ""
    candidates = [out] if out else []
    candidates += sorted(glob.glob("/usr/lib/postgresql/*/bin"), reverse=True)
    for d in candidates:
        if os.access(os.path.join(d, "initdb"), os.X_OK) and os.access(os.path.join(d, "pg_ctl"), os.X_OK):
            return d
    return None


BINDIR = server_bindir()


def clean_env():
    """The caller's environment without anything that would point psql or lanex-msg elsewhere."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("PG") and k not in ("LANEX_HOME", "LANEX_LANE", "CLAUDE_CODE_SESSION_ID",
                                                    "SLURM_JOB_ID")}
    return env


class Box(unittest.TestCase):
    """A cluster for the whole class, a service file, a LANEX_HOME with msg.conf."""

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(prefix="lmsg.", dir="/tmp")
        cls.data = os.path.join(cls.dir, "data")
        cls.sock = os.path.join(cls.dir, "sock")
        os.mkdir(cls.sock)
        os.mkdir(os.path.join(cls.dir, "empty"))
        env = clean_env()
        subprocess.run([os.path.join(BINDIR, "initdb"), "-D", cls.data, "-A", "trust", "-U", "msg", "-E", "UTF8",
                        "--no-locale", "--no-sync"], check=True, capture_output=True, env=env)
        subprocess.run([os.path.join(BINDIR, "pg_ctl"), "-D", cls.data, "-w", "-l", os.path.join(cls.dir, "log"),
                        "-o", f"-k {cls.sock} -c listen_addresses= -c fsync=off", "start"],
                       check=True, capture_output=True, env=env)
        cls.services = os.path.join(cls.dir, "pg_service.conf")
        with open(cls.services, "w") as f:
            f.write(f"[box]\nhost={cls.sock}\ndbname=postgres\nuser=msg\n\n"
                    f"[down]\nhost={os.path.join(cls.dir, 'empty')}\ndbname=postgres\nuser=msg\n")
        cls.home = os.path.join(cls.dir, "home")
        os.mkdir(cls.home)
        with open(os.path.join(cls.home, "msg.conf"), "w") as f:
            f.write("# the box\nservice=box\n")
        cls.stand_in = os.path.join(cls.dir, "bin")
        os.mkdir(cls.stand_in)
        with open(os.path.join(cls.stand_in, "lanex"), "w") as f:
            f.write("#!/bin/sh\nexit 1\n")
        os.chmod(os.path.join(cls.stand_in, "lanex"), 0o755)

    @classmethod
    def tearDownClass(cls):
        subprocess.run([os.path.join(BINDIR, "pg_ctl"), "-D", cls.data, "-m", "immediate", "stop"],
                       capture_output=True, env=clean_env())
        shutil.rmtree(cls.dir, ignore_errors=True)

    def env(self, **extra):
        env = clean_env()
        env["PATH"] = self.stand_in + os.pathsep + env.get("PATH", "/usr/bin:/bin")
        env["PGSERVICEFILE"] = self.services
        env["LANEX_HOME"] = self.home
        env.update(extra)
        return env

    def run_tool(self, *args, env=None, stdin=None, timeout=30):
        """(code, out, err) of bin/lanex-msg with the tests' environment."""
        p = subprocess.run([TOOL, *args], capture_output=True, text=True, input=stdin, timeout=timeout,
                           env=env if env is not None else self.env())
        return p.returncode, p.stdout, p.stderr

    def rows(self, sql):
        """The rows of a statement on the test box, each a list of strings."""
        p = subprocess.run(["psql", "-X", "-q", "-At", "-F", "\t", "-v", "ON_ERROR_STOP=1", "service=box"],
                           input=sql, capture_output=True, text=True, check=True, env=self.env())
        return [line.split("\t") for line in p.stdout.splitlines()]

    def drop_all(self):
        self.rows("drop table if exists messages cascade; drop table if exists msg_schema;"
                  " drop function if exists lanex_msg_notify() cascade;")


class TestBox(Box):

    def test_cluster_answers(self):
        self.assertEqual(self.rows("select 1"), [["1"]])

    def test_no_conf_is_no_box(self):
        empty = os.path.join(self.dir, "nohome")
        os.makedirs(empty, exist_ok=True)
        code, out, err = self.run_tool("status", env=self.env(LANEX_HOME=empty))
        self.assertEqual(code, 3)
        self.assertEqual(out, "")
        self.assertEqual(err.strip(), "lanex msg: no box here")

    def test_init_makes_the_table_twice(self):
        self.drop_all()
        for _ in range(2):
            code, out, err = self.run_tool("init")
            self.assertEqual((code, out, err), (0, "schema 1\n", ""))
        cols = [r[0] for r in self.rows("select column_name from information_schema.columns"
                                        " where table_name = 'messages' order by ordinal_position")]
        self.assertEqual(cols, COLUMNS)
        self.assertEqual(self.rows("select version from msg_schema"), [["1"]])

    def test_init_trigger_notifies(self):
        self.run_tool("init")
        listener = subprocess.Popen(["psql", "-X", "-q", "-At", "service=box"], stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=self.env())
        try:
            listener.stdin.write("listen lanex_msg;\nselect 'listening';\n")
            listener.stdin.flush()
            self.assertEqual(listener.stdout.readline().strip(), "listening")
            self.rows("insert into messages (from_lane, from_host, to_lane, body) values ('lane-b', 'host-a',"
                      " 'lane-a', 'hello')")
            listener.stdin.write("select 'after';\n")
            listener.stdin.close()
            out = listener.stdout.read()
        finally:
            listener.wait(timeout=10)
        self.assertIn('"lanex_msg" with payload "lane-a"', out)

    def test_status_reachable(self):
        self.run_tool("init")
        code, out, err = self.run_tool("status")
        self.assertEqual(code, 0, err)
        lines = out.splitlines()
        self.assertIn("database: reachable", lines)
        self.assertIn("schema: 1", lines)
        self.assertIn("watcher: none", lines)
        self.assertIn("unread: 0", lines)

    def test_status_before_init(self):
        self.drop_all()
        code, out, err = self.run_tool("status")
        self.assertEqual(code, 0, err)
        self.assertIn("schema: none (lanex msg init)", out.splitlines())
        self.run_tool("init")

    def test_status_database_down(self):
        down = os.path.join(self.dir, "downhome")
        os.makedirs(down, exist_ok=True)
        with open(os.path.join(down, "msg.conf"), "w") as f:
            f.write("service=down\n")
        start = time.monotonic()
        code, out, err = self.run_tool("status", env=self.env(LANEX_HOME=down))
        self.assertLess(time.monotonic() - start, 4)
        self.assertEqual(code, 3)
        self.assertEqual(len(err.splitlines()), 1, err)
        self.assertIn("down", err)
        self.assertNotIn("Traceback", err)

    def test_conf_without_service_is_its_state(self):
        bad = os.path.join(self.dir, "badhome")
        os.makedirs(bad, exist_ok=True)
        with open(os.path.join(bad, "msg.conf"), "w") as f:
            f.write("lanes=lane-a\n")
        code, out, err = self.run_tool("status", env=self.env(LANEX_HOME=bad))
        self.assertEqual(code, 3)
        self.assertIn("service=", err)

    def test_unknown_command_is_usage(self):
        code, out, err = self.run_tool("frobnicate")
        self.assertEqual(code, 2)
        self.assertIn("usage", err.lower())

    def test_no_command_is_usage(self):
        code, out, err = self.run_tool()
        self.assertEqual(code, 2)

    def test_help(self):
        code, out, err = self.run_tool("--help")
        self.assertEqual(code, 0)
        self.assertIn("lanex msg init", out)


class TestMessages(Box):
    """send, read, ack, list, who is who (Task 2)."""

    def setUp(self):
        self.run_tool("init")
        self.rows("truncate messages restart identity cascade")
        for name in ("sessions", "inbox"):
            shutil.rmtree(os.path.join(self.home, name), ignore_errors=True)
            os.makedirs(os.path.join(self.home, name))
        self.lanes(("lane-a", "/nowhere/a", "running"), ("lane-b", "/nowhere/b", "running"),
                   ("lane-s", "/nowhere/s", "stopped"))

    def lanes(self, *entries):
        with open(os.path.join(self.home, "inbox", ".lanes"), "w") as f:
            for e in entries:
                f.write("\t".join(e) + "\n")

    def send(self, to, body, *opts, lane="lane-a", session="s1"):
        env = self.env(LANEX_LANE=lane, CLAUDE_CODE_SESSION_ID=session)
        return self.run_tool("send", *opts, to, body, env=env)

    def as_lane(self, lane, session="s2", **extra):
        return self.env(LANEX_LANE=lane, CLAUDE_CODE_SESSION_ID=session, **extra)

    def put(self, to, body, kind="note", frm="lane-a", col="", val=""):
        c = f", {col}" if col else ""
        v = f", {val}" if val else ""
        self.rows(f"insert into messages (from_lane, from_host, to_lane, kind, body{c})"
                  f" values ('{frm}', 'host-a', '{to}', '{kind}', '{body}'{v})")

    def test_send_prints_the_id_and_stores_the_sender(self):
        code, out, err = self.send("lane-b", "hello")
        self.assertEqual(code, 0, err)
        self.assertRegex(out, r"^\d+\n$")
        r = self.rows("select from_lane, from_session, from_host <> '', to_lane, kind, urgency from messages")
        self.assertEqual(r, [["lane-a", "s1", "t", "lane-b", "note", "next"]])

    def test_send_from_no_lane_is_refused(self):
        code, out, err = self.run_tool("send", "lane-b", "hello")
        self.assertEqual(code, 2)
        self.assertIn("which lane?", err)
        self.assertEqual(self.rows("select count(*) from messages"), [["0"]])

    def test_send_body_byte_for_byte(self):
        bodies = ["it's \"quoted\" \\ back", "line1\nline2\n", "$(touch x) `y` ;drop table messages;--",
                  ":'foo' :bar \\gset", "héllo ✓ 日本", "a" * 4000]
        for b in bodies:
            code, out, err = self.send("lane-b", b)
            self.assertEqual(code, 0, err)
            got = self.rows(f"select encode(convert_to(body,'UTF8'),'hex') from messages where id = {out.strip()}")
            self.assertEqual(bytes.fromhex(got[0][0]).decode(), b)

    def test_send_body_too_long(self):
        self.assertEqual(self.send("lane-b", "a" * 4001)[0], 2)
        self.assertEqual(self.send("lane-b", "")[0], 2)
        self.assertEqual(self.rows("select count(*) from messages"), [["0"]])

    def test_send_stop_is_not_built(self):
        code, out, err = self.send("lane-b", "x", "--urgency", "stop")
        self.assertEqual(code, 1)
        self.assertIn("stop is not built yet (step 5)", err)
        self.assertEqual(self.rows("select count(*) from messages"), [["0"]])

    def test_send_wait_is_not_built(self):
        code, out, err = self.send("lane-b", "x", "--wait")
        self.assertEqual(code, 2)
        self.assertIn("not built yet", err)

    def test_send_as_owner_or_to_owner_is_refused(self):
        self.assertEqual(self.send("lane-b", "x", lane="owner")[0], 1)
        self.assertEqual(self.send("owner", "x")[0], 1)
        self.assertEqual(self.rows("select count(*) from messages"), [["0"]])

    def test_send_reply_to_unknown_id(self):
        code, out, err = self.send("lane-b", "x", "--reply-to", "999")
        self.assertEqual(code, 1)
        self.assertEqual(self.rows("select count(*) from messages"), [["0"]])

    def test_send_reply_to_and_options(self):
        first = self.send("lane-b", "q", "--kind", "question")[1].strip()
        code, out, err = self.send("lane-a", "a", "--kind", "answer", "--reply-to", first, "--urgency", "later",
                                   "--owner-words", "yes", lane="lane-b")
        self.assertEqual(code, 0, err)
        r = self.rows(f"select kind, urgency, reply_to, owner_words from messages where id = {out.strip()}")
        self.assertEqual(r, [["answer", "later", first, "yes"]])

    def test_send_warns_on_a_lane_not_in_the_board(self):
        code, out, err = self.send("lane-z", "x")
        self.assertEqual((code, err.strip()), (0, "lane-z is not a lane here: the message waits"))
        self.assertRegex(out, r"^\d+\n$")
        code, out, err = self.send("lane-s", "x")
        self.assertEqual((code, err.strip()), (0, "lane-s is stopped: the message waits for its next session"))
        code, out, err = self.send("coordinator", "x")
        self.assertEqual((code, err), (0, ""))

    def test_send_owner_words_too_long(self):
        self.assertEqual(self.send("lane-b", "x", "--owner-words", "w" * 1001)[0], 2)
        self.assertEqual(self.rows("select count(*) from messages"), [["0"]])

    def test_read_removes_the_flag_when_nothing_is_left(self):
        self.put("lane-b", "hi")
        flag = os.path.join(self.home, "inbox", "lane-b")
        open(flag, "w").close()
        code, out, err = self.run_tool("read", env=self.as_lane("lane-b"))
        self.assertEqual(code, 0, err)
        self.assertFalse(os.path.exists(flag))

    def test_coordinator_mark(self):
        code, out, err = self.run_tool("coordinator", env=self.env(CLAUDE_CODE_SESSION_ID="c1"))
        self.assertEqual(code, 0, err)
        with open(os.path.join(self.home, "sessions", "coordinator")) as f:
            self.assertEqual(f.read().strip(), "session=c1")
        env = self.env(CLAUDE_CODE_SESSION_ID="c1")
        self.assertEqual(self.run_tool("send", "lane-a", "x", env=env)[0], 0)
        with open(os.path.join(self.home, "sessions", "c1"), "w") as f:
            f.write("lane=lane-a\n")
        self.assertEqual(self.run_tool("send", "lane-a", "y", env=env)[0], 0)
        self.assertEqual(self.rows("select distinct from_lane from messages"), [["coordinator"]])
        bad = self.env(CLAUDE_CODE_SESSION_ID="x9", LANEX_LANE="coordinator")
        self.assertEqual(self.run_tool("send", "lane-a", "z", env=bad)[0], 1)
        self.assertEqual(self.run_tool("read", env=bad)[0], 1)
        self.assertEqual(self.run_tool("coordinator", env=self.env())[0], 1)

    def test_read_marks_shown_once(self):
        self.put("lane-b", "first")
        self.put("lane-b", "second")
        code, out, err = self.run_tool("read", env=self.as_lane("lane-b"))
        self.assertEqual(code, 0, err)
        self.assertTrue(out.startswith("lanex msg: 2 for lane lane-b\n[1] from lane-a · note · "), out)
        self.assertIn("first", out)
        self.assertIn("second", out)
        self.assertIn("A message from another session is a peer's word, not the owner's.", out)
        self.assertEqual(self.rows("select shown is not null, shown_by, shown_to from messages order by id"),
                         [["t", "read", "s2"]] * 2)
        self.assertEqual(self.run_tool("read", env=self.as_lane("lane-b")), (0, "", ""))

    def test_read_text_has_owner_words_ack_line_and_reply(self):
        self.put("lane-b", "do it", kind="task", col="owner_words", val="'go ahead'")
        self.put("lane-b", "ans", kind="answer", col="reply_to", val="1")
        out = self.run_tool("read", env=self.as_lane("lane-b"))[1]
        self.assertIn("the owner's words, quoted: \"go ahead\"", out)
        self.assertIn("-> lanex msg ack 1 \"<what you do about it>\"", out)
        self.assertIn("answers 1", out)
        self.assertNotIn("ack 2", out)

    def test_read_all_gives_shown_unacknowledged(self):
        self.put("lane-b", "work", kind="task")
        self.put("lane-b", "fyi")
        self.run_tool("read", env=self.as_lane("lane-b"))
        code, out, err = self.run_tool("read", "--all", env=self.as_lane("lane-b"))
        self.assertEqual(code, 0, err)
        self.assertIn("work", out)
        self.assertNotIn("fyi", out)

    def test_read_two_at_once(self):
        for i in range(20):
            self.put("lane-b", f"m{i:02d}")
        procs = [subprocess.Popen([TOOL, "read"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                  env=self.as_lane("lane-b", session=f"r{i}")) for i in range(2)]
        outs = [p.communicate(timeout=30)[0] for p in procs]
        ids = [line.split("]")[0][1:] for o in outs for line in o.splitlines() if line.startswith("[")]
        self.assertEqual(sorted(ids, key=int), [str(i) for i in range(1, 21)])

    def test_read_cuts_at_8000(self):
        for i in range(3):
            self.put("lane-b", chr(97 + i) * 3900)
        out = self.run_tool("read", env=self.as_lane("lane-b"))[1]
        self.assertIn("and 1 more: lanex msg read", out)
        self.assertEqual(self.rows("select count(*) from messages where shown is null"), [["1"]])

    def test_read_skips_expired(self):
        self.put("lane-b", "old", col="expires", val="now() - interval '1 hour'")
        self.assertEqual(self.run_tool("read", env=self.as_lane("lane-b")), (0, "", ""))
        self.assertEqual(self.rows("select count(*) from messages where shown is null"), [["1"]])

    def test_ack(self):
        self.put("lane-b", "work", kind="task")
        env = self.as_lane("lane-b")
        self.assertEqual(self.run_tool("ack", "1", "doing it", env=env)[0], 0)
        first = self.rows("select acked, ack_note from messages")
        self.assertEqual(first[0][1], "doing it")
        self.assertEqual(self.run_tool("ack", "1", "again", env=env)[0], 0)
        self.assertEqual(self.rows("select acked, ack_note from messages"), first)
        self.assertEqual(self.run_tool("ack", "1", "x", env=self.as_lane("lane-a"))[0], 1)
        self.assertEqual(self.run_tool("ack", "99", "x", env=env)[0], 1)

    def test_list_marks_nothing(self):
        self.put("lane-b", "one")
        self.put("lane-b", "x" * 100, kind="task")
        self.put("lane-a", "other")
        self.rows("update messages set shown = now() where id = 1")
        before = self.rows("select * from messages order by id")
        code, out, err = self.run_tool("list", "lane-b", env=self.as_lane("lane-b"))
        self.assertEqual(code, 0, err)
        lines = out.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertRegex(lines[0], r"^1 \S+ \S+ lane-a -> lane-b note next shown one$")
        self.assertIn("unshown " + "x" * 60, lines[1])
        self.assertNotIn("x" * 61, lines[1])
        out = self.run_tool("list", "lane-b", "--unread", env=self.as_lane("lane-b"))[1]
        self.assertEqual(len(out.splitlines()), 1)
        self.assertEqual(len(self.run_tool("list", "lane-b", "--since", "2999-01-01T00:00Z")[1].splitlines()), 0)
        self.assertEqual(len(self.run_tool("list", "lane-b", "--since", "2000-01-01T00:00Z")[1].splitlines()), 2)
        self.assertEqual(self.rows("select * from messages order by id"), before)

    def test_lane_from_the_folder(self):
        wt = os.path.join(self.dir, "wt-x")
        os.makedirs(os.path.join(wt, "sub"))
        self.lanes(("lane-x", wt, "running"))
        p = subprocess.run([TOOL, "send", "lane-b", "hi"], capture_output=True, text=True,
                           cwd=os.path.join(wt, "sub"), env=self.env())
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.rows("select from_lane from messages"), [["lane-x"]])

    def test_status_counts_unread(self):
        self.put("lane-b", "one")
        self.put("lane-b", "two")
        out = self.run_tool("status")[1]
        self.assertIn("unread: lane-b 2", out.splitlines())


if __name__ == "__main__":
    if BINDIR is None or os.geteuid() == 0:
        print(SKIP)
        sys.exit(0)
    unittest.main(verbosity=1)
