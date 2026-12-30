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
import json
import os
import re
import shutil
import signal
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
COLUMNS_SEEN = ["message_id", "session", "seen", "seen_by"]

# The box as the schema-1 tool made it (its INIT_SQL, copied, the version 1): a box not yet taken to schema 2.
SCHEMA_1_SQL = r"""
begin;
create table if not exists messages (
  id           bigint generated always as identity primary key,
  sent         timestamptz not null default now(),
  from_lane    text not null,
  from_session text not null default '',
  from_host    text not null,
  to_lane      text not null,
  kind         text not null default 'note' check (kind in ('note','question','answer','task','nudge')),
  urgency      text not null default 'next' check (urgency in ('next','later','stop')),
  body         text not null check (char_length(body) between 1 and 4000),
  reply_to     bigint references messages (id),
  owner_words  text not null default '' check (char_length(owner_words) <= 1000),
  shown        timestamptz, shown_by text, shown_to text,
  reshown      timestamptz,
  acked        timestamptz, ack_note text,
  expires      timestamptz
);
create index if not exists messages_unshown on messages (to_lane) where shown is null;
create index if not exists messages_unacked on messages (to_lane) where shown is not null and acked is null;
create or replace function lanex_msg_notify() returns trigger language plpgsql as $$
begin
  perform pg_notify('lanex_msg', new.to_lane);
  return null;
end;
$$;
drop trigger if exists messages_notify on messages;
create trigger messages_notify after insert on messages for each row execute function lanex_msg_notify();
create table if not exists msg_schema (version int not null);
insert into msg_schema (version) select 1 where not exists (select 1 from msg_schema);
commit;
"""
FIRST_SHOWN = r"(?m)^\[\d+\] from .* · first shown \d\d:\d\d UTC to another session$"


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
        self.rows("drop table if exists message_seen; drop table if exists messages cascade;"
                  " drop table if exists msg_schema;"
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
            self.assertEqual((code, out, err), (0, "schema 2\n", ""))
        cols = [r[0] for r in self.rows("select column_name from information_schema.columns"
                                        " where table_name = 'messages' order by ordinal_position")]
        self.assertEqual(cols, COLUMNS)
        self.assertEqual(self.rows("select version from msg_schema"), [["2"]])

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
        self.assertIn("schema: 2", lines)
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
                  ":'foo' :bar \\gset", "héllo ✓ 日本", "a" * 4000, "u2028 \u2028 u2029 \u2029 nel \x85 end"]
        for b in bodies:
            code, out, err = self.send("lane-b", b)
            self.assertEqual(code, 0, err)
            got = self.rows(f"select encode(convert_to(body,'UTF8'),'hex') from messages where id = {out.strip()}")
            self.assertEqual(bytes.fromhex(got[0][0]).decode(), b)

    def test_read_odd_line_breaks(self):
        body = "one\u2028two\u2029three\x85four"
        self.send("lane-b", body)
        code, out, err = self.run_tool("read", env=self.as_lane("lane-b"))
        self.assertEqual(code, 0, err)
        self.assertIn(body, out)

    def test_send_body_too_long(self):
        self.assertEqual(self.send("lane-b", "a" * 4001)[0], 2)
        self.assertEqual(self.send("lane-b", "")[0], 2)
        self.assertEqual(self.rows("select count(*) from messages"), [["0"]])

    def test_send_stop_is_stored(self):
        code, out, err = self.send("lane-b", "hold on", "--urgency", "stop")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.rows("select urgency, body from messages"), [["stop", "hold on"]])

    def stop_file(self, lane, home=None):
        """The lane's stop file as a list of objects; None when there is none."""
        try:
            with open(os.path.join(home or self.home, "inbox", f".stop.{lane}")) as f:
                return [json.loads(line) for line in f.read().splitlines()]
        except FileNotFoundError:
            return None

    def test_ack_removes_the_stop_from_the_file(self):
        self.assertEqual(self.send("lane-b", "first stop", "--urgency", "stop")[0], 0)
        self.assertEqual(self.send("lane-b", "second stop", "--urgency", "stop")[0], 0)
        self.assertEqual(self.run_tool("read", env=self.as_lane("lane-b"))[0], 0)
        self.assertEqual([r["id"] for r in self.stop_file("lane-b")], [1, 2])
        self.assertEqual(self.run_tool("ack", "1", "held", env=self.as_lane("lane-b")), (0, "acked 1\n", ""))
        self.assertEqual([(r["id"], r["body"]) for r in self.stop_file("lane-b")], [(2, "second stop")])
        self.assertEqual(self.run_tool("ack", "2", "held", env=self.as_lane("lane-b"))[0], 0)
        self.assertIsNone(self.stop_file("lane-b"))

    def test_ack_with_the_box_down_releases_this_host(self):
        down = os.path.join(self.dir, "stophome")
        os.makedirs(os.path.join(down, "inbox"), exist_ok=True)
        with open(os.path.join(down, "msg.conf"), "w") as f:
            f.write("service=down\n")
        with open(os.path.join(down, "inbox", ".stop.lane-b"), "w") as f:
            f.write(json.dumps({"id": 5, "from_lane": "lane-a", "sent": "2026-01-01 00:00", "body": "hold"}) + "\n")
        code, out, err = self.run_tool("ack", "5", "x", env=self.as_lane("lane-b", LANEX_HOME=down))
        self.assertEqual((code, out), (3, ""))
        self.assertEqual(err, "lanex msg: the box is down: stop 5 is released on this host only; acknowledge it"
                              " again when the box is back\n")
        self.assertIsNone(self.stop_file("lane-b", home=down))
        code, out, err = self.run_tool("ack", "6", "x", env=self.as_lane("lane-b", LANEX_HOME=down))
        self.assertEqual(code, 3)
        self.assertIn("cannot be reached", err)

    def test_status_names_pre_and_stops(self):
        lines = self.run_tool("status")[1].splitlines()
        self.assertIn("pre: on", lines)
        self.assertIn("stops: none", lines)
        self.assertEqual(self.send("lane-b", "hold on", "--urgency", "stop")[0], 0)
        self.assertEqual(self.run_tool("read", env=self.as_lane("lane-b"))[0], 0)
        open(os.path.join(self.home, "pre.off"), "w").close()
        try:
            lines = self.run_tool("status")[1].splitlines()
        finally:
            os.remove(os.path.join(self.home, "pre.off"))
        self.assertIn("pre: off (pre.off)", lines)
        self.assertIn("stops: lane-b 1", lines)

    def test_send_wait_shown_in_time(self):
        p = subprocess.Popen([TOOL, "send", "--wait", "6", "lane-b", "x"], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, env=self.env(LANEX_LANE="lane-a"))
        time.sleep(1)
        code, out, _ = self.run_tool("read", env=self.as_lane("lane-b"))
        self.assertEqual(code, 0)
        self.assertIn("[1] from lane-a", out)
        out, err = p.communicate(timeout=10)
        self.assertEqual((p.returncode, out), (0, "1\n"), err)

    def test_send_wait_not_shown_is_4(self):
        t0 = time.monotonic()
        code, out, err = self.send("lane-b", "x", "--wait", "2")
        self.assertEqual((code, out), (4, "1\n"), err)
        self.assertGreaterEqual(time.monotonic() - t0, 2)
        self.assertEqual(self.rows("select shown is null from messages"), [["t"]])

    def test_send_wait_needs_seconds(self):
        self.assertEqual(self.send("lane-b", "x", "--wait", "soon")[0], 2)
        self.assertEqual(self.rows("select count(*) from messages"), [["0"]])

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

    def read_two_at_once(self, sessions):
        for i in range(20):
            self.put("lane-b", f"m{i:02d}")
        procs = [subprocess.Popen([TOOL, "read"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                  env=self.as_lane("lane-b", session=s)) for s in sessions]
        outs = [p.communicate(timeout=30)[0] for p in procs]
        return [[line.split("]")[0][1:] for line in o.splitlines() if line.startswith("[")] for o in outs]

    def test_read_two_at_once(self):
        # One session reading twice at once: each message exactly once, whether the reads overlap (the row lock)
        # or not (seen by the session). Two sessions of one lane: each may be shown every message (new to a
        # session, schema 2), never one twice, and none lost (msgbus flow Task 4: the old assertion held only
        # when the two sessions' reads overlapped).
        ids = [i for o in self.read_two_at_once(["r0", "r0"]) for i in o]
        self.assertEqual(sorted(ids, key=int), [str(i) for i in range(1, 21)])
        self.rows("delete from message_seen; delete from messages")
        outs = self.read_two_at_once(["r1", "r2"])
        for o in outs:
            self.assertEqual(len(o), len(set(o)))
        self.assertEqual(sorted({i for o in outs for i in o}, key=int), [str(i) for i in range(21, 41)])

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

    def test_read_by_a_second_session(self):
        self.put("lane-b", "first", kind="answer")
        self.put("lane-b", "second", kind="answer")
        code, out, err = self.run_tool("read", env=self.as_lane("lane-b", session="s2"))
        self.assertEqual(code, 0, err)
        self.assertIn("first", out)
        self.assertIn("second", out)
        self.assertNotIn("first shown", out)
        code, out, err = self.run_tool("read", env=self.as_lane("lane-b", session="s3"))
        self.assertEqual(code, 0, err)
        self.assertIn("first", out)
        self.assertIn("second", out)
        self.assertEqual(len(re.findall(FIRST_SHOWN, out)), 2, out)
        self.assertEqual(self.run_tool("read", env=self.as_lane("lane-b", session="s3")), (0, "", ""))
        self.assertEqual(self.rows("select shown_to from messages order by id"), [["s2"], ["s2"]])

    def test_read_without_a_session_id_is_lane_wide(self):
        self.put("lane-b", "taken an hour ago", col="shown, shown_by, shown_to",
                 val="now() - interval '1 hour', 'read', 's9'")
        self.put("lane-b", "never shown")
        env = self.env(LANEX_LANE="lane-b")
        code, out, err = self.run_tool("read", env=env)
        self.assertEqual(code, 0, err)
        self.assertIn("never shown", out)
        self.assertNotIn("taken an hour ago", out)
        self.assertEqual(self.rows("select count(*) from message_seen"), [["0"]])
        self.assertEqual(self.run_tool("read", env=env), (0, "", ""))
        self.assertEqual(self.rows("select count(*) from message_seen"), [["0"]])

    def test_senders_side_is_the_first_showing(self):
        self.put("lane-b", "one")
        self.assertEqual(self.run_tool("read", env=self.as_lane("lane-b", session="s2"))[0], 0)
        out = self.run_tool("list", "lane-b", env=self.as_lane("lane-b"))[1]
        self.assertRegex(out, r"^1 \S+ \S+ lane-a -> lane-b note next shown one\n$")
        self.assertIn("unread: 0", self.run_tool("status")[1].splitlines())
        flag = os.path.join(self.home, "inbox", "lane-b")
        open(flag, "w").close()
        code, out, err = self.run_tool("watch", "--once")
        self.assertEqual(code, 0, err)
        self.assertFalse(os.path.exists(flag))
        p = subprocess.Popen([TOOL, "send", "--wait", "2", "lane-b", "two"], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, env=self.env(LANEX_LANE="lane-a"))
        time.sleep(0.5)
        code, out, _ = self.run_tool("read", env=self.as_lane("lane-b", session="s2"))
        self.assertIn("two", out)
        out, err = p.communicate(timeout=10)
        self.assertEqual((p.returncode, out), (0, "2\n"), err)

    def ans(self, body, words):
        self.put("lane-b", body, kind="answer", col="owner_words", val=f"'{words}'")

    def test_read_answer_gives_the_newest_waiting_one(self):
        self.ans("on the wipe: go", "Approve as is")
        self.put("lane-b", "a note between")
        self.ans("on the copy: go", "yes")
        self.assertEqual(self.run_tool("read", env=self.as_lane("lane-b"))[0], 0)
        code, out, err = self.run_tool("read", "--answer", env=self.as_lane("lane-b"))
        self.assertEqual(code, 0, err)
        self.assertRegex(out, r"^lanex msg: 1 for lane lane-b\n\[3\] from lane-a · answer · \S+ \S+ UTC\n"
                              r"on the copy: go\nthe owner's words, quoted: \"yes\"\n"
                              r"-> lanex msg ack 3 \"<what you did with it>\"\n"
                              r"A message from another session is a peer's word, not the owner's\.\n$")
        self.assertNotIn("on the wipe", out)
        self.assertNotIn("a note between", out)

    def test_read_answer_skips_acked(self):
        self.ans("on the wipe: go", "Approve as is")
        self.put("lane-b", "a note between")
        self.ans("on the copy: go", "yes")
        self.rows("update messages set acked = now() where id = 3")
        code, out, err = self.run_tool("read", "--answer", env=self.as_lane("lane-b"))
        self.assertEqual(code, 0, err)
        self.assertIn("[1] from lane-a · answer", out)
        self.assertIn("-> lanex msg ack 1 \"<what you did with it>\"", out)
        self.assertNotIn("on the copy", out)
        self.rows("update messages set acked = now() where id = 1")
        self.assertEqual(self.run_tool("read", "--answer", env=self.as_lane("lane-b"))[:2], (1, ""))

    def test_read_answer_needs_the_owners_words(self):
        self.ans("no words in it", "")
        self.assertEqual(self.run_tool("read", "--answer", env=self.as_lane("lane-b"))[:2], (1, ""))

    def test_read_answer_none(self):
        self.assertEqual(self.run_tool("read", "--answer", env=self.as_lane("lane-b")),
                         (1, "", "lanex msg: no answer with the owner's words waits for lane lane-b\n"))

    def test_read_answer_marks_as_a_showing(self):
        self.ans("never shown", "yes")
        self.assertEqual(self.run_tool("read", "--answer", env=self.as_lane("lane-b"))[0], 0)
        self.assertEqual(self.rows("select shown is not null, shown_by, shown_to from messages where id = 1"),
                         [["t", "read", "s2"]])
        self.assertEqual(self.rows("select session, seen_by from message_seen where message_id = 1"),
                         [["s2", "read"]])
        self.put("lane-b", "shown before", kind="answer", col="owner_words, shown, shown_by, shown_to",
                 val="'go', now() - interval '1 hour', 'UserPromptSubmit', 's9'")
        code, out, err = self.run_tool("read", "--answer", env=self.as_lane("lane-b"))
        self.assertEqual(code, 0, err)
        self.assertIn("shown before", out)
        self.assertEqual(self.rows("select shown_by, shown_to from messages where id = 2"),
                         [["UserPromptSubmit", "s9"]])
        self.assertEqual(self.rows("select session from message_seen where message_id = 2"), [["s2"]])

    def test_read_answer_with_all_is_usage(self):
        self.assertEqual(self.run_tool("read", "--answer", "--all", env=self.as_lane("lane-b"))[0], 2)

    def test_status_counts_unread(self):
        self.put("lane-b", "one")
        self.put("lane-b", "two")
        out = self.run_tool("status")[1]
        self.assertIn("unread: lane-b 2", out.splitlines())


class TestWatch(Box):
    """watch [--once], the flags, .watch, .lanes, old session files, status's watcher line (Task 3). The class
    has its own cluster, which some tests stop, start or freeze."""

    def setUp(self):
        self.start_cluster()
        self.run_tool("init")
        self.rows("truncate messages restart identity cascade")
        for name in ("sessions", "inbox", "lanes"):
            shutil.rmtree(os.path.join(self.home, name), ignore_errors=True)
        for name in ("sessions", "inbox"):
            os.makedirs(os.path.join(self.home, name))
        self.watchers = []

    def tearDown(self):
        for p in self.watchers:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
        self.cont_cluster()
        self.start_cluster()

    # -- the cluster --

    def pg_ctl(self, *args):
        return subprocess.run([os.path.join(BINDIR, "pg_ctl"), "-D", self.data, *args], capture_output=True,
                              env=clean_env())

    def start_cluster(self):
        if self.pg_ctl("status").returncode != 0:
            self.pg_ctl("-w", "-l", os.path.join(self.dir, "log"), "-o",
                        f"-k {self.sock} -c listen_addresses= -c fsync=off", "start")

    def stop_cluster(self):
        self.pg_ctl("-m", "fast", "-w", "stop")

    def server_pids(self):
        """The postmaster's PID (postmaster.pid's first line) and its children's, from /proc."""
        with open(os.path.join(self.data, "postmaster.pid")) as f:
            main = int(f.readline())
        pids = [main]
        for d in os.listdir("/proc"):
            if d.isdigit():
                try:
                    with open(f"/proc/{d}/stat") as f:
                        stat = f.read()
                except OSError:
                    continue
                if int(stat.rsplit(")", 1)[1].split()[1]) == main:
                    pids.append(int(d))
        return pids

    def freeze_cluster(self):
        self.frozen = self.server_pids()
        for pid in self.frozen:
            os.kill(pid, signal.SIGSTOP)

    def cont_cluster(self):
        for pid in getattr(self, "frozen", []):
            try:
                os.kill(pid, signal.SIGCONT)
            except OSError:
                pass
        self.frozen = []

    # -- the watcher --

    def inbox(self, name):
        return os.path.join(self.home, "inbox", name)

    def watch_time(self):
        try:
            with open(self.inbox(".watch")) as f:
                return int(f.read().strip())
        except (OSError, ValueError):
            return None

    def start_watch(self, *args):
        log = open(os.path.join(self.dir, f"watch.{len(self.watchers)}.log"), "w")
        p = subprocess.Popen([TOOL, "watch", *args], stdout=log, stderr=log, env=self.env())
        log.close()
        self.watchers.append(p)
        self.wait_for(lambda: self.watch_time() is not None, 15, "the watcher's first round")
        return p

    def watch_log(self):
        with open(os.path.join(self.dir, f"watch.{len(self.watchers) - 1}.log")) as f:
            return f.read()

    def wait_for(self, check, seconds, what):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if check():
                return
            time.sleep(0.1)
        self.fail(f"not within {seconds} s: {what}")

    def put(self, to):
        self.rows(f"insert into messages (from_lane, from_host, to_lane, body) values ('lane-a', 'host-a', '{to}', 'x')")

    # -- the tests --

    def test_watch_once_sets_and_removes_flags(self):
        self.put("lane-a")
        open(self.inbox("lane-c"), "w").close()
        code, out, err = self.run_tool("watch", "--once")
        self.assertEqual(code, 0, err)
        self.assertTrue(os.path.exists(self.inbox("lane-a")))
        self.assertFalse(os.path.exists(self.inbox("lane-c")))
        self.assertLess(abs(self.watch_time() - time.time()), 5)

    def put_stop(self, to, body="hold on", expires=None):
        exp = f"now() + interval '{expires}'" if expires else "null"
        return int(self.rows(f"insert into messages (from_lane, from_host, to_lane, urgency, body, expires) values"
                             f" ('lane-a', 'host-a', '{to}', 'stop', '{body}', {exp}) returning id")[0][0])

    def stop_lines(self, lane):
        try:
            with open(self.inbox(f".stop.{lane}")) as f:
                return [json.loads(line) for line in f.read().splitlines()]
        except FileNotFoundError:
            return None

    def test_sweep_writes_and_removes_the_stop_file(self):
        mid = self.put_stop("lane-b", "hold lane b")
        self.assertEqual(self.run_tool("watch", "--once")[0], 0)
        lines = self.stop_lines("lane-b")
        self.assertEqual(len(lines), 1)
        self.assertEqual((lines[0]["id"], lines[0]["body"], lines[0]["from_lane"]), (mid, "hold lane b", "lane-a"))
        self.assertEqual(sorted(lines[0]), ["body", "from_lane", "id", "sent"])
        self.rows(f"update messages set acked = now() where id = {mid}")
        self.assertEqual(self.run_tool("watch", "--once")[0], 0)
        self.assertIsNone(self.stop_lines("lane-b"))

    def test_a_notification_writes_the_stop_file(self):
        self.start_watch()
        mid = self.put_stop("lane-b")
        self.wait_for(lambda: (self.stop_lines("lane-b") or [{}])[0].get("id") == mid, 3, "lane-b's stop file")

    def test_an_expired_stop_is_not_in_the_file(self):
        self.put_stop("lane-b", expires="-1 hour")
        self.assertEqual(self.run_tool("watch", "--once")[0], 0)
        self.assertIsNone(self.stop_lines("lane-b"))
        live = self.put_stop("lane-b", "still holds", expires="1 hour")
        self.assertEqual(self.run_tool("watch", "--once")[0], 0)
        self.assertEqual([r["id"] for r in self.stop_lines("lane-b")], [live])

    def test_watch_flags_a_new_row_within_3s(self):
        self.start_watch()
        self.put("lane-b")
        self.wait_for(lambda: os.path.exists(self.inbox("lane-b")), 3, "the flag of lane-b")

    def test_watch_survives_the_database(self):
        self.start_watch("--sweep", "5")
        self.stop_cluster()
        time.sleep(2)
        self.start_cluster()
        self.put("lane-d")
        self.wait_for(lambda: os.path.exists(self.inbox("lane-d")), 70, "the flag of lane-d after a restart")
        self.assertIn("the connection ended", self.watch_log())

    def test_watch_time_stands_while_the_database_is_down(self):
        self.start_watch("--sweep", "1")
        self.stop_cluster()
        time.sleep(1.5)
        before = self.watch_time()
        time.sleep(5)
        self.assertEqual(self.watch_time(), before)
        self.start_cluster()
        self.wait_for(lambda: self.watch_time() != before, 20, ".watch moving again")

    def test_watch_second_one_ends(self):
        self.start_watch()
        code, out, err = self.run_tool("watch", timeout=10)
        self.assertEqual(code, 1)
        self.assertEqual(err.strip(), "lanex msg: a watcher runs")

    def test_watch_replaces_a_hung_connection(self):
        p = self.start_watch("--sweep", "5")
        self.freeze_cluster()
        time.sleep(15)
        self.cont_cluster()
        before = self.watch_time()
        self.wait_for(lambda: self.watch_time() != before, 30, ".watch moving after the freeze")
        self.assertIsNone(p.poll())
        self.assertIn("no answer within 10 s", self.watch_log())

    def test_watch_ends_on_sigterm_with_its_psql(self):
        p = self.start_watch()
        kids = [d for d in os.listdir("/proc") if d.isdigit() and self.ppid(d) == p.pid]
        self.assertTrue(kids)
        p.terminate()
        self.assertEqual(p.wait(timeout=10), 0)
        time.sleep(0.5)
        for d in kids:
            self.assertFalse(os.path.exists(f"/proc/{d}") and self.ppid(d) == p.pid)

    def ppid(self, d):
        try:
            with open(f"/proc/{d}/stat") as f:
                return int(f.read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            return None

    def test_watch_flags_only_lane_names(self):
        self.put("Bad/../x")
        self.put("lane-e")
        code, out, err = self.run_tool("watch", "--once")
        self.assertEqual(code, 0, err)
        self.assertEqual(sorted(n for n in os.listdir(os.path.join(self.home, "inbox")) if not n.startswith(".")),
                         ["lane-e"])

    def test_watch_writes_the_lanes_file(self):
        os.makedirs(os.path.join(self.home, "lanes"))
        with open(os.path.join(self.home, "lanes", "lane-a"), "w") as f:
            f.write("repo=/r\nworktree=/r-lane-a\nstate=stopped\n")
        code, out, err = self.run_tool("watch", "--once")
        self.assertEqual(code, 0, err)
        with open(self.inbox(".lanes")) as f:
            self.assertEqual(f.read(), "lane-a\t/r-lane-a\tstopped\n")

    # -- a host without the board: .lanes asked of lanex --

    def ask_lanex(self, body):
        """watch --once with no lanes/ folder and a lanex that logs its arguments, then runs `body` (sh). Returns
        (the calls, .lanes)."""
        folder = os.path.join(self.dir, "asked")
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
        log = os.path.join(folder, "calls")
        with open(os.path.join(folder, "lanex"), "w") as f:
            f.write(f'#!/bin/sh\necho "lanex $*" >> "{log}"\n{body}\n')
        os.chmod(os.path.join(folder, "lanex"), 0o755)
        env = self.env()
        env["PATH"] = folder + os.pathsep + env["PATH"]
        code, out, err = self.run_tool("watch", "--once", env=env)
        self.assertEqual(code, 0, err)
        with open(log) as f, open(self.inbox(".lanes")) as g:
            return [line.rstrip() for line in f.read().splitlines()], g.read()

    def test_watch_asks_a_board_elsewhere_once(self):
        """One call however many lanes: each is an SSH login where the board is on another host."""
        calls, lanes = self.ask_lanex("printf 'lane-a\\t/r-lane-a\\tstopped\\nlane-b\\t/r-lane-b\\trunning\\n'")
        self.assertEqual(calls, ["lanex lanes"])
        self.assertEqual(lanes, "lane-a\t/r-lane-a\tstopped\nlane-b\t/r-lane-b\trunning\n")

    def test_watch_asks_an_older_lanex_lane_by_lane(self):
        calls, lanes = self.ask_lanex(
            "case \"$*\" in lanes) exit 2 ;; '') echo 'lane-a - - opus running' ;;"
            " 'show lane-a') printf 'worktree=/r-lane-a\\nstate=running\\n' ;; *) exit 2 ;; esac")
        self.assertEqual(calls, ["lanex lanes", "lanex", "lanex show lane-a"])
        self.assertEqual(lanes, "lane-a\t/r-lane-a\trunning\n")

    def test_watch_keeps_the_lanes_when_the_board_is_unreachable(self):
        with open(self.inbox(".lanes"), "w") as f:
            f.write("lane-a\t/r-lane-a\trunning\n")
        calls, lanes = self.ask_lanex("exit 3")
        self.assertEqual(calls, ["lanex lanes"])
        self.assertEqual(lanes, "lane-a\t/r-lane-a\trunning\n")

    def test_watch_removes_old_session_files(self):
        folder = os.path.join(self.home, "sessions")
        for name, days in (("old", 40), ("new", 1), ("coordinator", 40)):
            path = os.path.join(folder, name)
            with open(path, "w") as f:
                f.write("lane=lane-a\n" if name != "coordinator" else "session=s9\n")
            t = time.time() - days * 86400
            os.utime(path, (t, t))
        code, out, err = self.run_tool("watch", "--once")
        self.assertEqual(code, 0, err)
        self.assertEqual(sorted(os.listdir(folder)), ["coordinator", "new"])

    def test_watch_once_with_the_database_down(self):
        self.stop_cluster()
        code, out, err = self.run_tool("watch", "--once")
        self.assertEqual(code, 3)
        self.assertIn("cannot be reached", err)
        self.assertIsNone(self.watch_time())

    def test_status_names_a_dead_watcher(self):
        with open(self.inbox(".watch"), "w") as f:
            f.write(f"{int(time.time()) - 200}\n")
        self.assertIn("watcher: dead (3 min)", self.run_tool("status")[1].splitlines())
        with open(self.inbox(".watch"), "w") as f:
            f.write(f"{int(time.time()) - 7}\n")
        self.assertRegex(self.run_tool("status")[1], r"(?m)^watcher: [78] s ago$")
        os.remove(self.inbox(".watch"))
        self.assertIn("watcher: none", self.run_tool("status")[1].splitlines())


PASS_PSQL = """#!/usr/bin/env python3
# A stand-in psql for the tests: passes everything to the real one, but never passes on a `commit;`
# (it then holds until it is killed), so the hook's commit is never answered.
import os, subprocess, sys, threading, time
real = subprocess.Popen(["REAL", *sys.argv[1:]], stdin=subprocess.PIPE)
def pump():
    while True:
        chunk = os.read(0, 65536)
        if not chunk:
            break
        if b"commit;" in chunk:
            while True:
                time.sleep(1)
        os.write(real.stdin.fileno(), chunk)
    real.stdin.close()
threading.Thread(target=pump, daemon=True).start()
sys.exit(real.wait())
"""

SLOW_PSQL = """#!/bin/sh
# A stand-in psql for the tests: counts its calls, waits SLOW seconds, then is the real one.
echo x >> "$COUNT"
sleep "${SLOW:-0}"
exec REAL "$@"
"""


class TestHooks(Box):
    """lanex-msg hook <event> (Task 4). Each test has its own LANEX_HOME, whose .lanes names a temporary
    worktree as lane-a; the hooks' input is fed on stdin as the session program does."""

    def setUp(self):
        self.run_tool("init")
        self.rows("truncate messages restart identity cascade")
        self.h = tempfile.mkdtemp(prefix="h.", dir=self.dir)
        self.wt = tempfile.mkdtemp(prefix="wt.", dir=self.dir)
        for name in ("sessions", "inbox"):
            os.makedirs(os.path.join(self.h, name))
        self.conf("service=box\n")
        with open(os.path.join(self.h, "inbox", ".lanes"), "w") as f:
            f.write(f"lane-a\t{self.wt}\trunning\nlane-b\t{self.wt}-b\trunning\n")
        self.real_psql = shutil.which("psql")
        self.count = os.path.join(self.h, "psql.count")

    def conf(self, text):
        with open(os.path.join(self.h, "msg.conf"), "w") as f:
            f.write(text)

    def hook_env(self, **extra):
        return self.env(LANEX_HOME=self.h, **extra)

    def psql_env(self, text, **extra):
        """A PATH whose psql is the stand-in `text`; returns the environment."""
        folder = tempfile.mkdtemp(prefix="psql.", dir=self.dir)
        path = os.path.join(folder, "psql")
        with open(path, "w") as f:
            f.write(text.replace("REAL", self.real_psql))
        os.chmod(path, 0o755)
        env = self.hook_env(COUNT=self.count, **extra)
        env["PATH"] = folder + os.pathsep + env["PATH"]
        return env

    def calls(self):
        try:
            with open(self.count) as f:
                return len(f.read().split())
        except OSError:
            return 0

    def hook(self, event, env=None, raw=None, limit=1.2, **fields):
        """(stdout, seconds) of one hook call; its exit is always 0 (a hook never exits 2)."""
        data = {"session_id": "sess-1", "transcript_path": "/x", "cwd": self.wt, "hook_event_name": event}
        data.update(fields)
        t0 = time.monotonic()
        p = subprocess.run([TOOL, "hook", event], input=raw if raw is not None else json.dumps(data),
                           capture_output=True, text=True, timeout=20, env=env or self.hook_env())
        took = time.monotonic() - t0
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, "")
        if limit:
            self.assertLess(took, limit, f"{event} took {took:.2f} s")
        return p.stdout, took

    def text(self, out, event):
        """The text a hook's output carries (the JSON's reason or additionalContext)."""
        data = json.loads(out)
        if event == "Stop":
            self.assertEqual(data["decision"], "block")
            return data["reason"]
        self.assertEqual(data["hookSpecificOutput"]["hookEventName"], event)
        return data["hookSpecificOutput"]["additionalContext"]

    def put(self, to, body, **cols):
        names = ["from_lane", "from_host", "to_lane", "body", *cols]
        values = ["lane-x", "host-a", to, body, *cols.values()]
        quoted = ", ".join("now()" if v == "now()" else f"'{v}'" for v in values)
        return self.rows(f"insert into messages ({', '.join(names)}) values ({quoted}) returning id")[0][0]

    def state(self, mid):
        return self.rows(f"select shown is not null, coalesce(shown_by, ''), coalesce(shown_to, ''),"
                         f" reshown is not null from messages where id = {mid}")[0]

    def flag(self, lane="lane-a"):
        return os.path.join(self.h, "inbox", lane)

    def touch(self, path, age=0):
        open(path, "a").close()
        t = time.time() - age
        os.utime(path, (t, t))

    # -- silent --

    def assert_silent(self, event="UserPromptSubmit", env=None, **fields):
        mid = self.put("lane-a", "hello")
        self.touch(self.flag())
        out, _ = self.hook(event, env=env, **fields)
        self.assertEqual(out, "")
        self.assertEqual(self.state(mid)[0], "f")

    def test_hook_no_conf_is_silent(self):
        os.remove(os.path.join(self.h, "msg.conf"))
        self.assert_silent()
        self.assert_silent("PostToolUse")

    def test_hook_no_lane_is_silent(self):
        self.assert_silent(cwd="/")

    def test_hook_subagent_is_silent(self):
        self.assert_silent(agent_id="agent-1")
        self.assert_silent("PostToolUse", agent_id="agent-1")

    def test_hook_in_a_job_is_silent(self):
        self.assert_silent(env=self.hook_env(SLURM_JOB_ID="1"))

    # -- a lane opened after inbox/.lanes was made --

    def open_lane(self, lane, age_lanes_file=10):
        """lanes/<lane> as `lanex open` writes it, on a worktree of its own, the lanes/ folder newer than
        inbox/.lanes by `age_lanes_file` seconds; returns the worktree."""
        wt = tempfile.mkdtemp(prefix="wt.", dir=self.dir)
        folder = os.path.join(self.h, "lanes")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, lane), "w") as f:
            f.write(f"repo=/r\nworktree={wt}\nbranch={lane}\nstate=open\nnote=no session yet\n")
        now = time.time()
        os.utime(folder, (now, now))
        old = now - age_lanes_file
        os.utime(os.path.join(self.h, "inbox", ".lanes"), (old, old))
        return wt

    def test_hook_finds_a_lane_opened_after_the_lanes_file(self):
        wt = self.open_lane("lane-c")
        mid = self.put("lane-c", "to the new lane")
        out, _ = self.hook("UserPromptSubmit", cwd=wt)
        self.assertIn("to the new lane", self.text(out, "UserPromptSubmit"))
        self.assertEqual(self.state(mid)[0], "t")
        with open(os.path.join(self.h, "inbox", ".lanes")) as f:
            self.assertEqual(f.read(), f"lane-c\t{wt}\topen\n")

    def test_hook_leaves_the_lanes_file_when_lanes_is_older(self):
        wt = self.open_lane("lane-c", age_lanes_file=-10)
        path = os.path.join(self.h, "inbox", ".lanes")
        with open(path) as f:
            before = f.read()
        self.assert_silent(cwd=wt)
        with open(path) as f:
            self.assertEqual(f.read(), before)

    def test_hook_known_folder_does_not_rewrite_the_lanes_file(self):
        self.open_lane("lane-c")
        path = os.path.join(self.h, "inbox", ".lanes")
        with open(path) as f:
            before = f.read()
        out, _ = self.hook("UserPromptSubmit")       # cwd lane-a's worktree, in the old file
        self.assertEqual(out, "")
        with open(path) as f:
            self.assertEqual(f.read(), before)

    def test_hook_lane_not_in_lanes_setting_is_silent(self):
        self.conf("service=box\nlanes=lane-b\n")
        self.assert_silent()
        self.conf("service=box\nlanes=lane-b, lane-a\n")
        out, _ = self.hook("UserPromptSubmit")
        self.assertIn("hello", self.text(out, "UserPromptSubmit"))

    def test_hook_bad_input_is_silent(self):
        for raw in ("", "not json", "[1, 2]", '{"session_id": 5}'):
            out, _ = self.hook("UserPromptSubmit", raw=raw)
            self.assertEqual(out, "")

    def test_a_showing_writes_the_stop_file(self):
        mid = int(self.put("lane-a", "hold lane a", urgency="stop"))
        self.assertIn("hold lane a", self.text(self.hook("UserPromptSubmit")[0], "UserPromptSubmit"))
        with open(os.path.join(self.h, "inbox", ".stop.lane-a")) as f:
            lines = [json.loads(line) for line in f.read().splitlines()]
        self.assertEqual([(r["id"], r["body"]) for r in lines], [(mid, "hold lane a")])

    def test_hook_unknown_event_is_silent(self):
        self.assert_silent("Notification")

    # -- at a tool call --

    def test_post_tool_use_without_flag_touches_nothing(self):
        mid = self.put("lane-a", "hello")
        out, _ = self.hook("PostToolUse", tool_name="Bash")
        self.assertEqual(out, "")
        self.assertEqual(self.state(mid)[0], "f")
        trace = os.path.join(self.h, "trace")
        p = subprocess.run(["strace", "-f", "-e", "trace=execve,connect", "-o", trace, TOOL, "hook", "PostToolUse"],
                           input=json.dumps({"session_id": "sess-1", "cwd": self.wt}), capture_output=True,
                           text=True, env=self.hook_env())
        if p.returncode != 0 and not os.path.exists(trace):
            print("skip: strace cannot trace here", file=sys.stderr)
            return
        with open(trace) as f:
            seen = f.read()
        self.assertIn("lanex-msg", seen)          # the trace did follow the tool
        self.assertNotIn("psql", seen)
        self.assertNotIn("connect(", seen)

    def test_post_tool_use_with_flag_shows_next_not_later(self):
        nxt = self.put("lane-a", "the next one")
        later = self.put("lane-a", "the later one", urgency="later")
        self.touch(self.flag())
        out, _ = self.hook("PostToolUse", tool_name="Bash")
        text = self.text(out, "PostToolUse")
        self.assertIn("the next one", text)
        self.assertNotIn("the later one", text)
        self.assertEqual(self.state(nxt), ["t", "PostToolUse", "sess-1", "f"])
        self.assertEqual(self.state(later)[0], "f")
        self.assertTrue(os.path.exists(self.flag()))

    def test_hook_odd_line_breaks(self):
        body = "one\u2028two\u2029three\x85four"
        self.rows("insert into messages (from_lane, from_host, to_lane, body) values"
                  " ('lane-x', 'host-a', 'lane-a', U&'one\\2028two\\2029three\\0085four')")
        out, _ = self.hook("UserPromptSubmit")
        self.assertIn(body, self.text(out, "UserPromptSubmit"))

    def test_post_tool_use_failure_shows_too(self):
        self.put("lane-a", "after a failure")
        self.touch(self.flag())
        out, _ = self.hook("PostToolUseFailure", tool_name="Bash")
        self.assertIn("after a failure", self.text(out, "PostToolUseFailure"))

    def test_post_tool_use_flag_and_nothing_removes_the_flag(self):
        self.touch(self.flag(), age=5)
        out, _ = self.hook("PostToolUse")
        self.assertEqual(out, "")
        self.assertFalse(os.path.exists(self.flag()))
        self.put("lane-a", "only later", urgency="later")
        self.touch(self.flag(), age=5)
        out, _ = self.hook("PostToolUse")
        self.assertEqual(out, "")
        self.assertFalse(os.path.exists(self.flag()))

    def test_a_flag_newer_than_the_question_stays(self):
        self.touch(self.flag(), age=-30)     # set (by the watcher) after the hook asked
        out, _ = self.hook("PostToolUse")
        self.assertEqual(out, "")
        self.assertTrue(os.path.exists(self.flag()))

    # -- at a turn's end --

    def test_stop_shows_later_and_blocks(self):
        mid = self.put("lane-a", "for the end", urgency="later")
        out, _ = self.hook("Stop", stop_hook_active=False)
        text = self.text(out, "Stop")
        self.assertIn("for the end", text)
        self.assertIn("lanex msg: 1 for lane lane-a", text)
        self.assertEqual(self.state(mid)[:2], ["t", "Stop"])

    def test_stop_with_nothing_is_silent(self):
        out, _ = self.hook("Stop", stop_hook_active=False)
        self.assertEqual(out, "")

    def test_stop_reshows_an_unacknowledged_task_once(self):
        task = self.put("lane-a", "do it", kind="task", shown="now()", shown_by="read")
        acked = self.put("lane-a", "done one", kind="task", shown="now()", acked="now()")
        out, _ = self.hook("Stop", stop_hook_active=False)
        text = self.text(out, "Stop")
        self.assertIn("do it", text)
        self.assertIn(f"lanex msg ack {task}", text)
        self.assertNotIn("done one", text)
        self.assertEqual(self.state(task), ["t", "read", "", "t"])
        self.assertEqual(self.hook("Stop", stop_hook_active=False)[0], "")
        self.assertEqual(self.state(acked)[3], "f")

    def test_stop_hook_active_still_shows_new_ones_but_not_reshows(self):
        self.put("lane-a", "do it", kind="task", shown="now()")
        new = self.put("lane-a", "a new one")
        out, _ = self.hook("Stop", stop_hook_active=True)
        text = self.text(out, "Stop")
        self.assertIn("a new one", text)
        self.assertNotIn("do it", text)
        self.assertEqual(self.state(new)[0], "t")

    def test_showing_removes_the_flag_when_nothing_is_left(self):
        self.put("lane-a", "the only one")
        self.touch(self.flag(), age=5)
        out, _ = self.hook("Stop", stop_hook_active=False)
        self.assertIn("the only one", self.text(out, "Stop"))
        self.assertFalse(os.path.exists(self.flag()))

    # -- at a message, a start, a folder --

    def test_user_prompt_submit_shows_every_unshown(self):
        self.put("lane-a", "one", urgency="later")
        self.put("lane-a", "two")
        self.put("lane-b", "not ours")
        out, _ = self.hook("UserPromptSubmit", prompt="go on")
        text = self.text(out, "UserPromptSubmit")
        self.assertIn("one", text)
        self.assertIn("two", text)
        self.assertNotIn("not ours", text)

    def test_session_start_shows_unacknowledged_again_and_writes_the_session_file(self):
        task = self.put("lane-a", "do it", kind="task", shown="now()", reshown="now()")
        new = self.put("lane-a", "a new one")
        text = self.text(self.hook("SessionStart", source="startup")[0], "SessionStart")
        self.assertIn("do it", text)
        self.assertIn("a new one", text)
        self.assertEqual(self.state(new)[:2], ["t", "SessionStart"])
        text = self.text(self.hook("SessionStart", source="compact")[0], "SessionStart")
        self.assertIn("do it", text)
        self.assertNotIn("a new one", text)
        self.assertEqual(self.state(task)[:2], ["t", ""])
        with open(os.path.join(self.h, "sessions", "sess-1")) as f:
            self.assertEqual(f.read(), f"start={self.wt}\nlane=lane-a\n")

    def test_cwd_changed_writes_the_session_file(self):
        out, _ = self.hook("CwdChanged", old_cwd="/", new_cwd=self.wt)
        self.assertEqual(out, "")
        with open(os.path.join(self.h, "sessions", "sess-1")) as f:
            self.assertEqual(f.read(), "lane=lane-a\n")
        self.put("lane-a", "found from the file")
        self.touch(self.flag())
        out, _ = self.hook("PostToolUse", cwd="/")
        self.assertIn("found from the file", self.text(out, "PostToolUse"))

    def test_cwd_changed_out_of_the_worktree_keeps_the_lane(self):
        self.hook("CwdChanged", old_cwd="/", new_cwd=self.wt)
        self.hook("CwdChanged", cwd="/tmp", old_cwd=self.wt, new_cwd="/tmp")
        with open(os.path.join(self.h, "sessions", "sess-1")) as f:
            self.assertEqual(f.read(), "lane=lane-a\n")

    def session_file(self):
        try:
            with open(os.path.join(self.h, "sessions", "sess-1")) as f:
                return f.read()
        except OSError:
            return None

    def a_repo(self):
        """A folder inside a git work tree (a `.git` above it), as another project's checkout."""
        top = tempfile.mkdtemp(prefix="repo.", dir=self.dir)
        os.makedirs(os.path.join(top, ".git"))
        inner = os.path.join(top, "src")
        os.makedirs(inner)
        return inner

    def test_lane_session_started_above_its_worktree_is_bound(self):
        """The coordinator's case: a session started in the hosts' session folder (no repository) cds into its
        lane's worktree as its first step and is that lane's, also after it steps out."""
        self.hook("SessionStart", cwd=self.dir, source="startup")
        self.assertNotIn("lane=", self.session_file() or "")
        self.hook("CwdChanged", cwd=self.dir, old_cwd=self.dir, new_cwd=self.wt)
        self.assertIn("lane=lane-a\n", self.session_file())
        self.hook("CwdChanged", cwd="/tmp", old_cwd=self.wt, new_cwd="/tmp")
        self.assertIn("lane=lane-a\n", self.session_file())
        self.put("lane-a", "for the lane")
        self.touch(self.flag())
        out, _ = self.hook("PostToolUse", cwd="/tmp")
        self.assertIn("for the lane", self.text(out, "PostToolUse"))

    def test_session_of_another_repo_visiting_a_worktree_is_not_bound(self):
        """2026-12-20: a session started in another repository's checkout cd'd into a lane's worktree to read; it
        must not become that lane's (its sends went out as the lane, the lane's messages would be shown to it)."""
        start = self.a_repo()
        self.hook("SessionStart", cwd=start, source="startup")
        self.hook("CwdChanged", cwd=start, old_cwd=start, new_cwd=self.wt)
        self.assertNotIn("lane=", self.session_file() or "")
        self.hook("CwdChanged", cwd=self.wt, old_cwd=self.wt, new_cwd=start)
        self.put("lane-a", "not for the visitor")
        out, _ = self.hook("UserPromptSubmit", cwd=start)
        self.assertEqual(out, "")
        env = self.env(LANEX_HOME=self.h, CLAUDE_CODE_SESSION_ID="sess-1")
        env.pop("LANEX_LANE", None)
        p = subprocess.run([TOOL, "send", "coordinator", "hi"], capture_output=True, text=True, timeout=20,
                           env=env, cwd=start)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("which lane?", p.stderr)

    def test_bound_session_visiting_another_worktree_keeps_its_lane(self):
        self.hook("SessionStart", cwd=self.wt, source="startup")
        self.assertIn("lane=lane-a\n", self.session_file())
        os.makedirs(self.wt + "-b", exist_ok=True)
        self.hook("CwdChanged", cwd=self.wt, old_cwd=self.wt, new_cwd=self.wt + "-b")
        self.assertIn("lane=lane-a\n", self.session_file())
        self.hook("SessionStart", cwd=self.wt + "-b", source="compact")
        self.assertIn("lane=lane-a\n", self.session_file())

    def test_lanex_lane_wins_over_a_visit(self):
        """A command's LANEX_LANE is its lane whatever the session file says."""
        start = self.a_repo()
        self.hook("SessionStart", cwd=start, source="startup")
        self.hook("CwdChanged", cwd=start, old_cwd=start, new_cwd=self.wt)
        env = self.env(LANEX_HOME=self.h, CLAUDE_CODE_SESSION_ID="sess-1", LANEX_LANE="lane-c")
        p = subprocess.run([TOOL, "send", "coordinator", "from c"], capture_output=True, text=True, timeout=20,
                           env=env, cwd=self.wt)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.rows("select from_lane from messages where body = 'from c'"), [["lane-c"]])

    def test_coordinator_gets_its_box(self):
        with open(os.path.join(self.h, "sessions", "coordinator"), "w") as f:
            f.write("session=sess-1\n")
        mid = self.put("coordinator", "for kord")
        self.put("lane-a", "for the lane")
        out, _ = self.hook("UserPromptSubmit")
        text = self.text(out, "UserPromptSubmit")
        self.assertIn("for kord", text)
        self.assertNotIn("for the lane", text)
        self.assertEqual(self.state(mid)[0], "t")
        self.hook("SessionStart", source="startup")
        self.assertFalse(os.path.exists(os.path.join(self.h, "sessions", "sess-1")))

    # -- the database down, slow, or never answering the commit --

    def test_hook_database_down_is_silent_and_quick(self):
        self.conf("service=down\n")
        for event in ("UserPromptSubmit", "Stop", "SessionStart"):
            self.assertEqual(self.hook(event)[0], "")
        self.touch(self.flag())
        self.assertEqual(self.hook("PostToolUse")[0], "")

    def test_hook_database_slow_shows_nothing_and_marks_nothing(self):
        mid = self.put("lane-a", "behind a lock")
        locker = subprocess.Popen(["psql", "-X", "-q", "service=box"], stdin=subprocess.PIPE, text=True,
                                  stdout=subprocess.DEVNULL, env=self.env())
        locker.stdin.write("begin; lock table messages in access exclusive mode; select pg_sleep(30);\n")
        locker.stdin.flush()
        try:
            time.sleep(1)
            out, _ = self.hook("UserPromptSubmit")
            self.assertEqual(out, "")
        finally:
            locker.kill()
            locker.wait()
        time.sleep(0.5)
        self.assertEqual(self.state(mid)[0], "f")

    def test_hook_prints_before_it_commits(self):
        mid = self.put("lane-a", "printed first")
        out, _ = self.hook("UserPromptSubmit", env=self.psql_env(PASS_PSQL))
        self.assertIn("printed first", self.text(out, "UserPromptSubmit"))
        self.assertFalse(os.path.exists(os.path.join(self.h, "inbox", ".down")))   # the box answered
        end = time.monotonic() + 5
        while self.state(mid)[0] != "f" and time.monotonic() < end:
            time.sleep(0.1)
        self.assertEqual(self.state(mid)[0], "f")

    def test_hook_slow_connect_marks_nothing(self):
        mid = self.put("lane-a", "slow to start")
        out, _ = self.hook("UserPromptSubmit", env=self.psql_env(SLOW_PSQL, SLOW="1"))
        self.assertEqual(out, "")
        time.sleep(1.5)
        self.assertEqual(self.state(mid)[0], "f")
        out, _ = self.hook("UserPromptSubmit", env=self.psql_env(SLOW_PSQL, SLOW="0.1"))
        self.assertIn("slow to start", self.text(out, "UserPromptSubmit"))
        self.assertEqual(self.state(mid)[0], "t")

    def test_hook_hanging_connect_is_killed_and_backs_off(self):
        self.put("lane-a", "never reached")
        self.touch(self.flag())
        out, _ = self.hook("PostToolUse", env=self.psql_env(SLOW_PSQL, SLOW="5"))
        self.assertEqual(out, "")
        self.assertTrue(os.path.exists(os.path.join(self.h, "inbox", ".down")))

    def test_hook_backs_off_a_dead_box(self):
        self.conf("service=down\n")
        self.touch(self.flag())
        env = self.psql_env(SLOW_PSQL)
        down = os.path.join(self.h, "inbox", ".down")
        self.hook("PostToolUse", env=env)
        self.assertTrue(os.path.exists(down))
        self.assertEqual(self.calls(), 1)
        self.hook("PostToolUse", env=env)
        self.assertEqual(self.calls(), 1)
        self.touch(down, age=61)
        self.hook("PostToolUse", env=env)
        self.assertEqual(self.calls(), 2)
        self.hook("Stop", env=env, stop_hook_active=False)
        self.assertEqual(self.calls(), 3)

    def test_hook_reached_clears_down(self):
        down = os.path.join(self.h, "inbox", ".down")
        self.touch(down, age=61)
        self.hook("UserPromptSubmit")
        self.assertFalse(os.path.exists(down))

    def test_hook_log_is_cut(self):
        log = os.path.join(self.h, "msg.log")
        with open(log, "w") as f:
            f.write("".join(f"old {i}\n" for i in range(1001)))
        os.chmod(os.path.join(self.h, "sessions"), 0o500)
        try:
            self.hook("CwdChanged", old_cwd="/", new_cwd=self.wt)
        finally:
            os.chmod(os.path.join(self.h, "sessions"), 0o700)
        with open(log) as f:
            lines = f.read().splitlines()
        self.assertLessEqual(len(lines), 201)
        self.assertIn("CwdChanged", lines[-1])


