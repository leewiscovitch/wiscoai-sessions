#!/usr/bin/env python3
"""Offline tests of web/jobx-page (the approval page in front of `jobx gate`). No board, no SSH: the gate is a fake
(a Python script given as the page's gate command) that records each request it is sent and answers from a rules
file. The page runs in this process on a free port; requests come from 127.0.0.1, so the tests name 127.0.0.1 as
the proxy in front (`edge`) or leave it out. Addresses are the documentation ranges (192.0.2.0/24, 198.51.100.0/24,
203.0.113.0/24).
    python3 tests/jobx_page_test.py        (from the repo root; tests/jobx_page_test.sh runs it for ./test)"""
import base64
import http.client
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import stat
import sys
import tempfile
import threading
import unittest

sys.dont_write_bytecode = True       # the page is loaded from its file: no __pycache__ beside it
HERE = pathlib.Path(__file__).resolve().parent
PAGE = HERE.parent / "web" / "jobx-page"

FAKE_GATE = r'''#!{python}
import json, pathlib, sys, time
rec, rules = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
raw = sys.stdin.read()
with open(rec, "a") as f:
    f.write(json.dumps({"argv": sys.argv[3:], "request": raw}) + "\n")
req = json.loads(raw)
for r in json.loads(rules.read_text()):
    if r.get("verb", req.get("verb")) == req.get("verb"):
        time.sleep(r.get("sleep", 0))
        sys.stdout.write(r["out"] if isinstance(r["out"], str) else json.dumps(r["out"]))
        sys.exit(r.get("rc", 0))
print(json.dumps({"ok": False, "code": 2, "said": "no rule"}))
sys.exit(2)
'''

LIST = {"ok": True, "code": 0, "said": "", "at": "2026-01-02T03:04:05Z", "jobs": [], "approvals": [],
        "chains": [{"lane": "trial", "chain": "sizes", "plan": "docs/plan.md", "print": "41d43668d047",
                    "state": "held", "why": "not approved", "id": "a2d6d7505e87cb9f", "actions": ["approve", "cancel"],
                    "sizes": [{"size": "all", "tasks": ["1", "2", "3"], "jobs": [1, 2, 3],
                               "text": "Release Tasks 1-3 of sizes: 3 jobs (0 claude, 3 script)"}],
                    "tasks": []}]}

EDGE = "127.0.0.1"           # the tests' client is the proxy in front of the page
PAIR = "198.51.100.11"       # a proxy before it, in X-Forwarded-For
OWNER = "192.0.2.12"         # the owner's client


