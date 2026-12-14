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


if __name__ == "__main__":
    if BINDIR is None or os.geteuid() == 0:
        print(SKIP)
        sys.exit(0)
    unittest.main(verbosity=1)