class TestSeen(TestHooks):
    """A mark per session (schema 2, plan 2026-12-16-msgbus-flow.md Task 1): a message shown to one session of a
    lane is new to the lane's other sessions for SEEN_WINDOW_H hours, until it is acknowledged. The hooks of
    TestHooks; its own tests are not run again here (see below the class)."""

    OLD = "sess-old"
    NEW = "sess-new"

    def text(self, out, event):
        self.assertNotEqual(out, "", f"{event}: nothing shown")
        return super().text(out, event)

    def seen(self, mid):
        return self.rows(f"select session, seen_by from message_seen where message_id = {mid} order by seen")

    def log_lines(self):
        try:
            with open(os.path.join(self.h, "msg.log")) as f:
                return len(f.read().splitlines())
        except OSError:
            return 0

    def test_init_makes_schema_2(self):
        self.drop_all()
        for _ in range(2):
            self.assertEqual(self.run_tool("init"), (0, "schema 2\n", ""))
        cols = [r[0] for r in self.rows("select column_name from information_schema.columns"
                                        " where table_name = 'message_seen' order by ordinal_position")]
        self.assertEqual(cols, COLUMNS_SEEN)

    def test_init_takes_a_schema_1_box_to_2(self):
        self.drop_all()
        self.rows(SCHEMA_1_SQL)
        self.put("lane-a", "from before", shown="now()", shown_by="UserPromptSubmit", shown_to=self.OLD)
        before = self.rows("select * from messages order by id")
        self.assertEqual(self.run_tool("init"), (0, "schema 2\n", ""))
        self.assertEqual(self.rows("select * from messages order by id"), before)
        self.assertEqual(self.rows("select count(*) from message_seen"), [["0"]])
        self.assertEqual(self.rows("select version from msg_schema"), [["2"]])

    def test_shown_to_one_session_is_new_to_another(self):
        mid = self.put("lane-a", "for the lane", kind="answer")
        text = self.text(self.hook("UserPromptSubmit", session_id=self.OLD)[0], "UserPromptSubmit")
        self.assertIn("for the lane", text)
        self.assertNotIn("first shown", text)
        text = self.text(self.hook("UserPromptSubmit", session_id=self.NEW)[0], "UserPromptSubmit")
        self.assertIn("for the lane", text)
        self.assertRegex(text, FIRST_SHOWN)
        self.assertEqual(self.state(mid), ["t", "UserPromptSubmit", self.OLD, "f"])
        self.assertEqual(sorted(r[0] for r in self.seen(mid)), [self.NEW, self.OLD])
        self.assertEqual(self.hook("UserPromptSubmit", session_id=self.NEW)[0], "")

    def test_same_session_is_shown_once(self):
        self.put("lane-a", "once")
        self.assertIn("once", self.text(self.hook("UserPromptSubmit", session_id=self.OLD)[0], "UserPromptSubmit"))
        self.assertEqual(self.hook("UserPromptSubmit", session_id=self.OLD)[0], "")

    def test_acked_is_not_shown_to_another(self):
        mid = self.put("lane-a", "the answer", kind="answer")
        self.hook("UserPromptSubmit", session_id=self.OLD)
        self.rows(f"update messages set acked = now() where id = {mid}")
        self.assertEqual(self.hook("UserPromptSubmit", session_id=self.NEW)[0], "")

    def test_first_shown_long_ago_is_not_new(self):
        old = self.put("lane-a", "from last week", kind="answer")
        self.rows(f"update messages set shown = now() - interval '25 hours', shown_to = '{self.OLD}'"
                  f" where id = {old}")
        self.assertEqual(self.hook("UserPromptSubmit", session_id=self.NEW)[0], "")
        recent = self.put("lane-a", "from this morning", kind="answer")
        self.rows(f"update messages set shown = now() - interval '23 hours', shown_to = '{self.OLD}'"
                  f" where id = {recent}")
        text = self.text(self.hook("UserPromptSubmit", session_id=self.NEW)[0], "UserPromptSubmit")
        self.assertIn("from this morning", text)
        self.assertNotIn("from last week", text)

    def test_a_mark_of_the_old_tool_counts(self):
        self.put("lane-a", "marked the old way", shown="now()", shown_by="UserPromptSubmit", shown_to="sess-1")
        self.assertEqual(self.hook("UserPromptSubmit", session_id="sess-1")[0], "")

    def test_stop_shows_what_another_session_took(self):
        self.put("lane-a", "taken by the old one", kind="answer")
        self.hook("UserPromptSubmit", session_id=self.OLD)
        out, _ = self.hook("Stop", session_id=self.NEW, stop_hook_active=False)
        self.assertIn("taken by the old one", self.text(out, "Stop"))
        out, _ = self.hook("Stop", session_id="sess-third", stop_hook_active=True)
        self.assertIn("taken by the old one", self.text(out, "Stop"))

    def test_session_start_shows_what_another_session_took(self):
        self.put("lane-a", "taken by the old one", kind="answer")
        self.hook("UserPromptSubmit", session_id=self.OLD)
        out, _ = self.hook("SessionStart", session_id=self.NEW, source="startup")
        self.assertIn("taken by the old one", self.text(out, "SessionStart"))

    def test_tool_call_does_not_ask_for_it(self):
        self.put("lane-a", "taken by the old one", kind="answer")
        self.hook("UserPromptSubmit", session_id=self.OLD)
        if os.path.exists(self.flag()):
            os.remove(self.flag())
        out, _ = self.hook("PostToolUse", env=self.psql_env(SLOW_PSQL), session_id=self.NEW, tool_name="Bash")
        self.assertEqual(out, "")
        self.assertEqual(self.calls(), 0)

    def test_flag_is_removed_though_another_session_has_not_seen(self):
        self.put("lane-a", "for the lane")
        self.touch(self.flag(), age=5)
        self.hook("UserPromptSubmit", session_id=self.OLD)
        self.assertFalse(os.path.exists(self.flag()))

    def test_tool_on_a_schema_1_box(self):
        self.drop_all()
        self.rows(SCHEMA_1_SQL)
        mid = self.put("lane-a", "not yet")
        code, out, err = self.run_tool("read", env=self.hook_env(LANEX_LANE="lane-a",
                                                                 CLAUDE_CODE_SESSION_ID=self.OLD))
        self.assertEqual((code, out, err),
                         (3, "", "lanex msg: the box is at schema 1, this tool needs 2: lanex msg init\n"))
        before = self.log_lines()
        self.assertEqual(self.hook("UserPromptSubmit", session_id=self.OLD)[0], "")
        self.assertEqual(self.state(mid)[0], "f")
        self.assertEqual(self.log_lines(), before + 1)
        with open(os.path.join(self.h, "msg.log")) as f:
            self.assertIn("the box is at schema 1, this tool needs 2: lanex msg init", f.read().splitlines()[-1])