def load_page():
    loader = importlib.machinery.SourceFileLoader("jobx_page", str(PAGE))
    spec = importlib.util.spec_from_loader("jobx_page", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class PageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)
        self.rec = self.dir / "rec"
        self.rules = self.dir / "rules.json"
        self.set_rules([{"verb": "list", "out": LIST},
                        {"verb": "approve", "out": {"ok": True, "code": 0, "said": "released 1, 2\n"}},
                        {"verb": "cancel", "out": {"ok": False, "code": 1, "said": "not waiting"}, "rc": 1},
                        {"verb": "show", "out": {"ok": True, "code": 0, "text": "job 5\n"}}])
        gate = self.dir / "fake-gate"
        gate.write_text(FAKE_GATE.replace("{python}", sys.executable))
        gate.chmod(0o755)
        self.env = {"JOBX_PAGE_GATE": json.dumps([str(gate), str(self.rec), str(self.rules), "-i", "{key}",
                                                  "-o", "UserKnownHostsFile={known_hosts}"]),
                    "JOBX_PAGE_EDGE": EDGE, "JOBX_PAGE_PROXIES": "198.51.100.0/24",
                    "JOBX_PAGE_TITLE": "jobs on the board", "JOBX_PAGE_TZ": "America/New_York",
                    "JOBX_PAGE_KEY_B64": base64.b64encode(b"-----BEGIN KEY-----\nabc\n-----END KEY-----\n").decode(),
                    "JOBX_PAGE_KNOWN_HOSTS": "board ssh-ed25519 AAAAfake",
                    "JOBX_PAGE_RUN_DIR": str(self.dir / "run"), "JOBX_PAGE_TIMEOUT": "5"}
        self.page = None

    def tearDown(self):
        if self.page:
            self.page.shutdown()
            self.page.server_close()
        self.tmp.cleanup()

    def set_rules(self, rules):
        self.rules.write_text(json.dumps(rules))

    def start(self, **over):
        if self.page:
            self.page.shutdown()
            self.page.server_close()
        mod = load_page()
        env = {**self.env, **over}
        self.conf = mod.conf(env)
        self.page = mod.make_server(self.conf, ("127.0.0.1", 0))
        threading.Thread(target=self.page.serve_forever, daemon=True).start()
        self.port = self.page.server_address[1]
        return mod

    def ask(self, method, path, body=None, headers=None, xff=f"{OWNER}, {PAIR}"):
        h = {"Host": "jobs.example.test"}
        if xff is not None:
            h["X-Forwarded-For"] = xff
        if body is not None:
            h["Content-Type"] = "application/json"
            h["X-Jobx-Page"] = "1"
            body = body if isinstance(body, (bytes, str)) else json.dumps(body)
        h.update(headers or {})
        h = {k: v for k, v in h.items() if v is not None}
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, dict(r.getheaders()), data

    def sent(self):
        if not self.rec.exists():
            return []
        return [json.loads(json.loads(line)["request"]) for line in self.rec.read_text().splitlines()]

    def argv(self):
        return [json.loads(line)["argv"] for line in self.rec.read_text().splitlines()]

    # -- the page itself -----------------------------------------------------------------------------------------
    def test_the_page_and_its_headers(self):
        self.start()
        st, hd, body = self.ask("GET", "/")
        self.assertEqual(st, 200)
        self.assertIn(b"<title>", body)
        self.assertIn("default-src 'self'", hd["Content-Security-Policy"])
        self.assertEqual(hd["X-Frame-Options"], "DENY")
        self.assertEqual(hd["Cache-Control"], "no-store")
        for path in ("/app.js", "/style.css"):
            st, _, body = self.ask("GET", path)
            self.assertEqual(st, 200, path)
            self.assertTrue(body)
        self.assertEqual(self.sent(), [], "the page itself asks the gate nothing")

    def test_unknown_path_is_404(self):
        self.start()
        self.assertEqual(self.ask("GET", "/etc/passwd")[0], 404)
        self.assertEqual(self.ask("GET", "/../web/jobx-page")[0], 404)

    # -- who it is ------------------------------------------------------------------------------------------------
    def test_list_passes_the_owners_address(self):
        self.start()
        st, _, body = self.ask("GET", "/api/list")
        self.assertEqual(st, 200)
        ans = json.loads(body)
        self.assertEqual(ans["chains"][0]["chain"], "sizes")
        self.assertEqual(ans["page"], {"title": "jobs on the board", "tz": "America/New_York", "from": OWNER})
        self.assertEqual(self.sent(), [{"verb": "list", "from": OWNER}])

    def test_a_forged_head_of_x_forwarded_for_is_not_taken(self):
        self.start()
        self.ask("GET", "/api/list", xff=f"203.0.113.9, {OWNER}, {PAIR}")
        self.assertEqual(self.sent(), [{"verb": "list", "from": OWNER}])

    def test_two_headers_are_read_as_one_list(self):
        self.start()
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        c.putrequest("GET", "/api/list")
        c.putheader("X-Forwarded-For", "203.0.113.9")
        c.putheader("X-Forwarded-For", f"{OWNER}, {PAIR}")
        c.endheaders()
        self.assertEqual(c.getresponse().status, 200)
        c.close()
        self.assertEqual(self.sent(), [{"verb": "list", "from": OWNER}])

    def test_not_from_the_proxy_in_front_is_403(self):
        self.start(JOBX_PAGE_EDGE="192.0.2.200")
        st, _, body = self.ask("GET", "/api/list")
        self.assertEqual(st, 403)
        self.assertIn(b"proxy", body)
        self.assertEqual(self.sent(), [])

    def test_the_proxy_by_name(self):
        self.start(JOBX_PAGE_EDGE="localhost")
        self.assertEqual(self.ask("GET", "/api/list")[0], 200)
        self.start(JOBX_PAGE_EDGE="no-such-name.invalid")
        self.assertEqual(self.ask("GET", "/api/list")[0], 403)

    def test_no_forwarded_address_is_403(self):
        self.start()
        self.assertEqual(self.ask("GET", "/api/list", xff=None)[0], 403)
        self.assertEqual(self.ask("GET", "/api/list", xff=PAIR)[0], 403)
        self.assertEqual(self.ask("GET", "/api/list", xff="not an address, " + PAIR)[0], 403)
        self.assertEqual(self.sent(), [])

    # -- acting ---------------------------------------------------------------------------------------------------
    def test_approve_is_passed_on_with_the_address_and_only_its_fields(self):
        self.start()
        st, _, body = self.ask("POST", "/api/act", {"verb": "approve", "chain": "sizes", "lane": "trial",
                                                     "id": "a2d6d7505e87cb9f", "size": "through 2",
                                                     "words": "go", "from": "203.0.113.9"})
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body), {"ok": True, "code": 0, "said": "released 1, 2\n"})
        self.assertEqual(self.sent(), [{"verb": "approve", "chain": "sizes", "lane": "trial",
                                        "id": "a2d6d7505e87cb9f", "size": "through 2", "words": "go",
                                        "from": OWNER}])

    def test_a_refusal_is_passed_on_word_for_word(self):
        self.start()
        st, _, body = self.ask("POST", "/api/act", {"verb": "cancel", "job": 7, "id": "0" * 16})
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body), {"ok": False, "code": 1, "said": "not waiting"})
        self.assertEqual(self.sent(), [{"verb": "cancel", "job": 7, "id": "0" * 16, "from": OWNER}])

    def test_act_takes_only_approve_and_cancel(self):
        self.start()
        for verb in ("token", "list", "answer", "submit", None):
            st, _, _ = self.ask("POST", "/api/act", {"verb": verb, "chain": "sizes", "lane": "trial"})
            self.assertEqual(st, 400, verb)
        self.assertEqual(self.ask("POST", "/api/act", {"verb": "approve", "token": "x" * 30})[0], 400)
        self.assertEqual(self.sent(), [])

    def test_act_needs_the_pages_own_header(self):
        self.start()
        body = {"verb": "approve", "chain": "sizes", "lane": "trial", "id": "a2d6d7505e87cb9f"}
        self.assertEqual(self.ask("POST", "/api/act", body, {"X-Jobx-Page": None})[0], 403)
        self.assertEqual(self.ask("POST", "/api/act", body, {"Content-Type": "text/plain"})[0], 403)
        self.assertEqual(self.ask("POST", "/api/act", body, {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.ask("POST", "/api/act", body, {"Origin": "https://jobs.example.test"})[0], 200)
        self.assertEqual(len(self.sent()), 1)

    def test_act_body_not_json_or_too_long(self):
        self.start()
        self.assertEqual(self.ask("POST", "/api/act", "{not json")[0], 400)
        self.assertEqual(self.ask("POST", "/api/act", "[1, 2]")[0], 400)
        self.assertEqual(self.ask("POST", "/api/act", "x" * 20000)[0], 413)
        self.assertEqual(self.sent(), [])

    def test_get_on_act_is_405(self):
        self.start()
        self.assertEqual(self.ask("GET", "/api/act")[0], 405)
        self.assertEqual(self.ask("POST", "/api/list", {})[0], 405)

    def test_show_takes_a_number_only(self):
        self.start()
        st, _, body = self.ask("GET", "/api/show?job=5")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body)["text"], "job 5\n")
        self.assertEqual(self.ask("GET", "/api/show?job=5;id")[0], 400)
        self.assertEqual(self.ask("GET", "/api/show")[0], 400)
        self.assertEqual(self.sent(), [{"verb": "show", "job": 5, "from": OWNER}])

    def test_a_buttons_token_is_passed_on(self):
        self.start()
        st, _, _ = self.ask("POST", "/act", {"token": "A" * 32, "verb": "approve", "chain": "evil"})
        self.assertEqual(st, 200)
        self.assertEqual(self.sent(), [{"verb": "approve", "token": "A" * 32, "from": OWNER}])
        self.assertEqual(self.ask("POST", "/act", {"verb": "approve"})[0], 400)
        self.assertEqual(self.ask("POST", "/act", {"token": "a b", "verb": "approve"})[0], 400)

    # -- the gate's command ---------------------------------------------------------------------------------------
    def test_the_key_and_known_hosts_are_private_files(self):
        self.start()
        self.ask("GET", "/api/list")
        argv = self.argv()[0]
        key = pathlib.Path(argv[1])
        known = pathlib.Path(argv[3].split("=", 1)[1])
        self.assertEqual(key.read_text(), "-----BEGIN KEY-----\nabc\n-----END KEY-----\n")
        self.assertEqual(stat.S_IMODE(key.stat().st_mode), 0o600)
        self.assertEqual(known.read_text(), "board ssh-ed25519 AAAAfake\n")
        self.assertNotIn("JOBX_PAGE_KEY_B64", self.page.gate_env)

    def test_a_key_without_its_last_newline_gets_one(self):
        self.start(JOBX_PAGE_KEY_B64=base64.b64encode(b"-----BEGIN KEY-----\nabc\n-----END KEY-----").decode())
        self.ask("GET", "/api/list")
        self.assertEqual(pathlib.Path(self.argv()[0][1]).read_text(),
                         "-----BEGIN KEY-----\nabc\n-----END KEY-----\n")

    def test_a_gate_that_answers_no_json_is_502(self):
        self.set_rules([{"verb": "list", "out": "Permission denied (publickey).", "rc": 255}])
        self.start()
        st, _, body = self.ask("GET", "/api/list")
        self.assertEqual(st, 502)
        self.assertIn("Permission denied", json.loads(body)["said"])

    def test_a_gate_that_hangs_is_504(self):
        self.set_rules([{"verb": "list", "out": LIST, "sleep": 4}])
        self.start(JOBX_PAGE_TIMEOUT="1")
        st, _, body = self.ask("GET", "/api/list")
        self.assertEqual(st, 504)
        self.assertFalse(json.loads(body)["ok"])

    def test_settings_are_checked_at_start(self):
        mod = load_page()
        with self.assertRaises(SystemExit):
            mod.conf({**self.env, "JOBX_PAGE_GATE": "ssh board"})
        with self.assertRaises(SystemExit):
            mod.conf({**self.env, "JOBX_PAGE_EDGE": ""})
        with self.assertRaises(SystemExit):
            mod.conf({**self.env, "JOBX_PAGE_PROXIES": "not/a/net"})


if __name__ == "__main__":
    unittest.main(verbosity=1)