# TestSeen takes TestHooks' helpers, not its tests: they ran once already.
for _name in [n for n in vars(TestHooks) if n.startswith("test_")]:
    setattr(TestSeen, _name, None)


class TestNotes(TestHooks):
    """Old notes shown once (plan 2026-12-19-msgbus-stop-yes.md Task T1): a note or nudge is shown whole to one
    session of a lane; the lane's next session gets a count once and `lanex msg read --notes`. An answer, a
    question, a task and a stop keep the 24 hours of TestSeen. TestHooks' helpers; its own tests are not run again."""

    NOTES_LINE = "notes of the last 24 hours were shown to another session of this lane and are not repeated"

    def read(self, *args, session="s2", lane="lane-a"):
        return self.run_tool("read", *args, env=self.hook_env(LANEX_LANE=lane, CLAUDE_CODE_SESSION_ID=session))

    def text(self, out, event):
        self.assertNotEqual(out, "", f"{event}: nothing shown")
        return super().text(out, event)

    def test_a_note_shown_to_one_session_is_not_shown_whole_to_the_next(self):
        self.put("lane-a", "the old note")
        code, out, err = self.read(session="s1")
        self.assertEqual(code, 0, err)
        self.assertIn("the old note", out)
        text = self.text(self.hook("UserPromptSubmit", session_id="s2")[0], "UserPromptSubmit")
        self.assertIn(f"1 {self.NOTES_LINE}: lanex msg read --notes", text)
        self.assertNotIn("the old note", text)
        self.assertTrue(text.startswith("lanex msg: 0 for lane lane-a\n"), text)
        self.assertEqual(self.hook("UserPromptSubmit", session_id="s2")[0], "")

    def test_an_answer_shown_to_one_session_still_reaches_the_next(self):
        self.put("lane-a", "the answer", kind="answer")
        self.assertEqual(self.read(session="s1")[0], 0)
        text = self.text(self.hook("UserPromptSubmit", session_id="s2")[0], "UserPromptSubmit")
        self.assertIn("the answer", text)
        self.assertRegex(text, FIRST_SHOWN)
        self.assertNotIn(self.NOTES_LINE, text)

    def test_the_notes_line_is_not_given_at_a_tool_call(self):
        mid = self.put("lane-a", "the old note")
        self.assertEqual(self.read(session="s1")[0], 0)
        self.touch(self.flag())
        out, _ = self.hook("PostToolUse", session_id="s2", tool_name="Bash")
        self.assertEqual(out, "")
        self.assertEqual(self.rows(f"select count(*) from message_seen where session = 's2'"), [["0"]])
        self.assertEqual(self.seen(mid), [["s1", "read"]])

    def test_read_notes_gives_them_in_full_and_twice(self):
        self.put("lane-a", "the old note")
        self.put("lane-a", "a nudge", kind="nudge")
        self.assertEqual(self.read(session="s1")[0], 0)
        for _ in range(2):
            code, out, err = self.read("--notes", session="s2")
            self.assertEqual(code, 0, err)
            self.assertIn("the old note", out)
            self.assertIn("a nudge", out)
            self.assertEqual(len(re.findall(FIRST_SHOWN, out)), 2, out)
            self.assertLess(out.index("the old note"), out.index("a nudge"))
        self.assertEqual(self.rows("select shown_to from messages order by id"), [["s1"], ["s1"]])

    def test_a_new_coordinator_gets_a_count_not_the_notes(self):
        for i in range(21):
            self.put("coordinator", f"note number {i:02d}")
        with open(os.path.join(self.h, "sessions", "coordinator"), "w") as f:
            f.write("session=s1\n")
        self.assertEqual(self.read(session="s1", lane="coordinator")[0], 0)
        with open(os.path.join(self.h, "sessions", "coordinator"), "w") as f:
            f.write("session=s2\n")
        out, _ = self.hook("Stop", session_id="s2", stop_hook_active=False)
        self.assertEqual(len(out.strip().splitlines()), 1, out)
        text = self.text(out, "Stop")
        self.assertIn(f"21 {self.NOTES_LINE}", text)
        self.assertNotIn("note number", text)

    def test_read_notes_with_all_is_usage(self):
        for args in (("--notes", "--all"), ("--all", "--notes"), ("--notes", "--answer")):
            self.assertEqual(self.read(*args)[0], 2, args)

    def seen(self, mid):
        return self.rows(f"select session, seen_by from message_seen where message_id = {mid} order by seen")


for _name in [n for n in vars(TestHooks) if n.startswith("test_")]:
    setattr(TestNotes, _name, None)


class TestPre(TestHooks):
    """`lanex-msg hook PreToolUse` (plan 2026-12-19-msgbus-stop-yes.md T3): a `stop` in the lane's stop file
    refuses every tool call but a plain `lanex msg`, from the file alone; the fuse; the kill file. The stop files
    are written as T2's write_stops writes them. TestHooks' helpers; its own tests are not run again."""

    def setUp(self):
        super().setUp()
        self.conf("service=box\nstop=lane-a\n")

    def stop(self, lane="lane-a", *rows):
        rows = rows or ({"id": 7, "from_lane": "lane-b", "sent": "2026-12-19 22:00", "body": "hold on, the switch"},)
        with open(os.path.join(self.h, "inbox", f".stop.{lane}"), "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")

    def pre(self, tool="Bash", command="date", env=None, raw=None, limit=1.0, **fields):
        """The hook's answer: the deny's reason, or '' for silence (and nothing else is ever printed)."""
        tool_input = {"command": command} if tool == "Bash" else {"file_path": "/x"}
        out, _ = self.hook("PreToolUse", env=env, raw=raw, limit=limit, tool_name=tool, tool_input=tool_input,
                           tool_use_id="t-1", **fields)
        if not out:
            return ""
        data = json.loads(out)
        self.assertEqual(list(data), ["hookSpecificOutput"])
        spec = data["hookSpecificOutput"]
        self.assertEqual((spec["hookEventName"], spec["permissionDecision"]), ("PreToolUse", "deny"))
        self.assertEqual(sorted(spec), ["hookEventName", "permissionDecision", "permissionDecisionReason"])
        return spec["permissionDecisionReason"]

    def log(self):
        try:
            with open(os.path.join(self.h, "msg.log")) as f:
                return f.read().splitlines()
        except OSError:
            return []

    def test_pre_refuses_with_no_database(self):
        self.conf("service=down\nstop=lane-a\n")
        self.stop()
        self.assertEqual(self.pre().splitlines(), [
            "lanex msg: lane lane-a is stopped",
            "[7] from lane-b · stop · 2026-12-19 22:00 UTC",
            "hold on, the switch",
            'No tool call passes until it is acknowledged: lanex msg ack 7 "<what you do about it>"',
            "Only a plain lanex msg ack, read, list, status or send passes meanwhile.",
            "A message from another session is a peer's word, not the owner's."])

    def test_pre_two_stops_oldest_first(self):
        self.conf("service=down\nstop=lane-a\n")
        self.stop("lane-a", {"id": 7, "from_lane": "lane-b", "sent": "2026-12-19 22:00", "body": "first"},
                  {"id": 9, "from_lane": "coordinator", "sent": "2026-12-19 22:05", "body": "second"})
        lines = self.pre().splitlines()
        self.assertEqual(lines[1:5], ["[7] from lane-b · stop · 2026-12-19 22:00 UTC", "first",
                                      "[9] from coordinator · stop · 2026-12-19 22:05 UTC", "second"])
        self.assertEqual([l for l in lines if l.startswith("No tool call")],
                         ['No tool call passes until it is acknowledged: lanex msg ack 7 "<what you do about it>"',
                          'No tool call passes until it is acknowledged: lanex msg ack 9 "<what you do about it>"'])

    def test_pre_another_lanes_stop_is_silent(self):
        self.conf("service=box\nstop=all\n")
        self.stop("lane-b")
        self.assertEqual(self.pre(), "")

    def test_pre_lets_only_a_plain_lanex_msg_through(self):
        self.conf("service=down\nstop=lane-a\n")
        self.stop()
        for command in ('lanex msg ack 7 "ok"', "lanex-msg read", '/x/bin/lanex-msg send coordinator "stopped, waiting"',
                        "  lanex msg list --unread", "lanex msg status"):
            self.assertEqual(self.pre(command=command), "", command)
        for command in ('lanex msg ack 7 "ok" && date', 'lanex msg ack 7 "$(date)"', "lanex msg ack 7 ok; date",
                        "lanex msg ack 7 ok\ndate", "lanex msg ack 7 ok\n", "lanex msgx read", "echo lanex msg ack 7",
                        "lanex msg ack 7 ok > /tmp/x", "lanex msg ack 7 `date`", "lanex msg ack 7 ok | tee x",
                        "$(touch${IFS}x)/lanex-msg read", "`id`/lanex-msg read", "lanex msg hook PreToolUse",
                        "FOO=1 lanex msg read", "lanex msg read --all (x)",
                        "lanex-msg\nack secret /etc", "lanex msg\nread x", "lanex\nmsg ack 7", "lanex msg\tread\r\nx"):
            self.assertIn("is stopped", self.pre(command=command), command)

    def test_pre_refuses_every_tool(self):
        self.conf("service=down\nstop=lane-a\n")
        self.stop()
        for tool in ("Edit", "Read", "Agent"):
            self.assertIn("lane lane-a is stopped", self.pre(tool=tool), tool)
        self.assertIn("is stopped", self.pre(tool="Bash", command=None))

    def test_pre_refuses_a_large_input(self):
        self.conf("service=down\nstop=lane-a\n")
        self.stop()
        data = {"session_id": "sess-1", "cwd": self.wt, "hook_event_name": "PreToolUse", "tool_name": "Write",
                "tool_input": {"file_path": "/x", "content": "y" * 2_000_000}}
        out, _ = self.hook("PreToolUse", raw=json.dumps(data), limit=2.0)
        self.assertIn("is stopped", out)

    def test_pre_a_fuse_that_cannot_count_lets_go(self):
        self.conf("service=down\nstop=lane-a\n")
        self.stop()
        inbox = os.path.join(self.h, "inbox")
        os.chmod(inbox, 0o555)
        try:
            self.assertEqual(self.pre(), "")
        finally:
            os.chmod(inbox, 0o755)
        self.assertTrue(any("cannot count" in l for l in self.log()), self.log())

    def test_pre_refuses_a_subagents_call(self):
        self.conf("service=down\nstop=lane-a\n")
        self.stop()
        self.assertIn("is stopped", self.pre(agent_id="agent-1"))

    def test_pre_off_file_is_silent(self):
        self.stop()
        open(os.path.join(self.h, "pre.off"), "w").close()
        self.assertEqual(self.pre(), "")

    def test_pre_without_stop_key_is_silent(self):
        self.conf("service=down\n")
        self.stop()
        self.assertEqual(self.pre(), "")
        self.conf("service=down\nstop=\n")
        self.assertEqual(self.pre(), "")

    def test_pre_with_another_lane_in_stop_key_is_silent(self):
        self.conf("service=down\nstop=lane-b, lane-c\n")
        self.stop()
        self.assertEqual(self.pre(), "")

    def test_pre_with_stop_all_refuses(self):
        self.conf("service=down\nstop=all\n")
        self.stop()
        self.assertIn("is stopped", self.pre())
        self.conf("service=down\nstop=lane-c,lane-a\n")
        self.assertIn("is stopped", self.pre())

    def test_pre_an_empty_stop_file_is_silent(self):
        self.conf("service=down\nstop=lane-a\n")
        open(os.path.join(self.h, "inbox", ".stop.lane-a"), "w").close()
        self.assertEqual(self.pre(), "")

    def test_pre_the_fuse(self):
        self.conf("service=down\nstop=lane-a\n")
        self.stop()
        for i in range(20):
            self.assertIn("is stopped", self.pre(), f"refusal {i + 1}")
        before = len(self.log())
        self.assertEqual(self.pre(), "")
        self.assertEqual(self.pre(), "")
        fuse = [l for l in self.log()[before:] if "the fuse" in l]
        self.assertEqual(len(fuse), 1, self.log())
        self.assertIn("PreToolUse: the fuse: session sess-1 let go after 20 refusals of stop 7", fuse[0])
        self.assertIn("is stopped", self.pre(session_id="sess-2"))
        self.stop("lane-a", {"id": 8, "from_lane": "lane-b", "sent": "2026-12-19 22:10", "body": "again"})
        self.assertIn("[8] from lane-b", self.pre())

    def test_pre_marks_the_stop_shown(self):
        mid = int(self.put("lane-a", "hold lane a", urgency="stop"))
        self.stop("lane-a", {"id": mid, "from_lane": "lane-x", "sent": "2026-12-19 22:00", "body": "hold lane a"})
        self.assertIn("hold lane a", self.pre())
        self.assertEqual(self.state(mid)[:3], ["t", "PreToolUse", "sess-1"])
        self.assertEqual(self.rows(f"select session, seen_by from message_seen where message_id = {mid}"),
                         [["sess-1", "PreToolUse"]])

    def test_pre_garbage_input_is_silent(self):
        self.stop()
        for raw in ("", "not json", "x" * 1_000_000, "[]", '{"session_id": "../x"}', '{"cwd": "/"}'):
            self.assertEqual(self.pre(raw=raw), "", raw[:20])

    def test_pre_in_a_job_is_silent(self):
        self.stop()
        self.assertEqual(self.pre(env=self.hook_env(SLURM_JOB_ID="1")), "")

    def test_pre_no_conf_or_no_lane_is_silent(self):
        self.stop()
        self.assertEqual(self.pre(cwd="/"), "")
        os.remove(os.path.join(self.h, "msg.conf"))
        self.assertEqual(self.pre(), "")


for _name in [n for n in vars(TestHooks) if n.startswith("test_")]:
    setattr(TestPre, _name, None)


ASK_ENTRY = {"matcher": "AskUserQuestion",
             "hooks": [{"type": "command", "command": "lanex-msg hook PostToolUse-ask", "timeout": 5}]}


class TestAskEnd(TestHooks):
    """The hook at a question box's end (plan 2026-12-16-msgbus-flow.md Task 2): `hook PostToolUse-ask` shows every
    message new to the session, flag or not. TestHooks' helpers; its own tests are not run again here."""

    def text(self, out, event):
        self.assertNotEqual(out, "", f"{event}: nothing shown")
        return super().text(out, event)

    def ask(self, **fields):
        data = {"hook_event_name": "PostToolUse", "tool_name": "AskUserQuestion"}
        data.update(fields)
        return self.hook("PostToolUse-ask", **data)[0]

    def test_ask_end_shows_without_a_flag(self):
        nxt = self.put("lane-a", "the next one")
        later = self.put("lane-a", "the later one", urgency="later")
        self.assertFalse(os.path.exists(self.flag()))
        out = self.ask()
        data = json.loads(out)
        self.assertEqual(list(data), ["hookSpecificOutput"])
        self.assertEqual(sorted(data["hookSpecificOutput"]), ["additionalContext", "hookEventName"])
        text = self.text(out, "PostToolUse")
        self.assertIn("the next one", text)
        self.assertIn("the later one", text)
        self.assertEqual(self.state(nxt), ["t", "PostToolUse-ask", "sess-1", "f"])
        self.assertEqual(self.state(later), ["t", "PostToolUse-ask", "sess-1", "f"])

    def test_ask_end_shows_what_another_session_took(self):
        self.put("lane-a", "taken by the old one", kind="answer")
        self.hook("UserPromptSubmit", session_id="sess-old")
        text = self.text(self.ask(session_id="sess-new"), "PostToolUse")
        self.assertIn("taken by the old one", text)
        self.assertRegex(text, FIRST_SHOWN)

    def test_ask_end_asks_a_box_that_was_down(self):
        self.put("lane-a", "after the box")
        down = os.path.join(self.h, "inbox", ".down")
        self.touch(down, age=1)
        self.assertIn("after the box", self.text(self.ask(), "PostToolUse"))
        self.assertFalse(os.path.exists(down))

    def test_ask_end_on_failure_names_its_event(self):
        self.put("lane-a", "after a dismissed box")
        out = self.ask(hook_event_name="PostToolUseFailure")
        self.assertIn("after a dismissed box", self.text(out, "PostToolUseFailure"))

    def test_ask_end_other_tool_is_silent(self):
        mid = self.put("lane-a", "not at a Bash call")
        self.assertEqual(self.ask(tool_name="Bash"), "")
        self.assertEqual(self.state(mid)[0], "f")
        self.assertEqual(self.rows("select count(*) from message_seen"), [["0"]])
        out = self.hook("PostToolUse-ask", hook_event_name="PostToolUse")[0]
        self.assertIn("not at a Bash call", self.text(out, "PostToolUse"))

    def test_ask_end_silent_cases(self):
        fields = {"hook_event_name": "PostToolUse", "tool_name": "AskUserQuestion"}
        self.assert_silent("PostToolUse-ask", env=self.hook_env(SLURM_JOB_ID="1"), **fields)
        self.assert_silent("PostToolUse-ask", agent_id="agent-1", **fields)
        self.assert_silent("PostToolUse-ask", cwd="/", **fields)
        self.conf("service=box\nlanes=lane-z\n")
        self.assert_silent("PostToolUse-ask", **fields)
        os.remove(os.path.join(self.h, "msg.conf"))
        self.assert_silent("PostToolUse-ask", **fields)
        self.assertEqual(self.rows("select count(*) from message_seen"), [["0"]])

    def test_ask_end_nothing_is_silent(self):
        self.assertEqual(self.ask(), "")

    def test_ask_end_database_slow(self):
        mid = self.put("lane-a", "behind a lock")
        locker = subprocess.Popen(["psql", "-X", "-q", "service=box"], stdin=subprocess.PIPE, text=True,
                                  stdout=subprocess.DEVNULL, env=self.env())
        locker.stdin.write("begin; lock table messages in access exclusive mode; select pg_sleep(30);\n")
        locker.stdin.flush()
        try:
            time.sleep(1)
            self.assertEqual(self.ask(), "")
        finally:
            locker.kill()
            locker.wait()
        time.sleep(0.5)
        self.assertEqual(self.state(mid)[0], "f")

    def test_ask_end_and_tool_end_at_once(self):
        ids = [self.put("lane-a", f"m{i:02d}") for i in range(20)]
        self.touch(self.flag())
        data = json.dumps({"session_id": "sess-1", "cwd": self.wt, "hook_event_name": "PostToolUse",
                           "tool_name": "AskUserQuestion"})
        procs = [subprocess.Popen([TOOL, "hook", event], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, env=self.hook_env())
                 for event in ("PostToolUse-ask", "PostToolUse")]
        outs = [p.communicate(data, timeout=20)[0] for p in procs]
        texts = [self.text(o, "PostToolUse") if o else "" for o in outs]
        for mid in ids:
            head = re.compile(rf"(?m)^\[{mid}\] from ")
            n = sum(len(head.findall(t)) for t in texts)
            self.assertLessEqual(n, 1, f"message {mid} shown twice")
            if n == 0:
                self.assertEqual(self.state(mid)[0], "f", f"message {mid} marked but shown by neither")
        self.assertTrue(any(texts), "neither hook showed anything")

    def test_template_has_the_pre_line(self):
        with open(os.path.join(REPO, "template", "msg-hooks-settings.json")) as f:
            hooks = json.load(f)["hooks"]
        self.assertEqual(hooks["PreToolUse"], [{"hooks": [{"type": "command", "command":
            '[ -e "${LANEX_HOME:-$HOME/.local/state/lanex}/pre.off" ] || msg-pre; exit 0', "timeout": 5}]}])

    def test_template_has_the_ask_lines(self):
        with open(os.path.join(REPO, "template", "msg-hooks-settings.json")) as f:
            hooks = json.load(f)["hooks"]
        for event in ("PostToolUse", "PostToolUseFailure"):
            self.assertEqual(hooks[event], [
                {"hooks": [{"type": "command", "command": f"lanex-msg hook {event}", "timeout": 5}]},
                ASK_ENTRY])


# TestAskEnd takes TestHooks' helpers, not its tests.
for _name in [n for n in vars(TestHooks) if n.startswith("test_")]:
    setattr(TestAskEnd, _name, None)


class TestWait(Box):
    """lanex msg wait, and the hook Stop-wait that runs it for an idle session (Task 5). Each test has its own
    LANEX_HOME; its .lanes names a temporary worktree as lane-a."""

    def setUp(self):
        self.run_tool("init")
        self.rows("truncate messages restart identity cascade")
        self.h = tempfile.mkdtemp(prefix="w.", dir=self.dir)
        self.wt = tempfile.mkdtemp(prefix="wt.", dir=self.dir)
        for name in ("sessions", "inbox"):
            os.makedirs(os.path.join(self.h, name))
        with open(os.path.join(self.h, "msg.conf"), "w") as f:
            f.write("service=box\n")
        with open(os.path.join(self.h, "inbox", ".lanes"), "w") as f:
            f.write(f"lane-a\t{self.wt}\trunning\n")
        self.alive()
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            if p.poll() is None:
                p.kill()
                p.wait()
            for f in (p.stdout, p.stderr):
                f.close()

    def wenv(self, **extra):
        return self.env(LANEX_HOME=self.h, **extra)

    def alive(self, age=0):
        """The watcher's time, `age` seconds old."""
        with open(os.path.join(self.h, "inbox", ".watch"), "w") as f:
            f.write(f"{int(time.time()) - age}\n")

    def flag(self, lane="lane-a"):
        return os.path.join(self.h, "inbox", lane)

    def touch(self, path):
        open(path, "a").close()
        os.utime(path)

    def put(self, to="lane-a", urgency="next"):
        return self.rows(f"insert into messages (from_lane, from_host, to_lane, urgency, body)"
                         f" values ('lane-x', 'host-a', '{to}', '{urgency}', 'hello') returning id")[0][0]

    def start(self, *args, env=None):
        p = subprocess.Popen([TOOL, "wait", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             env=env or self.wenv())
        self.procs.append(p)
        return p

    def ends(self, p, seconds):
        """(code, out, err, seconds taken) of a process that must end within `seconds`."""
        t0 = time.monotonic()
        out, err = p.communicate(timeout=seconds)
        return p.returncode, out, err, time.monotonic() - t0

    def still(self, p, seconds):
        time.sleep(seconds)
        self.assertIsNone(p.poll(), "it ended: " + (p.stderr.read() if p.poll() is not None else ""))

    LINE = "lanex msg: 1 for lane lane-a: lanex msg read\n"

    # -- wait --

    def test_wait_ends_on_the_flag(self):
        self.put()
        p = self.start("lane-a", "--deadline", "30")
        self.still(p, 1.5)
        self.touch(self.flag())
        code, out, err, took = self.ends(p, 3)
        self.assertEqual((code, out, err), (0, self.LINE, ""))

    def test_wait_ends_at_once_when_the_flag_is_there(self):
        self.put()
        self.touch(self.flag())
        code, out, err, took = self.ends(self.start("lane-a", "--deadline", "30"), 3)
        self.assertEqual((code, out, err), (0, self.LINE, ""))

    def test_wait_lane_of_the_command(self):
        self.put()
        self.touch(self.flag())
        code, out, _, _ = self.ends(self.start("--deadline", "30", env=self.wenv(LANEX_LANE="lane-a")), 3)
        self.assertEqual((code, out), (0, self.LINE))

    def test_wait_deadline_is_4(self):
        t0 = time.monotonic()
        code, out, err, _ = self.ends(self.start("lane-a", "--deadline", "2"), 6)
        self.assertEqual((code, out), (4, ""))
        self.assertGreaterEqual(time.monotonic() - t0, 2)

    def test_wait_bad_deadline_is_usage(self):
        code, _, _, _ = self.ends(self.start("lane-a", "--deadline", "x"), 5)
        self.assertEqual(code, 2)

    def test_wait_second_one_ends(self):
        first = self.start("lane-a", "--deadline", "30")
        self.still(first, 1)
        code, out, err, _ = self.ends(self.start("lane-a", "--deadline", "30"), 3)
        self.assertEqual((code, out), (1, ""))
        self.assertIn("a waiter runs for lane lane-a", err)
        self.assertIsNone(first.poll())

    def test_wait_ignores_a_stale_flag(self):
        self.touch(self.flag())
        p = self.start("lane-a", "--deadline", "30")
        self.still(p, 3)
        self.assertFalse(os.path.exists(self.flag()))

    def test_wait_wakes_for_a_later_message(self):
        self.put(urgency="later")
        self.touch(self.flag())
        code, out, _, _ = self.ends(self.start("lane-a", "--deadline", "30"), 3)
        self.assertEqual((code, out), (0, self.LINE))

    def test_wait_ends_when_its_parent_is_gone(self):
        p = subprocess.run(["bash", "-c", '"$0" wait lane-a --deadline 60 > /dev/null 2>&1 & echo $!; sleep 1', TOOL],
                           capture_output=True, text=True, env=self.wenv(), timeout=10)
        pid = int(p.stdout.strip())
        end = time.monotonic() + 4
        while time.monotonic() < end and os.path.exists(f"/proc/{pid}"):
            try:
                with open(f"/proc/{pid}/stat") as f:
                    if f.read().rsplit(")", 1)[1].split()[0] == "Z":
                        break
            except OSError:
                break
            time.sleep(0.1)
        gone = not os.path.exists(f"/proc/{pid}")
        if not gone:
            with open(f"/proc/{pid}/stat") as f:
                gone = f.read().rsplit(")", 1)[1].split()[0] == "Z"
        if not gone:
            os.kill(pid, signal.SIGKILL)
        self.assertTrue(gone, "the waiter outlived its parent by 4 s")

    def test_wait_with_a_dead_watcher_asks_the_database(self):
        self.alive(age=600)
        self.put()
        code, out, _, _ = self.ends(self.start("lane-a", "--deadline", "30"), 3)
        self.assertEqual((code, out), (0, self.LINE))

    def test_wait_with_no_watcher_asks_the_database(self):
        os.remove(os.path.join(self.h, "inbox", ".watch"))
        self.put()
        code, out, _, _ = self.ends(self.start("lane-a", "--deadline", "30"), 3)
        self.assertEqual((code, out), (0, self.LINE))

    def test_wait_trusts_a_live_watcher(self):
        self.put()
        p = self.start("lane-a", "--deadline", "30")
        self.still(p, 2)

    def test_wait_no_box_is_3(self):
        os.remove(os.path.join(self.h, "msg.conf"))
        code, out, err, _ = self.ends(self.start("lane-a"), 3)
        self.assertEqual((code, out, err.strip()), (3, "", "lanex msg: no box here"))

    def test_wait_marks_nothing(self):
        mid = self.put()
        self.touch(self.flag())
        code, _, _, _ = self.ends(self.start("lane-a", "--deadline", "30"), 3)
        self.assertEqual(code, 0)
        self.assertEqual(self.rows(f"select shown is null, reshown is null from messages where id = {mid}"),
                         [["t", "t"]])

    # -- the hook Stop-wait --

    def stop_wait(self, env=None, **fields):
        data = {"session_id": "sess-1", "transcript_path": "/x", "cwd": self.wt, "hook_event_name": "Stop",
                "stop_hook_active": False}
        data.update(fields)
        p = subprocess.Popen([TOOL, "hook", "Stop-wait"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, env=env or self.wenv())
        self.procs.append(p)
        p.stdin.write(json.dumps(data))
        p.stdin.close()
        return p

    def assert_gone_at_once(self, p):
        code, out, err, took = self.ends(p, 3)
        self.assertEqual((code, out, err), (0, "", ""))
        self.assertLess(took, 2)

    def test_stop_wait_exits_2_with_the_line_on_a_flag(self):
        self.put()
        p = self.stop_wait()
        self.still(p, 1)
        self.touch(self.flag())
        code, out, err, _ = self.ends(p, 3)
        self.assertEqual((code, out, err), (2, "", self.LINE))

    def test_stop_wait_also_when_stop_hook_active(self):
        self.put()
        self.touch(self.flag())
        code, _, err, _ = self.ends(self.stop_wait(stop_hook_active=True), 3)
        self.assertEqual((code, err), (2, self.LINE))

    def test_stop_wait_in_a_job_is_silent(self):
        self.put()
        self.touch(self.flag())
        self.assert_gone_at_once(self.stop_wait(env=self.wenv(SLURM_JOB_ID="1")))

    def test_stop_wait_subagent_is_silent(self):
        self.put()
        self.touch(self.flag())
        self.assert_gone_at_once(self.stop_wait(agent_id="agent-1"))

    def test_stop_wait_no_lane_is_silent(self):
        self.assert_gone_at_once(self.stop_wait(cwd="/"))

    def test_stop_wait_for_a_lane_opened_after_the_lanes_file(self):
        wt = tempfile.mkdtemp(prefix="wt.", dir=self.dir)
        folder = os.path.join(self.h, "lanes")
        os.makedirs(folder)
        with open(os.path.join(folder, "lane-c"), "w") as f:
            f.write(f"repo=/r\nworktree={wt}\nstate=open\n")
        old = time.time() - 10
        os.utime(os.path.join(self.h, "inbox", ".lanes"), (old, old))
        self.put("lane-c")
        p = self.stop_wait(cwd=wt)
        self.still(p, 1)
        self.touch(self.flag("lane-c"))
        code, out, err, _ = self.ends(p, 3)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("lane-c", err)

    def test_stop_wait_no_box_is_silent(self):
        os.remove(os.path.join(self.h, "msg.conf"))
        self.assert_gone_at_once(self.stop_wait())

    def test_stop_wait_outside_lanes_setting_is_silent(self):
        with open(os.path.join(self.h, "msg.conf"), "w") as f:
            f.write("service=box\nlanes=lane-z\n")
        self.assert_gone_at_once(self.stop_wait())

    def test_stop_wait_when_the_lanes_waiter_lives_is_silent(self):
        first = self.start("lane-a", "--deadline", "30")
        self.still(first, 1)
        self.assert_gone_at_once(self.stop_wait())
        self.assertIsNone(first.poll())


if __name__ == "__main__":
    if BINDIR is None or os.geteuid() == 0:
        print(SKIP)
        sys.exit(0)
    unittest.main(verbosity=1)
