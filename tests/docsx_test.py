#!/usr/bin/env python3
"""Offline tests of bin/docsx: reading a doc (the header's subset, headings, fences), the config, and the commands
`map`, `section`, `head`, `--version`; the checks (`check`: `header`, `links`, `refs`, `gen`, `facts`, `commands`; the nightly's `xrefs` (a second repo beside the copy) and `web` (a local http.server); the known
list), `gen` (the block and the generated tables), and `propose` (a fixture git repo of three commits, one a mass
edit, made in a temporary folder). The fixture repos are tests/fixtures/docsx/repo/ (six small docs, one of each
kind, for reading) and tests/fixtures/docsx/check/ (every check passes, one failure known; each failing case is a
copy of it in a temporary folder with one change; `facts` adds a reference page and four [[facts]] entries to its
copy; `commands` adds a page with a by-hand section, a playbook and a fake tags command); files that are not clean text (CRLF, a BOM, bytes that are not UTF-8, an empty file, a symlink) are made in
a temporary folder, so the fixture stays plain text. `site` reads tests/fixtures/docsx/site/ (two repos' clones and
its site.toml) copied into a temporary folder, and a throwaway clone of a throwaway origin for the fetch.
    python3 tests/docsx_test.py        (from the repo root; tests/docsx_test.sh runs it for ./test)"""
import datetime
import http.server
import json
import importlib.machinery
import importlib.util
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOL = HERE.parent / "bin" / "docsx"
FIXTURE = HERE / "fixtures" / "docsx" / "repo"


def load_tool():
    """bin/docsx has no .py suffix, so it is loaded by its path."""
    sys.dont_write_bytecode = True  # no bin/__pycache__ left in the repo
    loader = importlib.machinery.SourceFileLoader("docsx", str(TOOL))
    spec = importlib.util.spec_from_loader("docsx", loader)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["docsx"] = mod  # dataclasses look their module up there
    loader.exec_module(mod)
    return mod


dx = load_tool()


def run(*args, cwd=FIXTURE):
    p = subprocess.run([sys.executable, str(TOOL), *args], cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def parse(text, path="x.md"):
    return dx.parse_doc(path, text)


class HeaderTest(unittest.TestCase):
    def test_full_header_types(self):
        d = dx.load_doc(FIXTURE, "docs/full.md")
        self.assertIsNone(d.header_error)
        self.assertEqual(d.header["summary"], "The web tier: proxies, # ports and the cache")
        self.assertEqual(d.header["status"], "current")
        self.assertEqual(d.header["checked"], datetime.date(2026, 1, 2))
        self.assertEqual(d.header["covers"], ["roles/web/", "tools/deploy"])
        self.assertEqual(d.header["hosts"], ["web1", "web2"])

    def test_empty_flow_list(self):
        d = dx.load_doc(FIXTURE, "docs/old.md")
        self.assertEqual(d.header["covers"], [])
        self.assertEqual(d.header["why"], "the ports moved")
        self.assertEqual(d.header["summary"], "An old page | with a pipe")

    def test_single_quotes_and_comment(self):
        d = parse("---\nsummary: 'it''s: here'\nstatus: current\nchecked: 2026-02-03 # proposed\n---\n# T\n")
        self.assertIsNone(d.header_error)
        self.assertEqual(d.header["summary"], "it's: here")
        self.assertEqual(d.header["checked"], datetime.date(2026, 2, 3))

    def test_since_is_a_date(self):
        d = parse("---\nsummary: s\nstatus: record\nsince: 2025-12-31\n---\n")
        self.assertEqual(d.header["since"], datetime.date(2025, 12, 31))

    def assert_bad(self, text, word):
        d = parse(text)
        self.assertIsNone(d.header)
        self.assertIsNotNone(d.header_error)
        self.assertIn(word, d.header_error)

    def test_unknown_field(self):
        d = dx.load_doc(FIXTURE, "docs/broken.md")
        self.assertIsNone(d.header)
        self.assertIn("owner", d.header_error)

    def test_tab(self):
        self.assert_bad("---\nsummary:\ts\nstatus: current\n---\n", "tab")

    def test_nested_map(self):
        self.assert_bad("---\nsummary: s\ncovers:\n  roles: web\n---\n", "covers")

    def test_no_closing(self):
        self.assert_bad("---\nsummary: s\nstatus: current\n\n# Title\n", "closing")

    def test_bad_date(self):
        self.assert_bad("---\nsummary: s\nchecked: last week\n---\n", "checked")

    def test_list_where_scalar(self):
        self.assert_bad("---\nsummary: [a, b]\n---\n", "summary")

    def test_scalar_where_list(self):
        self.assert_bad("---\nsummary: s\ncovers: roles/web/\n---\n", "covers")

    def test_twice(self):
        self.assert_bad("---\nsummary: s\nsummary: t\n---\n", "twice")

    def test_unclosed_quote(self):
        self.assert_bad("---\nsummary: \"half\n---\n", "quote")

    def test_rule_then_prose_is_no_header(self):
        d = dx.load_doc(FIXTURE, "docs/plain.md")
        self.assertIsNone(d.header)
        self.assertIsNone(d.header_error)
        self.assertEqual([h.text for h in d.headings], ["Plain"])

    def test_no_header_at_all(self):
        d = dx.load_doc(FIXTURE, "docs/log/2026-01-01-note.md")
        self.assertIsNone(d.header)
        self.assertIsNone(d.header_error)


class HeadingTest(unittest.TestCase):
    def setUp(self):
        self.d = dx.load_doc(FIXTURE, "docs/fences.md")

    def test_fenced_lines_are_no_headings(self):
        self.assertEqual([(h.level, h.text) for h in self.d.headings],
                         [(1, "Fences"), (2, "Install"), (3, "As run"), (2, "Upgrade"), (3, "As run")])

    def test_ranges_and_last_line(self):
        self.assertEqual([(h.line_from, h.line_to) for h in self.d.headings],
                         [(1, 28), (3, 13), (10, 13), (14, 28), (26, 28)])
        self.assertEqual(len(self.d.lines), 28)

    def test_parents(self):
        h = self.d.headings
        self.assertIsNone(h[0].parent)
        self.assertIs(h[2].parent, h[1])
        self.assertIs(h[4].parent, h[3])

    def test_anchor_repeat(self):
        self.assertEqual([h.anchor for h in self.d.headings],
                         ["fences", "install", "as-run", "upgrade", "as-run-1"])

    def test_anchor_backticks_and_date(self):
        d = dx.load_doc(FIXTURE, "docs/full.md")
        self.assertEqual(d.headings[2].text, "The `nginx` config (2026-01-02)")
        self.assertEqual(d.headings[2].anchor, "the-nginx-config-2026-01-02")
        self.assertEqual(d.headings[0].line_from, 11)

    def test_closing_hashes_dropped(self):
        d = parse("## Title ##\n")
        self.assertEqual(d.headings[0].text, "Title")

    def test_fences(self):
        f = self.d.fences
        self.assertEqual([(x.info, x.line_from, x.line_to) for x in f],
                         [("bash host=web1 user=root", 5, 8), ("markdown", 16, 20), ("", 22, 24)])
        self.assertEqual(f[0].attrs, {"host": "web1", "user": "root"})
        self.assertEqual(f[1].attrs, {})

    def test_unclosed_fence_runs_to_the_end(self):
        d = parse("# A\n```\n# b\n")
        self.assertEqual([h.text for h in d.headings], ["A"])
        self.assertEqual((d.fences[0].line_from, d.fences[0].line_to), (2, 3))

    def test_reference_in_fence_is_inside(self):
        self.assertTrue(self.d.in_fence(6))
        self.assertFalse(self.d.in_fence(10))


class ConfigTest(unittest.TestCase):
    def test_find_root(self):
        self.assertEqual(dx.find_root(FIXTURE / "docs" / "log"), FIXTURE)

    def test_kinds(self):
        cfg = dx.load_config(FIXTURE)
        kinds = {d.path: dx.kind(d, cfg) for d in dx.docs(cfg, errors=[])}
        self.assertEqual(kinds, {
            "docs/broken.md": "doc", "docs/fences.md": "doc", "docs/full.md": "doc",
            "docs/log/2026-01-01-note.md": "record", "docs/old.md": "doc", "docs/plain.md": "doc"})

    def test_docs_sorted_by_bytes(self):
        cfg = dx.load_config(FIXTURE)
        paths = [d.path for d in dx.docs(cfg, errors=[])]
        self.assertEqual(paths, sorted(paths, key=lambda p: p.encode()))

    def test_defaults_without_file(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t)
            (root / ".git").mkdir()
            (root / "a.md").write_text("# A\n")
            (root / "sub").mkdir()
            (root / "sub" / "b.md").write_text("# B\n")
            (root / "c.txt").write_text("c\n")
            cfg = dx.load_config(root)
            self.assertEqual([d.path for d in dx.docs(cfg, errors=[])], ["a.md", "sub/b.md"])
            self.assertEqual(cfg.records, [])

    def test_needs_newer(self):
        with tempfile.TemporaryDirectory() as t:
            pathlib.Path(t, ".docsx.toml").write_text("needs = 99\n")
            rc, out, err = run("head", cwd=t)
            self.assertEqual(rc, 2)
            self.assertIn("this repo needs docsx 99", err)
            self.assertNotIn("Traceback", err)

    def test_unreadable_toml(self):
        with tempfile.TemporaryDirectory() as t:
            pathlib.Path(t, ".docsx.toml").write_text("needs = \n")
            rc, out, err = run("head", cwd=t)
            self.assertEqual(rc, 2)
            self.assertIn(".docsx.toml", err)
            self.assertNotIn("Traceback", err)

    def test_unknown_key(self):
        with tempfile.TemporaryDirectory() as t:
            pathlib.Path(t, ".docsx.toml").write_text("nedds = 1\n")
            rc, out, err = run("head", cwd=t)
            self.assertEqual(rc, 2)
            self.assertIn("nedds", err)


class CommandTest(unittest.TestCase):
    def test_version(self):
        self.assertEqual(run("--version"), (0, "8\n", ""))

    def test_usage(self):
        rc, out, err = run()
        self.assertEqual(rc, 2)
        rc, out, err = run("frobnicate")
        self.assertEqual(rc, 2)

    def test_map(self):
        rc, out, err = run("map", "docs/fences.md")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out, "1-28  Fences\n"
                              "  3-13  Install\n"
                              "    10-13  As run\n"
                              "  14-28  Upgrade\n"
                              "    26-28  As run\n")

    def test_map_from_a_subfolder(self):
        rc, out, err = run("map", "full.md", cwd=FIXTURE / "docs")
        self.assertEqual(rc, 0, err)
        self.assertTrue(out.startswith("11-25  The web tier\n"))

    def test_map_missing(self):
        rc, out, err = run("map", "docs/nothing.md")
        self.assertEqual(rc, 3)
        self.assertIn("docs/nothing.md", err)

    def test_section_by_name(self):
        rc, out, err = run("section", "docs/full.md", "Cache")
        self.assertEqual((rc, out), (0, "## Cache\n\nLast.\n"))

    def test_section_quoted_name(self):
        rc, out, err = run("section", "docs/full.md", '"Cache"')
        self.assertEqual((rc, out), (0, "## Cache\n\nLast.\n"))

    def test_section_with_backticks(self):
        rc, out, err = run("section", "docs/full.md", "The `nginx` config (2026-01-02)")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out, "### The `nginx` config (2026-01-02)\n\nMore.\n\n")

    def test_section_by_parent(self):
        rc, out, err = run("section", "docs/fences.md", '"Upgrade" > "As run"')
        self.assertEqual((rc, out), (0, "### As run\n\nDone twice.\n"))

    def test_section_ambiguous(self):
        rc, out, err = run("section", "docs/fences.md", "As run")
        self.assertEqual(rc, 3)
        self.assertEqual(out, "")
        self.assertIn('10-13  "Install" > "As run"', err)
        self.assertIn('26-28  "Upgrade" > "As run"', err)

    def test_section_missing(self):
        rc, out, err = run("section", "docs/fences.md", "Nowhere")
        self.assertEqual(rc, 3)
        self.assertIn("Nowhere", err)
        rc, out, err = run("section", "docs/fences.md", '"Install" > "Nowhere"')
        self.assertEqual(rc, 3)

    def test_head_named(self):
        rc, out, err = run("head", "docs/full.md", "docs/old.md")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out, "| path | status | checked | summary |\n"
                              "|---|---|---|---|\n"
                              "| docs/full.md | current | 2026-01-02 | The web tier: proxies, # ports and the cache |\n"
                              "| docs/old.md | stale |  | An old page \\| with a pipe |\n")

    def test_head_all(self):
        rc, out, err = run("head")
        self.assertEqual(rc, 1)
        self.assertEqual(out.splitlines()[2:],
                         ["| docs/full.md | current | 2026-01-02 | The web tier: proxies, # ports and the cache |",
                          "| docs/old.md | stale |  | An old page \\| with a pipe |"])
        self.assertEqual(err.count("\n"), 1)
        self.assertIn("docs/broken.md", err)
        self.assertIn("owner", err)

    def test_head_missing(self):
        rc, out, err = run("head", "docs/nothing.md")
        self.assertEqual(rc, 3)


class BadFileTest(unittest.TestCase):
    """Review Focus 3: one line on stderr naming the file and what is wrong; the rest goes on; no traceback."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        (self.root / ".docsx.toml").write_text('docs = ["*.md"]\n')
        good = "---\nsummary: Good\nstatus: current\nchecked: 2026-01-01\ncovers: []\n---\n# Good\n"
        (self.root / "good.md").write_text(good)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, name, word):
        rc, out, err = run("head", cwd=self.root)
        self.assertEqual(rc, 1)
        self.assertNotIn("Traceback", err)
        lines = err.splitlines()
        self.assertEqual(len(lines), 1, err)
        self.assertIn(name, lines[0])
        self.assertIn(word, lines[0])
        self.assertIn("| good.md | current |", out)
        rc, out, err = run("map", name, cwd=self.root)
        self.assertEqual(rc, 1)
        self.assertNotIn("Traceback", err)
        self.assertIn(word, err)

    def test_crlf(self):
        (self.root / "crlf.md").write_bytes(b"# A\r\nb\r\n")
        self.check("crlf.md", "CRLF")

    def test_bom(self):
        (self.root / "bom.md").write_bytes(b"\xef\xbb\xbf# A\n")
        self.check("bom.md", "BOM")

    def test_not_utf8(self):
        (self.root / "latin.md").write_bytes(b"# Caf\xe9\n")
        self.check("latin.md", "UTF-8")

    def test_empty(self):
        (self.root / "empty.md").write_bytes(b"")
        self.check("empty.md", "empty")

    def test_symlink(self):
        os.symlink("good.md", self.root / "link.md")
        self.check("link.md", "symlink")


CHECK = HERE / "fixtures" / "docsx" / "check"
LAST_OK = "docsx check: ok (1 known)"
NOT_GEN = "header,links,refs"


class CheckRepo(unittest.TestCase):
    """A copy of the check fixture in a temporary folder, changed by each test."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / "repo"
        shutil.copytree(CHECK, self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def read(self, rel):
        return (self.root / rel).read_text()

    def edit(self, rel, old, new):
        text = self.read(rel)
        self.assertIn(old, text, f"{rel} has no {old!r}")
        self.write(rel, text.replace(old, new, 1))

    def check(self, *args):
        return run("check", *args, cwd=self.root)

    def fails(self, *lines, args=()):
        """`docsx check` exits 1 and prints exactly these new failures, then the count. Without `--only`, the
        checks but `gen` (a page added changes the generated block; GenTest checks that)."""
        rc, out, err = self.check(*(args if "--only" in args else (*args, "--only", NOT_GEN)))
        self.assertNotIn("Traceback", err)
        self.assertEqual(rc, 1, out + err)
        got = out.splitlines()
        self.assertEqual(got[:-1], list(lines), out)
        self.assertEqual(got[-1], f"docsx check: failed: {len(lines)} new (1 known)")
        return out

    def passes(self, *args):
        rc, out, err = self.check(*(args if "--only" in args else (*args, "--only", NOT_GEN)))
        self.assertEqual(rc, 0, out + err)
        self.assertNotIn("Traceback", err)
        return out


HEADER = "---\nsummary: New\nstatus: current\nchecked: 2026-01-01\ncovers: []\n---\n\n# New\n"


class CheckFixtureTest(CheckRepo):
    def test_fixture_passes_with_one_known(self):
        out = self.passes()
        self.assertEqual(out, LAST_OK + "\n")

    def test_full_prints_everything(self):
        rc, out, err = self.check("--full")
        self.assertEqual(rc, 1)
        self.assertEqual(out, 'refs docs/web.md: docs/old.md "Renamed"\n'
                              "docsx check: failed: 0 new (1 known)\n")

    def test_list(self):
        rc, out, err = self.check("--list")
        self.assertEqual(rc, 0)
        self.assertEqual([ln.split()[0] for ln in out.splitlines()], ["header", "links", "refs", "gen", "facts", "commands"])
        rc, out, err = self.check("--list", "--full")
        self.assertEqual([ln.split()[0] for ln in out.splitlines()],
                         ["header", "links", "refs", "gen", "facts", "commands", "xrefs", "web"])
        rc, out, err = self.check("--list", "--only", "refs,links")
        self.assertEqual([ln.split()[0] for ln in out.splitlines()], ["links", "refs"])

    def test_only_unknown(self):
        rc, out, err = self.check("--only", "spelling")
        self.assertEqual(rc, 2)
        self.assertIn("spelling", err)

    def test_only_leaves_other_known_lines_alone(self):
        out = self.passes("--only", "links")
        self.assertEqual(out, "docsx check: ok (0 known)\n")

    def test_checks_table(self):
        self.assertEqual(list(dx.CHECKS), ["header", "links", "refs", "gen", "facts", "commands", "xrefs", "web"])
        self.assertEqual(dx.NIGHTLY_ONLY, ("xrefs", "web"))
        f = dx.Failure("links", "docs/a.md", "x.md: no such file")
        self.assertEqual(f.line, "links docs/a.md: x.md: no such file")

    def test_old_needs(self):
        self.edit(".docsx.toml", "needs = 2", f"needs = {dx.VERSION + 1}")
        rc, out, err = self.check()
        self.assertEqual(rc, 2)
        self.assertIn(f"needs docsx {dx.VERSION + 1}", err)


class HeaderCheckTest(CheckRepo):
    def test_no_header(self):
        self.write("docs/new.md", "# New\n")
        self.fails("header docs/new.md: no header")

    def test_malformed(self):
        self.write("docs/new.md", "---\nsummary:\tNew\n---\n# New\n")
        self.fails("header docs/new.md: a malformed header: line 2: a tab (spaces only)")

    def test_required_per_status(self):
        self.write("docs/a.md", "---\nsummary: A\nstatus: current\ncovers: []\n---\n# A\n")
        self.write("docs/b.md", "---\nsummary: B\nstatus: current\nchecked: 2026-01-01\n---\n# B\n")
        self.write("docs/c.md", "---\nsummary: C\nstatus: record\n---\n# C\n")
        self.write("docs/d.md", "---\nsummary: D\nstatus: stale\n---\n# D\n")
        self.write("docs/e.md", "---\nstatus: stale\nwhy: w\n---\n# E\n")
        self.write("docs/f.md", "---\nsummary: F\n---\n# F\n")
        self.fails("header docs/a.md: no checked (a current page needs it)",
                   "header docs/b.md: no covers (a current page needs it; [] when it covers no code)",
                   "header docs/c.md: no since (a record needs it)",
                   "header docs/d.md: no why (a stale page needs it)",
                   "header docs/e.md: no summary",
                   "header docs/f.md: no status (current, record or stale)")

    def test_bad_status(self):
        self.write("docs/new.md", HEADER.replace("current", "draft"))
        self.fails("header docs/new.md: status: draft is none of current, record, stale")

    def test_checked_in_the_future(self):
        self.write("docs/new.md", HEADER.replace("2026-01-01", "2999-01-01"))
        self.fails("header docs/new.md: checked: 2999-01-01 lies in the future")

    def test_covers(self):
        self.write("docs/new.md", HEADER.replace("covers: []", "covers: [roles/web, tools/deploy/, roles/db/]"))
        self.fails("header docs/new.md: covers: roles/db/: no such file or folder",
                   "header docs/new.md: covers: roles/web: a folder: end it with /",
                   "header docs/new.md: covers: tools/deploy/: not a folder")

    def test_hosts(self):
        self.write("docs/new.md", HEADER.replace("covers: []", "covers: []\nhosts: [web2, web9, _meta]"))
        self.fails("header docs/new.md: hosts: _meta is no host or group",
                   "header docs/new.md: hosts: web9 is no host or group")

    def test_names(self):
        cfg = dx.load_config(self.root)
        self.assertEqual(dx.names(cfg), {"all", "web", "web1", "web2"})

    def test_names_run_once(self):
        self.edit(".docsx.toml", 'hosts = "cat inventory.json"', 'hosts = "echo x >> calls; cat inventory.json"')
        self.edit("docs/old.md", "why: the ports moved", "why: the ports moved\nhosts: [web2]")
        self.passes()
        self.assertEqual(self.read("calls"), "x\n")

    def test_names_command_fails(self):
        self.edit(".docsx.toml", 'hosts = "cat inventory.json"', 'hosts = "exit 4"')
        rc, out, err = self.check()
        self.assertEqual(rc, 2)
        self.assertIn("exit 4", err)

    def test_summary_too_long(self):
        self.write("docs/new.md", HEADER.replace("summary: New", "summary: " + "x" * 201))
        self.fails("header docs/new.md: summary: 201 characters, more than 200")

    def test_summary_of_several_lines(self):
        self.write("docs/new.md", HEADER.replace("summary: New", "summary: |\n  one\n  two"))
        out = self.fails("header docs/new.md: a malformed header: the header: a nested map or an indented line "
                         "(line 3): only scalars and lists")
        self.assertIn("docs/new.md", out)

    def test_record_folder_and_no_header_pass(self):
        self.write("docs/log/2026-01-02.md", "# Another note\n")
        self.write("AGENTS.md", self.read("AGENTS.md") + "\nMore.\n")
        self.passes()

    def test_unreadable_file(self):
        (self.root / "docs" / "crlf.md").write_bytes(b"# A\r\n")
        self.fails("header docs/crlf.md: CRLF line ends (LF only)")


class LinksCheckTest(CheckRepo):
    def test_missing_file_and_anchor(self):
        self.write("docs/new.md", HEADER + "[a](gone.md), [b](web.md#nowhere), [c](#new), [d](#none), "
                   "[e](../roles/db/), [f](<web.md#cache> \"title\")\n")
        self.fails("links docs/new.md: #none: no such heading",
                   "links docs/new.md: ../roles/db/: no such file",
                   "links docs/new.md: gone.md: no such file",
                   "links docs/new.md: web.md#nowhere: no such heading in docs/web.md")

    def test_out_of_the_repo(self):
        self.write("docs/new.md", HEADER + "[out](../../elsewhere.md)\n")
        self.fails("links docs/new.md: ../../elsewhere.md: leaves the repo")

    def test_wrapped_text_and_reference_definition(self):
        self.write("docs/new.md", HEADER + "[a link\nthat wraps](gone.md)\n\n[r]: other.md\n")
        self.fails("links docs/new.md: gone.md: no such file",
                   "links docs/new.md: other.md: no such file")

    def test_record_checks_files_only(self):
        self.write("docs/log/2026-01-02.md", "# N\n\n[a](../web.md#none) [b](../gone.md)\n")
        self.fails("links docs/log/2026-01-02.md: ../gone.md: no such file")

    def test_anchor_of_a_repeat_and_backticks(self):
        self.write("docs/new.md", HEADER + "\n## A\n\n## A\n\n[x](#a-1) [y](old.md#the-fix-2025-01-01)\n")
        self.passes()

    def test_skip(self):
        self.edit(".docsx.toml", 'no_header = ["AGENTS.md"]', 'no_header = ["AGENTS.md"]\nskip = ["docs/skip/"]')
        self.write("docs/skip/x.md", "# X\n[a](gone.md) `docs/web.md` \"Gone\"\n")
        self.passes()


class RefsCheckTest(CheckRepo):
    def test_renamed_heading(self):
        self.edit("docs/old.md", "## The fix\n", "## The repair\n")
        self.fails('links docs/web.md: old.md#the-fix: no such heading in docs/old.md',
                   'refs docs/web.md: docs/old.md "Old" > "The fix"',
                   'refs docs/web.md: docs/old.md "The fix"')

    def test_wrapped(self):
        self.edit("docs/past.md", "## How it went", "## How it ran")
        self.fails('links docs/web.md: past.md#how-it-went: no such heading in docs/past.md',
                   'refs docs/web.md: docs/past.md "How it went"')

    def test_link_form(self):
        self.write("docs/new.md", HEADER + '[the page](web.md) "Proxies" and [it](web.md#cache) "Gone"\n')
        self.fails('refs docs/new.md: docs/web.md "Gone"')

    def test_bare_form_from_the_folder_and_root(self):
        self.write("docs/new.md", HEADER + 'web.md "Proxies", docs/web.md "Cache", web.md "Gone", '
                   'AGENTS.md "Never", ../AGENTS.md "Never", `./web.md` "Cache"\n')
        self.fails('refs docs/new.md: docs/web.md "Gone"')

    def test_trailing_group_and_spaces(self):
        self.write("docs/new.md", HEADER + '`docs/old.md` "The `fix`" and `docs/web.md`  "The  web\ntier"\n')
        self.passes()

    def test_title_before_a_subtitle_and_dates(self):
        self.write("docs/new.md", HEADER + "\n## Two links: the second link\n\n## The checks (`x`, 2026-01-02)\n\n"
                   "## Stage 3 - the end\n\n"
                   '`docs/new.md` "Two links", "The checks (`x`)", "The checks", "Stage 3" and "Two"\n')
        self.fails('refs docs/new.md: docs/new.md "Two"')

    def test_bold_leads(self):
        self.write("docs/new.md", HEADER + "\n## Run\n\n**With a runner** (`r`): text.\n\n- **Kept off.** Text.\n\n"
                   '`docs/new.md` "With a runner", "Kept off", "Run" > "With a runner" and "New" > "Kept off"\n'
                   "\n```\n**In a fence**\n```\n\n"
                   '`docs/new.md` "In a fence"\n')
        self.fails('refs docs/new.md: docs/new.md "In a fence"',
                   'refs docs/new.md: docs/new.md "New" > "Kept off"')

    def test_list_of_headings(self):
        self.write("docs/new.md", HEADER + '`docs/web.md` "Proxies", "Gone" and "Cache"\n')
        self.fails('refs docs/new.md: docs/web.md "Gone"')

    def test_chain_needs_the_parent(self):
        self.write("docs/new.md", HEADER + '`docs/web.md` "Cache" > "Proxies"\n')
        self.fails('refs docs/new.md: docs/web.md "Cache" > "Proxies"')

    def test_ambiguous_passes(self):
        self.write("docs/new.md", HEADER + "\n## Run\n\n### As run\n\n## Again\n\n### As run\n\n"
                   'See `docs/new.md` "As run".\n')
        self.passes()

    def test_missing_file(self):
        self.write("docs/new.md", HEADER + 'See `docs/gone.md` "Somewhere".\n')
        self.fails('refs docs/new.md: docs/gone.md "Somewhere": no such file')

    def test_another_repos_form_is_left(self):
        self.write("docs/new.md", HEADER + 'See other-repo:docs/gone.md "Somewhere" and '
                   '`other-repo:docs/gone.md` "Somewhere".\n')
        self.passes()

    def test_not_in_a_record(self):
        self.write("docs/past.md", self.read("docs/past.md") + '\n`docs/web.md` "Gone"\n')
        self.passes()


class RatchetTest(CheckRepo):
    def test_only_the_new_one_is_printed(self):
        self.write("docs/new.md", HEADER + "[a](gone.md)\n")
        self.fails("links docs/new.md: gone.md: no such file")

    def test_fixed_known_line(self):
        self.edit("docs/web.md", ' One that went: `docs/old.md` "Renamed".', "")
        rc, out, err = self.check()
        self.assertEqual(rc, 1)
        self.assertEqual(out, 'known docs/web.md: fixed, take it out: refs docs/old.md "Renamed"\n'
                              "docsx check: failed: 1 new (0 known)\n")

    def test_the_same_failure_twice_is_one_line(self):
        self.write("docs/new.md", HEADER + "[a](gone.md) and [b](gone.md)\n")
        self.fails("links docs/new.md: gone.md: no such file")

    def test_write_known(self):
        self.write("docs/new.md", HEADER + "[a](gone.md)\n")
        self.write("docs/b.md", "# B\n")
        rc, out, err = self.check("--only", NOT_GEN, "--write-known")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.read(".docsx-known"),
                         "header docs/b.md: no header\n"
                         "links docs/new.md: gone.md: no such file\n"
                         'refs docs/web.md: docs/old.md "Renamed"\n')
        rc, out, err = self.check("--only", NOT_GEN)
        self.assertEqual((rc, out), (0, "docsx check: ok (3 known)\n"))

    def test_write_known_with_only_keeps_the_others(self):
        self.write("docs/new.md", HEADER + "[a](gone.md)\n")
        rc, out, err = self.check("--only", "links", "--write-known")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.read(".docsx-known"),
                         "links docs/new.md: gone.md: no such file\n"
                         'refs docs/web.md: docs/old.md "Renamed"\n')

    def test_known_file_renamed(self):
        (self.root / "docs" / "web.md").rename(self.root / "docs" / "www.md")
        self.edit("AGENTS.md", "`docs/web.md` \"Proxies\"", "`docs/www.md` \"Proxies\"")
        self.edit("AGENTS.md", "- `docs/web.md`:", "- `docs/www.md`:")
        self.edit("docs/log/2026-01-01.md", "../web.md", "../www.md")
        self.edit("docs/past.md", "(web.md", "(www.md")
        rc, out, err = self.check()
        self.assertEqual(rc, 1)
        self.assertEqual(out, 'refs docs/www.md: docs/old.md "Renamed"\n'
                              'known docs/web.md: fixed, take it out: refs docs/old.md "Renamed"\n'
                              "docsx check: failed: 2 new (0 known)\n")


class GenTest(CheckRepo):
    def test_block_byte_for_byte(self):
        want = self.read("AGENTS.md")
        start = want.index("<!-- docsx:where -->\n") + len("<!-- docsx:where -->\n")
        end = want.index("<!-- /docsx:where -->")
        self.write("AGENTS.md", want[:start] + "- an old line\n" + want[end:])
        rc, out, err = run("gen", cwd=self.root)
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.read("AGENTS.md"), want)
        rc, out, err = run("gen", cwd=self.root)
        self.assertEqual(self.read("AGENTS.md"), want)
        self.assertEqual(run("gen", "--check", cwd=self.root)[0], 0)

    def test_check_shows_a_diff(self):
        self.edit("docs/web.md", "proxies and the cache\"", "proxies, the cache\"")
        rc, out, err = run("gen", "--check", cwd=self.root)
        self.assertEqual(rc, 1)
        self.assertIn("-- `docs/web.md`: The web tier: proxies and the cache", out)
        self.assertIn("+- `docs/web.md`: The web tier: proxies, the cache", out)
        self.fails("gen AGENTS.md: the generated block differs from the headers (docsx gen writes it)",
                   args=("--only", "header,links,refs,gen"))

    def test_new_page_sorts_in(self):
        self.write("docs/new.md", HEADER)
        self.assertEqual(run("gen", cwd=self.root)[0], 0)
        text = self.read("AGENTS.md")
        lines = text.split("<!-- docsx:where -->\n")[1].split("<!-- /docsx:where -->")[0].splitlines()
        self.assertEqual(lines[0], "- `docs/new.md`: New")

    def test_no_markers(self):
        self.edit("AGENTS.md", "<!-- /docsx:where -->\n", "")
        rc, out, err = run("gen", cwd=self.root)
        self.assertEqual(rc, 2)
        self.assertIn("<!-- /docsx:where -->", err)
        rc, out, err = run("gen", "--check", cwd=self.root)
        self.assertEqual(rc, 2)

    def test_no_gen_table(self):
        self.write(".docsx.toml", "needs = 2\n")
        rc, out, err = run("gen", cwd=self.root)
        self.assertEqual(rc, 2)
        self.assertIn("[gen]", err)
        self.assertEqual(run("check", "--only", "gen", cwd=self.root)[0], 0)


class DefaultsCheckTest(unittest.TestCase):
    def test_no_config_ends_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "README.md").write_text("# R\n\n[x](gone.md) `a.md` \"B\"\n")
            (root / "bad.md").write_bytes(b"\xff")
            rc, out, err = run("check", "--full", cwd=root)
            self.assertEqual(rc, 1)
            self.assertNotIn("Traceback", err)
            self.assertIn("header README.md: no header", out)
            self.assertIn("links README.md: gone.md: no such file", out)
            self.assertTrue(out.endswith("docsx check: failed: 4 new (0 known)\n"), out)


PROPOSED = "---\nsummary: New\nstatus: current\nchecked: 2026-01-01 # proposed\ncovers: []\n---\n\n# New\n"


class ProposedCheckTest(CheckRepo):
    def test_proposed_passes_a_merge(self):
        self.write("docs/new.md", PROPOSED)
        self.passes()

    def test_proposed_fails_the_full_check(self):
        self.write("docs/new.md", PROPOSED)
        rc, out, err = self.check("--full", "--only", NOT_GEN)
        self.assertEqual(rc, 1)
        self.assertIn("header docs/new.md: " + dx.PROPOSED_WHAT + "\n", out)
        self.assertTrue(out.endswith("docsx check: failed: 1 new (1 known)\n"), out)

    def test_a_known_proposed_line_is_not_fixed_without_full(self):
        self.write("docs/new.md", PROPOSED)
        self.write(".docsx-known", self.read(".docsx-known") + "header docs/new.md: " + dx.PROPOSED_WHAT + "\n")
        out = self.passes()
        self.assertEqual(out, LAST_OK + "\n")


REF = """---
summary: Reference
status: current
checked: 2026-01-01
covers: []
---

# Reference

## Roles (`roles/`)

Some text, then a small table that is not the one.

| Flag | Shows |
|---|---|
| `-v` | more |

| Role | What |
|---|---|
| `web` | The web tier |
| `db` | The database |

## Tools

| Script | What |
|---|---|
| `tools/deploy up \\| down`, `other words` | Deploys |

## Playbooks

| Playbook | What |
|---|---|
| `site`, `bench` | Everything; the bench |

## Hosts and addresses

| Address | Name | What |
|---|---|---|
| `10.0.0.1` | web1 | The first |
| `10.0.0.2` | web2 (and `web2b`) | The second |
| `10.0.0.9` | (reserved) | A VIP |
"""

FACTS = """
[[facts]]
name = "roles"
doc = "docs/ref.md"
heading = "Roles"
column = "Role"
glob = "roles/*/"

[[facts]]
name = "tools"
doc = "docs/ref.md"
heading = "Tools"
column = "Script"
glob = "tools/*"
executable = true
match = '^tools/(\\S+)'

[[facts]]
name = "playbooks"
doc = "docs/ref.md"
heading = "Playbooks"
column = "Playbook"
glob = "plays/*.yml"
strip = ".yml"

[[facts]]
name = "hosts"
doc = "docs/ref.md"
heading = "Hosts and addresses"
column = "Name"
command = ["cat", "hosts.json"]
pairs = true
value_column = "Address"
rule = "rows"
match = '^[a-z][a-z0-9-]*'
name_format = "{}"
"""

HOSTS = '{"web1": "10.0.0.1", "web2": "10.0.0.2"}\n'
GEN_TABLE = """<!-- docsx:table hosts -->
| Address | Name | What |
|---|---|---|
| `10.0.0.1` | web1 | The first |
| `10.0.0.2` | web2 | The second |
<!-- /docsx:table hosts -->
"""


class FactsTest(CheckRepo):
    """The check fixture with docs/ref.md (four tables), roles/db/, plays/, an executable tool and hosts.json; its
    `.docsx.toml` gains four [[facts]] entries."""

    def setUp(self):
        super().setUp()
        self.write("docs/ref.md", REF)
        self.write("roles/db/main.yml", "---\n")
        self.write("plays/site.yml", "---\n")
        self.write("plays/bench.yml", "---\n")
        self.write("hosts.json", HOSTS)
        os.chmod(self.root / "tools/deploy", 0o755)
        self.edit(".docsx.toml", "needs = 2\n", "needs = 4\n")
        self.write(".docsx.toml", self.read(".docsx.toml") + FACTS)

    def facts(self, *lines):
        return self.fails(*lines, args=("--only", "facts"))

    def test_passes(self):
        self.assertEqual(self.passes("--only", "facts"), "docsx check: ok (0 known)\n")

    def fails(self, *lines, args=()):
        rc, out, err = self.check(*args)
        self.assertNotIn("Traceback", err)
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(out.splitlines(), [*lines, f"docsx check: failed: {len(lines)} new (0 known)"])

    def test_a_row_with_no_file(self):
        shutil.rmtree(self.root / "roles/db")
        self.facts('facts docs/ref.md: "Roles": db: a row, though the code has none')

    def test_a_file_with_no_row(self):
        self.write("roles/cache/main.yml", "---\n")
        self.facts('facts docs/ref.md: "Roles": cache: no row, though the code has it')

    def test_a_cell_with_two_names(self):
        os.remove(self.root / "plays/bench.yml")
        self.facts('facts docs/ref.md: "Playbooks": bench: a row, though the code has none')
        self.edit("docs/ref.md", "| `web` | The web tier |\n| `db` | The database |\n",
                  "| `web`, `db` | The tiers |\n")
        self.write("plays/bench.yml", "---\n")
        self.passes("--only", "facts")

    def test_a_placeholder_row(self):
        self.edit("docs/ref.md", "| `db` | The database |", "| `db_<n>` | The databases |")
        self.facts('facts docs/ref.md: "Roles": db: no row, though the code has it',
                   'facts docs/ref.md: "Roles": db_<n>: a row, though the code has none')
        shutil.rmtree(self.root / "roles/db")
        self.facts('facts docs/ref.md: "Roles": db_<n>: a row, though the code has none')
        self.write("roles/db_main/main.yml", "---\n")
        self.write("roles/db_copy/main.yml", "---\n")
        self.passes("--only", "facts")

    def test_only_executables(self):
        self.write("tools/notes", "text\n")
        self.passes("--only", "facts")
        os.chmod(self.root / "tools/notes", 0o755)
        self.facts('facts docs/ref.md: "Tools": notes: no row, though the code has it')

    def test_pairs_value_held_against_the_column(self):
        self.write("hosts.json", '{"web1": "10.0.0.7", "web2": "10.0.0.2"}\n')
        self.facts('facts docs/ref.md: "Hosts and addresses": web1: Address is 10.0.0.1, the code says 10.0.0.7')

    def test_rows_rule(self):
        self.write("hosts.json", '{"web1": "10.0.0.1", "web2": "10.0.0.2", "web3": "10.0.0.3"}\n')
        self.facts('facts docs/ref.md: "Hosts and addresses": web3: no row, though the code has it')

    def test_ignore_and_key(self):
        self.write("hosts.json", '{"vars": {"web1": "10.0.0.1", "web2": "10.0.0.2", "lo": "127.0.0.1"}}\n')
        self.edit(".docsx.toml", 'rule = "rows"\n', 'rule = "rows"\nkey = "vars"\nignore = ["lo"]\n')
        self.passes("--only", "facts")

    def test_a_list_command(self):
        self.write("roles.json", '["web", "db", "_meta"]\n')
        self.edit(".docsx.toml", 'glob = "roles/*/"\n', 'command = "cat roles.json"\nrule = "rows"\n')
        self.passes("--only", "facts")

    def assert_exit_2(self, word):
        rc, out, err = self.check("--only", "facts")
        self.assertEqual(rc, 2, out + err)
        self.assertNotIn("Traceback", err)
        self.assertIn(word, err)

    def test_a_table_not_found(self):
        self.edit(".docsx.toml", 'heading = "Tools"', 'heading = "Gone"')
        self.assert_exit_2('"Gone"')

    def test_a_column_not_found(self):
        self.edit(".docsx.toml", 'column = "Script"', 'column = "Tool"')
        self.assert_exit_2("Tool")

    def test_a_value_column_not_found(self):
        self.edit(".docsx.toml", 'value_column = "Address"', 'value_column = "IP"')
        self.assert_exit_2("IP")

    def test_a_bad_entry(self):
        self.edit(".docsx.toml", 'strip = ".yml"', 'strip = ".yml"\nstirp = 1')
        self.assert_exit_2("stirp")

    def test_glob_and_command(self):
        self.edit(".docsx.toml", 'strip = ".yml"', 'strip = ".yml"\ncommand = ["true"]')
        self.assert_exit_2("one of glob and command")

    def test_a_failing_command(self):
        os.remove(self.root / "hosts.json")
        self.assert_exit_2("hosts")

    def test_with_the_others(self):
        self.write("roles/cache/main.yml", "---\n")
        rc, out, err = self.check("--only", NOT_GEN + ",facts")
        self.assertEqual(rc, 1)
        self.assertEqual(out.splitlines()[0], 'facts docs/ref.md: "Roles": cache: no row, though the code has it')


class FactsGenTest(FactsTest):
    """The hosts table between `docsx:table hosts` markers: gen writes its Name and Address columns."""

    def setUp(self):
        super().setUp()
        text = self.read("docs/ref.md")
        start = text.index("| Address |")
        self.write("docs/ref.md", text[:start] + GEN_TABLE)
        self.assertEqual(run("gen", cwd=self.root)[0], 0)  # AGENTS.md gains docs/ref.md's line; the table holds

    DIFFERS = 'facts docs/ref.md: "Hosts and addresses": the table differs from the code (docsx gen writes it)'

    def test_pairs_value_held_against_the_column(self):
        self.write("hosts.json", '{"web1": "10.0.0.7", "web2": "10.0.0.2"}\n')
        self.facts(self.DIFFERS,
                   'facts docs/ref.md: "Hosts and addresses": web1: Address is 10.0.0.1, the code says 10.0.0.7')

    def test_rows_rule(self):
        self.write("hosts.json", '{"web1": "10.0.0.1", "web2": "10.0.0.2", "web3": "10.0.0.3"}\n')
        self.facts(self.DIFFERS, 'facts docs/ref.md: "Hosts and addresses": web3: no row, though the code has it')

    def test_generated_passes(self):
        self.passes("--only", "facts")
        self.assertEqual(run("gen", "--check", cwd=self.root)[0], 0)

    def test_regenerated_keeps_the_hand_cells(self):
        self.write("hosts.json", '{"web1": "10.0.0.1", "web2": "10.0.0.5", "web3": "10.0.0.3"}\n')
        self.facts(self.DIFFERS,
                   'facts docs/ref.md: "Hosts and addresses": web2: Address is 10.0.0.2, the code says 10.0.0.5',
                   'facts docs/ref.md: "Hosts and addresses": web3: no row, though the code has it')
        rc, out, err = run("gen", "--check", cwd=self.root)
        self.assertEqual(rc, 1)
        self.assertIn("-| `10.0.0.2` | web2 | The second |", out)
        self.assertIn("+| `10.0.0.5` | web2 | The second |", out)
        self.assertEqual(run("gen", cwd=self.root)[0], 0)
        self.assertIn("| `10.0.0.1` | web1 | The first |\n| `10.0.0.5` | web2 | The second |\n"
                      "| `10.0.0.3` | web3 |  |\n<!-- /docsx:table hosts -->", self.read("docs/ref.md"))
        self.facts('facts docs/ref.md: "Hosts and addresses": web3: no account yet (its What is empty)')
        self.edit("docs/ref.md", "| web3 |  |", "| web3 | The third |")
        self.passes("--only", "facts")
        before = self.read("docs/ref.md")
        self.assertEqual(run("gen", cwd=self.root)[0], 0)
        self.assertEqual(self.read("docs/ref.md"), before)

    def test_a_name_gone(self):
        self.write("hosts.json", '{"web2": "10.0.0.2"}\n')
        self.assertEqual(run("gen", cwd=self.root)[0], 0)
        self.assertNotIn("web1", self.read("docs/ref.md"))
        self.passes("--only", "facts")

    def test_sorted_by_value(self):
        self.write("hosts.json", '{"web2": "10.0.0.10", "web1": "10.0.0.9"}\n')
        self.edit(".docsx.toml", 'rule = "rows"\n', 'rule = "rows"\nsort = "value"\n')
        self.assertEqual(run("gen", cwd=self.root)[0], 0)
        text = self.read("docs/ref.md")
        self.assertLess(text.index("10.0.0.9"), text.index("10.0.0.10"))

    def test_gen_without_a_where_file(self):
        self.edit(".docsx.toml", 'file = "AGENTS.md"\n', "")
        self.write("hosts.json", '{"web1": "10.0.0.1"}\n')
        self.assertEqual(run("gen", cwd=self.root)[0], 0)
        self.assertNotIn("web2", self.read("docs/ref.md"))

    def test_no_header_between_the_markers(self):
        self.edit("docs/ref.md", "| Address | Name | What |\n|---|---|---|\n", "")
        self.assert_exit_2("hosts")


def git(root, *args, date=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.org", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.org", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = f"{date}T12:00:00+00:00"
    subprocess.run(["git", *args], cwd=root, env=env, check=True, capture_output=True)


NET = """# Net

The network: gateways, DNS and the
firewall. More text after it.

Hosts r1 and dns hold it; `r9` is no host.

It runs `roles/net/` (see roles/net/tasks/main.yml), `roles/net` again, [the role](roles/net/), `tools/netx`.
Also `built/out.txt` `built/out.txt` `built/`, `tools/netx`, `lib/c.py`, `lib/a.py`, lib/b.py, roles/dns/,
`missing/path`, [other](other.md), `/etc/net`.

```sh
tools/netx up
```
"""


RUN_PAGE = """---
summary: Running it
status: current
checked: 2026-01-02
covers: []
---

# Running it

An untagged fence outside a by-hand section passes:

```sh
ansible-playbook gone.yml
```

## Setup by hand

```sh host=web1
tools/deploy now
deploy --fast
cd ansible && ansible-playbook site.yml --limit web,web1 --tags web
```

```text host=none
ansible-playbook gone.yml
```

## Later

```sh host=laptop
ansible-playbook ansible/site.yml -l '!web2,web:&web1,web*,<host>' --tags=web,db
```
"""

COMMANDS = """
[commands]
playbooks = "ansible/"
tools = ["tools/"]
names = ["deploy", "netx", "jobx"]
elsewhere = ["jobx"]
tags = "sh ../tags.sh {}"
"""

TAGS_SH = """#!/bin/sh
# a fake of `ansible-playbook <x> --list-tags`: its form, two plays
[ -f "$1" ] || exit 4
echo "playbook: $1"
echo "  play #1 (web): web	TAGS: []"
echo "      TASK TAGS: [web, db]"
echo "  play #2 (all): all	TAGS: [base]"
echo "      TASK TAGS: [base, time]"
"""


class CommandsTest(CheckRepo):
    """The check fixture with docs/run.md (a by-hand section), ansible/site.yml, a fake tags command and a
    [commands] table; `[names] places` gains `laptop`."""

    def setUp(self):
        super().setUp()
        self.write("docs/run.md", RUN_PAGE)
        self.write("ansible/site.yml", "---\n")
        self.write("tags.sh", TAGS_SH)
        os.chmod(self.root / "tools/deploy", 0o755)
        self.edit(".docsx.toml", "needs = 2\n", "needs = 5\n")
        self.edit(".docsx.toml", 'hosts = "cat inventory.json"\n',
                  'hosts = "cat inventory.json"\nplaces = ["laptop", "any"]\n')
        self.write(".docsx.toml", self.read(".docsx.toml") + COMMANDS)

    def fails(self, *lines, args=("--only", "commands")):
        rc, out, err = self.check(*args)
        self.assertNotIn("Traceback", err)
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(out.splitlines(), [*lines, f"docsx check: failed: {len(lines)} new (0 known)"])

    def passes(self, *args):
        return super().passes(*(args or ("--only", "commands")))

    def run_line(self, line, host="web1"):
        """docs/run.md's first tagged fence with one more line."""
        self.edit("docs/run.md", "deploy --fast\n", f"deploy --fast\n{line}\n")
        if host != "web1":
            self.edit("docs/run.md", "```sh host=web1", f"```sh host={host}")

    def test_passes(self):
        self.assertEqual(self.passes(), "docsx check: ok (0 known)\n")

    def test_listed(self):
        rc, out, err = self.check("--list")
        self.assertIn("commands", out)

    def test_host_not_a_name(self):
        self.edit("docs/run.md", "```sh host=web1", "```sh host=web9")
        self.fails('commands docs/run.md: "Setup by hand": host=web9: no such host, group or place')

    def test_host_a_group_or_place(self):
        self.edit("docs/run.md", "```sh host=web1", "```sh host=web")
        self.edit("docs/run.md", "```sh host=laptop", "```sh host=any")
        self.passes()

    def test_host_outside_by_hand_checked_too(self):
        self.edit("docs/run.md", "```sh host=laptop", "```sh host=desk")
        self.fails('commands docs/run.md: "Later": host=desk: no such host, group or place')

    def test_by_hand_needs_a_tag(self):
        self.edit("docs/run.md", "```text host=none", "```text")
        self.fails('commands docs/run.md: "Setup by hand": a fence with no host= in a by-hand section '
                   '(host=<place>, or host=none when it is not run)')

    def test_by_hand_in_a_parent_heading_any_case(self):
        self.edit("docs/run.md", "## Setup by hand\n", "## Done BY HAND\n\n### Setup\n")
        self.edit("docs/run.md", "```text host=none", "```")
        self.fails('commands docs/run.md: "Setup": a fence with no host= in a by-hand section '
                   '(host=<place>, or host=none when it is not run)')

    def test_host_none_is_not_read(self):
        self.edit("docs/run.md", "```text host=none\nansible-playbook gone.yml",
                  "```text host=none\nansible-playbook gone.yml --limit nohost\ntools/gone")
        self.passes()

    def test_a_playbook_not_there(self):
        self.run_line("ansible-playbook gone.yml --check")
        self.fails('commands docs/run.md: "Setup by hand": ansible-playbook gone.yml: no such playbook')

    def test_a_playbook_from_the_root_or_after_cd(self):
        self.run_line("ansible-playbook ansible/site.yml && cd ansible && ansible-playbook site.yml")
        self.passes()

    def test_cd_holds_for_the_fence(self):
        self.run_line("cd ansible\n../tools/deploy\n../tools/gone")
        self.fails('commands docs/run.md: "Setup by hand": tools/gone: no such file')

    def test_cd_back_out(self):
        self.run_line("cd ansible && ansible-playbook site.yml\ncd .. && tools/deploy")
        self.passes()
        self.run_line("cd /tmp && tools/gone")
        self.passes()  # outside the repo: not read

    def test_a_limit_not_a_name(self):
        self.run_line("ansible-playbook site.yml --limit web1,web9")
        self.fails('commands docs/run.md: "Setup by hand": --limit web9: no such host or group')

    def test_a_limit_with_equals_and_short(self):
        self.run_line("ansible-playbook site.yml --limit=web8 -l web7")
        self.fails('commands docs/run.md: "Setup by hand": --limit web7: no such host or group',
                   'commands docs/run.md: "Setup by hand": --limit web8: no such host or group')

    def test_a_tag_not_of_the_playbook(self):
        self.run_line("ansible-playbook site.yml --tags web,nope")
        self.fails('commands docs/run.md: "Setup by hand": --tags nope: no such tag of site.yml')

    def test_special_tags_pass(self):
        self.run_line("ansible-playbook site.yml --tags all,always,tagged -t time")
        self.passes()

    def test_no_tags_command_no_tag_check(self):
        self.edit(".docsx.toml", 'tags = "sh ../tags.sh {}"\n', "")
        self.run_line("ansible-playbook site.yml --tags nope")
        self.passes()

    def test_a_tags_command_that_fails(self):
        self.edit(".docsx.toml", 'tags = "sh ../tags.sh {}"\n', 'tags = "exit 3 {}"\n')
        rc, out, err = self.check("--only", "commands")
        self.assertEqual(rc, 2, out + err)
        self.assertIn("[commands] tags", err)
        self.assertNotIn("Traceback", err)

    def test_a_tool_path_not_there(self):
        self.run_line("tools/gone --now")
        self.fails('commands docs/run.md: "Setup by hand": tools/gone: no such file')

    def test_a_tool_path_there(self):
        self.run_line("./tools/deploy x")
        self.passes()

    def test_a_named_tool(self):
        self.run_line("netx read")
        self.fails('commands docs/run.md: "Setup by hand": netx: no such tool in tools/ nor elsewhere')
        self.edit("docs/run.md", "netx read", "jobx queue")
        self.passes()

    def test_a_continued_line(self):
        self.run_line("ansible-playbook site.yml \\\n  --limit web9")
        self.fails('commands docs/run.md: "Setup by hand": --limit web9: no such host or group')

    def test_comments_prompts_sudo_and_env(self):
        self.run_line("# ansible-playbook gone.yml\ntools/deploy  # tools/gone")
        self.passes()
        self.run_line("$ sudo -u ops ANSIBLE_X=1 tools/gone")
        self.fails('commands docs/run.md: "Setup by hand": tools/gone: no such file')

    def test_placeholders_skip_the_word(self):
        self.run_line("ansible-playbook <playbook>.yml --limit <host>,web1 --tags <role>\ntools/<x> now")
        self.passes()

    def test_after_a_pipe_or_semicolon(self):
        self.run_line("echo x | tools/gone; true")
        self.fails('commands docs/run.md: "Setup by hand": tools/gone: no such file')

    def test_not_on_stale_records_or_no_header(self):
        self.edit("docs/run.md", "status: current\nchecked: 2026-01-02\ncovers: []\n",
                  "status: stale\nwhy: moved\n")
        self.edit("docs/run.md", "```sh host=web1", "```sh host=web9")
        self.edit("docs/run.md", "```text host=none", "```text")
        self.passes()
        self.write("AGENTS.md", self.read("AGENTS.md") + "\n## By hand\n\n```sh host=nowhere\ntools/gone\n```\n")
        self.passes()

    def test_a_record_page(self):
        self.write("docs/log/2026-01-02.md", "# A note\n\n## By hand\n\n```sh host=web9\ntools/gone\n```\n")
        self.passes()

    def test_a_tag_without_a_language(self):
        self.edit("docs/run.md", "```text host=none", "```host=none")
        self.passes()

    def test_unknown_commands_key(self):
        self.write(".docsx.toml", self.read(".docsx.toml") + "toolz = []\n")
        rc, out, err = self.check("--only", "commands")
        self.assertEqual(rc, 2)
        self.assertIn("toolz", err)

    def test_no_commands_table_no_check(self):
        self.edit(".docsx.toml", COMMANDS, "")
        self.edit("docs/run.md", "```sh host=web1", "```sh host=web9")
        self.edit("docs/run.md", "```text host=none", "```text")
        self.passes()

    def test_an_empty_commands_table_checks_hosts_and_by_hand_only(self):
        self.edit(".docsx.toml", COMMANDS, "\n[commands]\n")
        self.run_line("ansible-playbook gone.yml\ntools/gone")
        self.passes()
        self.edit("docs/run.md", "```text host=none", "```text")
        self.fails('commands docs/run.md: "Setup by hand": a fence with no host= in a by-hand section '
                   '(host=<place>, or host=none when it is not run)')


class ProposeTest(unittest.TestCase):
    """A git repo of three commits: the first adds everything, the second edits docs/net.md, the third is a mass
    edit (more than 20 files, docs/net.md and docs/gone.md among them)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.root = pathlib.Path(self.tmp.name) / "repo"
        files = {
            ".docsx.toml": 'needs = 3\nrecords = ["docs/log/"]\nno_header = ["AGENTS.md"]\n'
                           '[names]\nhosts = "cat inventory.json"\n',
            "inventory.json": '{"_meta": {}, "routers": {"hosts": ["r1", "r2"]}, "dns": {}}\n',
            "AGENTS.md": "# A\n\n## Where things are\n\n"
                         "- `docs/other.md`: other things, as `docs/net.md` says\n"
                         "- `docs/net.md`: the lab network (`x`): routers, DNS; more\n"
                         "- `docs/wrap.md` (one file per entry; older: `docs/x.md`): the wrapped\n"
                         "  line, cut here. And more\n"
                         "- [the long one](docs/long.md), " + "word " * 60 + "\n\n## Other\n\n"
                         "- `docs/plain.md`: not this one\n",
            "docs/net.md": NET,
            "docs/other.md": "# Other\n",
            "docs/plain.md": "Some intro\n\n# Plain\n\n<!-- a note -->\n| a | b |\n\n"
                             "**The** [plain](net.md) page: it says *what*. The rest.\n",
            "docs/wrap.md": "# Wrap\n\nText.\n",
            "docs/long.md": "# Long\n\nText.\n",
            "docs/old.md": "# Old\n\n> Kept as the record since 2025-03-04: the old setup.\n\nHow it ran.\n",
            "docs/gone.md": "# Gone\n\n**Removed;** what it was.\n",
            "docs/kept.md": "# Kept\n\nAll of it stays: nothing of it is removed. The files are the record.\n",
            "docs/has.md": "---\nsummary: Has\nstatus: current\nchecked: 2026-01-01\ncovers: []\n---\n# Has\n",
            "docs/log/a.md": "# A log entry\n",
            "roles/net/tasks/main.yml": "x\n", ".gitignore": "built/\n", "built/out.txt": "x\n",
            "roles/dns/main.yml": "x\n", "tools/netx": "x\n",
            "lib/a.py": "x\n", "lib/b.py": "x\n", "lib/c.py": "x\n",
        }
        for i in range(20):
            files[f"mass/f{i:02}.txt"] = "x\n"
        for rel, text in files.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        git(root, "init", "-q", "-b", "main")
        git(root, "add", "-A")
        git(root, "commit", "-qm", "one", date="2026-01-05")
        (root / "docs/net.md").write_text(NET + "\nA second edit.\n")
        git(root, "commit", "-qam", "two", date="2026-02-10")
        for rel in [f"mass/f{i:02}.txt" for i in range(20)] + ["docs/net.md", "docs/gone.md"]:
            p = root / rel
            p.write_text(p.read_text() + "y\n")
        git(root, "commit", "-qam", "mass", date="2026-03-15")

    def tearDown(self):
        self.tmp.cleanup()

    def propose(self, *args):
        p = subprocess.run([sys.executable, str(TOOL), "propose", *args], cwd=self.root, capture_output=True,
                           text=True)
        self.assertNotIn("Traceback", p.stderr)
        return p.returncode, p.stdout, p.stderr

    def header(self, rel, *args):
        """The header `propose --write` gives the doc, as text, and the doc read back."""
        rc, out, err = self.propose("--write", *args, rel)
        self.assertEqual(rc, 0, out + err)
        text = (self.root / rel).read_text()
        self.assertTrue(text.startswith("---\n"), text)
        d = dx.load_doc(self.root, rel)
        self.assertIsNone(d.header_error, text)
        return text[:text.index("\n---\n") + 5], d

    def test_current_page_from_the_index(self):
        text, d = self.header("docs/net.md", "--index", "AGENTS.md", "Where things are")
        self.assertEqual(text, "---\n"
                               "summary: The lab network (`x`)\n"
                               "status: current\n"
                               "checked: 2026-02-10 # proposed\n"
                               "covers:\n"
                               "  - roles/net/\n"
                               "  - tools/netx\n"
                               "  - lib/a.py\n"
                               "  - lib/b.py\n"
                               "  - lib/c.py\n"
                               "hosts: [r1, dns]\n"
                               "---\n")
        self.assertTrue((self.root / "docs/net.md").read_text().endswith(NET + "\nA second edit.\ny\n"))
        self.assertIn("\n---\n\n# Net\n", (self.root / "docs/net.md").read_text())

    def test_the_diff_without_write(self):
        before = (self.root / "docs/net.md").read_text()
        rc, out, err = self.propose("docs/net.md")
        self.assertEqual(rc, 0, err)
        self.assertEqual((self.root / "docs/net.md").read_text(), before)
        self.assertTrue(out.startswith("--- a/docs/net.md\n+++ b/docs/net.md\n@@ "), out)
        self.assertIn("+status: current\n", out)
        self.assertIn("+checked: 2026-02-10 # proposed\n", out)

    def test_first_sentence_without_an_index(self):
        text, d = self.header("docs/net.md")
        self.assertEqual(d.header["summary"], "The network: gateways, DNS and the firewall")
        self.assertIn('summary: "The network: gateways, DNS and the firewall"\n', text)

    def test_first_sentence_skips_what_is_no_prose(self):
        text, d = self.header("docs/plain.md")
        self.assertEqual(d.header["summary"], "The plain page: it says *what*")

    def test_index_line_wrapped_after_a_group(self):
        text, d = self.header("docs/wrap.md", "--index", "AGENTS.md", "Where things are")
        self.assertEqual(d.header["summary"], "The wrapped line, cut here")

    def test_index_cut_at_summary_max(self):
        text, d = self.header("docs/long.md", "--index", "AGENTS.md", "Where things are")
        s = d.header["summary"]
        self.assertLessEqual(len(s), 200)
        self.assertGreater(len(s), 180)
        self.assertTrue(s.startswith("Word word"), s)
        self.assertTrue(s.endswith("word"), s)

    def test_named_only_inside_another_item_falls_back(self):
        self.edit_index("- `docs/plain.md`: not this one\n",
                        "- `docs/other.md`: see `docs/plain.md` (the plain one)\n")
        text, d = self.header("docs/plain.md", "--index", "AGENTS.md", "Other")
        self.assertEqual(d.header["summary"], "The plain page: it says *what*")

    def edit_index(self, old, new):
        p = self.root / "AGENTS.md"
        t = p.read_text()
        self.assertIn(old, t)
        p.write_text(t.replace(old, new))

    def test_not_in_the_index_falls_back(self):
        text, d = self.header("docs/plain.md", "--index", "AGENTS.md", "Where things are")
        self.assertEqual(d.header["summary"], "The plain page: it says *what*")

    def test_record_with_a_date_in_its_line(self):
        text, d = self.header("docs/old.md")
        self.assertEqual(text, "---\nsummary: How it ran\nstatus: record\nsince: 2025-03-04\n---\n")

    def test_the_words_in_plain_prose_are_no_record(self):
        text, d = self.header("docs/kept.md")
        self.assertEqual(d.header["status"], "current")

    def test_record_dated_by_its_last_commit(self):
        text, d = self.header("docs/gone.md")
        self.assertEqual(d.header["status"], "record")
        self.assertEqual(d.header["since"], datetime.date(2026, 3, 15))

    def test_only_mass_edits_and_untracked(self):
        (self.root / "docs/new.md").write_text("# New\n\nA new page.\n")
        text, d = self.header("docs/new.md")
        self.assertEqual(d.header["checked"], datetime.date.today())
        self.assertIn("covers: []\n", text)
        self.assertNotIn("hosts", text)

    def test_left_as_they_are(self):
        before = {r: (self.root / r).read_text() for r in ("docs/has.md", "docs/log/a.md", "AGENTS.md")}
        rc, out, err = self.propose("--write", "docs/has.md", "docs/log/a.md", "AGENTS.md")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out, "")
        for r, t in before.items():
            self.assertEqual((self.root / r).read_text(), t)
        self.assertIn("docs/has.md: has a header", err)
        self.assertIn("docs/log/a.md: a record by its folder", err)
        self.assertIn("AGENTS.md: needs no header", err)

    def test_the_proposed_header_passes_the_merge_check(self):
        self.header("docs/net.md", "--index", "AGENTS.md", "Where things are")
        p = subprocess.run([sys.executable, str(TOOL), "check", "--only", "header"], cwd=self.root,
                           capture_output=True, text=True)
        self.assertNotIn("docs/net.md", p.stdout)

    def test_missing(self):
        self.assertEqual(self.propose("docs/nope.md")[0], 3)
        rc, out, err = self.propose("--index", "AGENTS.md", "No such", "docs/net.md")
        self.assertEqual(rc, 3)
        self.assertIn("No such", err)
        self.assertEqual(self.propose("--index", "nope.md", "Where things are", "docs/net.md")[0], 3)

    def test_a_bad_file_is_one_line_and_the_rest_goes_on(self):
        (self.root / "docs/bad.md").write_bytes(b"\xff\n")
        rc, out, err = self.propose("--write", "docs/bad.md", "docs/wrap.md")
        self.assertEqual(rc, 1)
        self.assertIn("docs/bad.md: bytes that are not UTF-8", err)
        self.assertTrue((self.root / "docs/wrap.md").read_text().startswith("---\n"))

    def test_no_doc_is_usage(self):
        self.assertEqual(self.propose()[0], 2)


class ScalarTest(unittest.TestCase):
    def test_plain_or_quoted(self):
        self.assertEqual(dx.yaml_scalar("The net (`x`)"), "The net (`x`)")
        for s in ("a: b", "`x` first", "ends:", "a #b", "'q", '"q', "[a", "{a", "*a", "&a", "!a", "|a", ">a",
                  "%a", "@a", "- a", "? a", "#a"):
            q = dx.yaml_scalar(s)
            self.assertTrue(q.startswith('"'), (s, q))
            d = parse(f"---\nsummary: {q}\nstatus: stale\nwhy: w\n---\n")
            self.assertEqual(d.header["summary"], s)
        self.assertEqual(dx.yaml_scalar('say "x": \\'), '"say \\"x\\": \\\\"')


class GitRepo(unittest.TestCase):
    """A git repo made in a temporary folder: `commit(date, files)` writes the files and commits them on that day."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "main")

    def tearDown(self):
        self.tmp.cleanup()

    def commit(self, date, files):
        for rel, text in files.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", f"on {date}", date=date)
        p = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=self.root, capture_output=True, text=True)
        return p.stdout.strip()

    def docsx(self, *args):
        rc, out, err = run(*args, cwd=self.root)
        self.assertNotIn("Traceback", err)
        return rc, out, err


DEC_TOML = 'needs = 6\nrecords = ["docs/log/"]\n[decisions]\nwho = ["Ann", "Bo"]\n'
DEC_ROADMAP = """---
summary: The roadmap
status: current
checked: 2026-01-02
covers: []
---

# Roadmap

## Plans

The order changed. We go on (Ann, 2026-01-02, with the coordinator: "yes,
  both") as said. Next things.

Kept (Bo, 2026-01-05: "keep it (for now)").

```
(Ann, 2026-01-09: "in a fence: not one")
```

Not ours (Cy, 2026-01-02: "no").
"""
DEC_DESIGN = """# Design

## Answers

(Ann, 2026-01-02: "yes, both")

- Ann: "maybe later", said on 2026-01-07
- A call (Ann, 2026-01-08, by mail) with no words
- Named (Ann, 2026-01-06: "call it 'the "box"' then") at last
- Only who and when (Ann, 2026-01-10), no near match
"""
DEC_LOG = """# A log entry

## Done

As agreed (Ann, 2026-01-02: "yes, both").
"""


class DecisionsTest(GitRepo):
    """The same decision in three files (added roadmap, design, log, in that order) is one entry, its places oldest
    file first; a `)` in the words, a `"` inside single quotes; fences and names not in `who` left out."""

    def setUp(self):
        super().setUp()
        self.commit("2026-01-03", {".docsx.toml": DEC_TOML, "docs/roadmap.md": DEC_ROADMAP})
        self.commit("2026-01-04", {"docs/design.md": DEC_DESIGN})
        self.commit("2026-01-05", {"docs/log/2026-01-05.md": DEC_LOG})

    def test_lines(self):
        rc, out, err = self.docsx("decisions")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [
            '2026-01-02  Ann: "yes, both"  docs/roadmap.md:12 "Plans"; docs/design.md:5 "Answers"; '
            'docs/log/2026-01-05.md:5 "Done"',
            '2026-01-05  Bo: "keep it (for now)"  docs/roadmap.md:15 "Plans"',
            '2026-01-06  Ann: "call it \'the "box"\' then"  docs/design.md:9 "Answers"',
        ])

    def test_json(self):
        rc, out, err = self.docsx("decisions", "--json")
        self.assertEqual(rc, 0, out + err)
        got = json.loads(out)
        self.assertEqual(len(got), 3)
        first = got[0]
        self.assertEqual((first["who"], first["date"], first["words"]), ("Ann", "2026-01-02", "yes, both"))
        self.assertEqual([p["path"] for p in first["places"]],
                         ["docs/roadmap.md", "docs/design.md", "docs/log/2026-01-05.md"])
        road = first["places"][0]
        self.assertEqual(road["line"], 12)
        self.assertEqual(road["heading"], "Plans")
        self.assertEqual(road["how"], "with the coordinator")
        self.assertEqual(road["sentence"],
                         'We go on (Ann, 2026-01-02, with the coordinator: "yes, both") as said.')
        self.assertIsNone(first["places"][1]["how"])

    def test_words_filter(self):
        rc, out, _ = self.docsx("decisions", "BOX")
        self.assertEqual(rc, 0)
        self.assertEqual(len(out.splitlines()), 1)
        self.assertIn("box", out)

    def test_near(self):
        rc, out, err = self.docsx("decisions", "--near")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [
            'docs/design.md:7 "Answers": - Ann: "maybe later", said on 2026-01-07',
            'docs/design.md:8 "Answers": - A call (Ann, 2026-01-08, by mail) with no words',
        ])

    def test_no_who_is_usage(self):
        (self.root / ".docsx.toml").write_text("needs = 6\n")
        rc, _, err = self.docsx("decisions")
        self.assertEqual(rc, 2)
        self.assertIn("[decisions] who", err)

    def test_bad_who(self):
        (self.root / ".docsx.toml").write_text('[decisions]\nwho = "Ann"\n')
        rc, _, err = self.docsx("decisions")
        self.assertEqual(rc, 2)
        self.assertIn("who", err)


def page(checked, covers, status="current"):
    head = f"---\nsummary: A page\nstatus: {status}\n"
    if status == "stale":
        head += "why: behind\n"
    return head + f"checked: {checked}\ncovers: [{', '.join(covers)}]\n---\n\n# A page\n"


class StaleTest(GitRepo):
    """a.md (checked 02-01): `tools/deploy` changed 03-01, listed (28 days); its `roles/web/` changed 01-20, before
    `checked`. b.md (checked 01-01): `roles/web/` changed 01-20, but b.md itself changed 01-25: not listed. e.md
    (checked 01-10): `roles/web/` 01-20, 10 days. A proposed `checked`, a stale page and a record: never listed."""

    def setUp(self):
        super().setUp()
        self.commit("2026-01-05", {
            "roles/web/main.yml": "x\n", "tools/deploy": "x\n", ".docsx.toml": 'records = ["docs/log/"]\n',
            "docs/a.md": page("2026-02-01", ["roles/web/", "tools/deploy"]),
            "docs/b.md": page("2026-01-01", ["roles/web/"]),
            "docs/e.md": page("2026-01-10", ["roles/web/"]),
            "docs/p.md": page("2026-01-01 # proposed", ["tools/deploy"]),
            "docs/s.md": page("2026-01-01", ["tools/deploy"], status="stale"),
            "docs/log/l.md": "# Log\n\ncovers: tools/deploy\n",
        })
        self.web = self.commit("2026-01-20", {"roles/web/main.yml": "y\n"})
        self.commit("2026-01-25", {"docs/b.md": page("2026-01-01", ["roles/web/"]) + "\nMore.\n"})
        self.deploy = self.commit("2026-03-01", {"tools/deploy": "y\n"})

    def test_lines(self):
        rc, out, err = self.docsx("stale")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [
            f"docs/a.md  tools/deploy  {self.deploy}  28",
            f"docs/e.md  roles/web/  {self.web}  10",
        ])

    def test_json(self):
        rc, out, _ = self.docsx("stale", "--json")
        self.assertEqual(rc, 0)
        got = json.loads(out)
        self.assertEqual(got[0], {"path": "docs/a.md", "covers": "tools/deploy", "commit": self.deploy,
                                  "date": "2026-03-01", "checked": "2026-02-01", "days": 28})
        self.assertEqual(len(got), 2)

    def test_not_git_exit_0(self):
        shutil.rmtree(self.root / ".git")
        rc, out, err = self.docsx("stale")
        self.assertEqual(rc, 0)
        self.assertEqual(out, "")
        self.assertIn("not a git repo", err)

    def test_newer_needs_still_exit_0(self):
        (self.root / ".docsx.toml").write_text("needs = 99\n")
        rc, out, err = self.docsx("stale")
        self.assertEqual((rc, out), (0, ""))
        self.assertIn("needs docsx 99", err)

    def test_bad_file_still_exit_0(self):
        (self.root / "docs/bad.md").write_bytes(b"# Bad\r\n")
        rc, out, err = self.docsx("stale")
        self.assertEqual(rc, 0)
        self.assertIn("CRLF", err)
        self.assertEqual(len(out.splitlines()), 2)


SEARCH_NET = """---
summary: Net
status: current
checked: 2026-01-01
covers: []
---

# Net

## Routers

The routers hold the firewall.

## DNS

Firewall, firewall rules for dns.

## Firewall rules

x
"""
SEARCH_FW = "---\nsummary: Fw\nstatus: stale\nwhy: behind\n---\n\n# Fw\n\n## Firewall\n\nThe rules.\n"
SEARCH_LOG = "# Log\n\n## Firewall\n\nFirewall rules, firewall rules, rules.\n"
SEARCH_README = "# Readme\n\nfirewall rules here, before any section.\n"


class SearchTest(GitRepo):
    def setUp(self):
        super().setUp()
        self.commit("2026-01-05", {".docsx.toml": 'records = ["docs/log/"]\n', "docs/net.md": SEARCH_NET,
                                   "docs/fw.md": SEARCH_FW, "docs/log/x.md": SEARCH_LOG,
                                   "README.md": SEARCH_README})

    def test_order(self):
        rc, out, err = self.docsx("search", "firewall", "RULES")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [
            'docs/net.md "Firewall rules" 18-20',
            'docs/fw.md "Firewall" 9-11',
            'docs/net.md "DNS" 14-17',
            'README.md "Readme" 1-3',
            'docs/log/x.md "Firewall" 3-5',
        ])

    def test_status_and_kind(self):
        rc, out, _ = self.docsx("search", "--status", "stale", "firewall")
        self.assertEqual(out.splitlines(), ['docs/fw.md "Firewall" 9-11'])
        rc, out, _ = self.docsx("search", "--kind", "record", "firewall")
        self.assertEqual(out.splitlines(), ['docs/log/x.md "Firewall" 3-5'])

    def test_nothing_found(self):
        rc, out, _ = self.docsx("search", "nowhere")
        self.assertEqual((rc, out), (1, ""))

    def test_no_words_is_usage(self):
        self.assertEqual(self.docsx("search")[0], 2)


OTHER_A = "---\nsummary: A\nstatus: current\nchecked: 2026-01-01\ncovers: []\n---\n\n# A\n\n## Part\n\n**Lead** in bold.\n"


class XrefsTest(CheckRepo):
    """References into another repo (`<repo>:<path>` "Heading"), checked against `[xrefs] repos` by the nightly."""

    def setUp(self):
        super().setUp()
        other = pathlib.Path(self.tmp.name) / "other"
        (other / "docs").mkdir(parents=True)
        (other / "docs" / "a.md").write_text(OTHER_A)
        with open(self.root / ".docsx.toml", "a") as f:
            f.write('\n[xrefs]\nrepos = { other = "../other", gone = "../gone" }\n')

    def xrefs(self, *args):
        return self.check("--full", "--only", "xrefs", *args)

    def test_good_references_pass(self):
        self.write("docs/new.md", HEADER + 'See `other:docs/a.md` "Part", other:docs/a.md "A" > "Part"\n'
                   'and `other:docs/a.md` "Lead".\n')
        rc, out, err = self.xrefs()
        self.assertEqual((rc, out, err), (0, "docsx check: ok (0 known)\n", ""))

    def test_missing_heading_and_file(self):
        self.write("docs/new.md", HEADER + 'See `other:docs/a.md` "Nope" and `other:docs/b.md` "Part" and\n'
                   'other:docs/a.md "Nope" > "Part".\n')
        rc, out, err = self.xrefs()
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(out.splitlines(), [
            'xrefs docs/new.md: other:docs/a.md "Nope"',
            'xrefs docs/new.md: other:docs/a.md "Nope" > "Part"',
            'xrefs docs/new.md: other:docs/b.md "Part": no such file',
            "docsx check: failed: 3 new (0 known)",
        ])

    def test_repo_not_there_skipped_and_said_once(self):
        self.write("docs/new.md", HEADER + 'See `gone:docs/a.md` "X", `gone:docs/b.md` "Y" and `zed:docs/a.md` "Z".\n')
        rc, out, err = self.xrefs()
        self.assertEqual((rc, out), (0, "docsx check: ok (0 known)\n"), err)
        self.assertEqual(err.splitlines(), [
            "docsx: xrefs: gone: no clone at ../gone: 2 references skipped",
            "docsx: xrefs: zed: not in [xrefs] repos: 1 reference skipped",
        ])

    def test_not_a_reference(self):
        self.write("docs/new.md", HEADER + 'A url https://example.org/a.md "B", code `x:a.md "B"`, and\n'
                   '```\nother:docs/a.md "Nope"\n```\n')
        self.assertEqual(self.xrefs()[0], 0)

    def test_records_skipped(self):
        self.write("docs/log/2026-01-02.md", '# Then\n\n`other:docs/a.md` "Nope"\n')
        self.assertEqual(self.xrefs()[0], 0)

    def test_leaving_the_other_repo(self):
        self.write("docs/new.md", HEADER + 'See `other:../repo/docs/web.md` "Proxies".\n')
        rc, out, err = self.xrefs()
        self.assertEqual(out.splitlines()[0], 'xrefs docs/new.md: other:../repo/docs/web.md "Proxies": no such file')

    def test_plain_check_does_not_run_it(self):
        self.write("docs/new.md", HEADER + 'See `other:docs/a.md` "Nope".\n')
        rc, out, err = self.check("--only", "header,links,refs,xrefs")
        self.assertEqual((rc, out), (0, LAST_OK + "\n"), err)

    def test_bad_table(self):
        self.edit(".docsx.toml", 'repos = { other = "../other", gone = "../gone" }', 'repos = ["../other"]')
        rc, out, err = self.xrefs()
        self.assertEqual(rc, 2)
        self.assertIn("[xrefs] repos", err)


class _Handler(http.server.BaseHTTPRequestHandler):
    """/ok 200, /gone 404, /went 410, /broken 500, /nohead 405 to HEAD and 200 to GET, /getgone 405 then 404."""
    seen = []
    CODES = {"/ok": (200, 200), "/gone": (404, 404), "/went": (410, 410), "/broken": (500, 500),
             "/nohead": (405, 200), "/getgone": (405, 404), "/headgone": (404, 200)}

    def _answer(self, i):
        path = self.path.split("?")[0]
        _Handler.seen.append((self.command, path))
        code = self.CODES.get(path, (404, 404))[i]
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_HEAD(self):
        self._answer(0)

    def do_GET(self):
        self._answer(1)

    def log_message(self, *a):
        pass


class WebTest(CheckRepo):
    """Links to the outside, asked of a local server: a 404 or 410 is a warning, anything else nothing."""

    def setUp(self):
        super().setUp()
        _Handler.seen = []
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        # no known failure: the nightly's --full would otherwise fail on it
        self.edit("docs/web.md", ' One that went: `docs/old.md` "Renamed".', "")
        self.write(".docsx-known", "")

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def page(self, rel, body, status="current"):
        self.write(rel, HEADER.replace("status: current", f"status: {status}") + body)

    def nightly(self):
        """`check --nightly` after `gen` (a page added changes the generated block; GenTest checks that)."""
        self.assertEqual(run("gen", cwd=self.root)[0], 0)
        return self.check("--nightly")

    def test_warnings_apart_exit_0(self):
        b = self.base
        self.page("docs/new.md", f"[a]({b}/ok), [b]({b}/gone#x), <{b}/went>, bare {b}/broken.\n"
                  f"[c]({b}/nohead) [d]({b}/getgone) [e]({b}/headgone) and again [f]({b}/gone).\n\n[r]: {b}/went\n")
        rc, out, err = self.nightly()
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [
            f"warning web docs/new.md: {b}/getgone: 404",
            f"warning web docs/new.md: {b}/gone: 404",
            f"warning web docs/new.md: {b}/went: 410",
            "docsx check: ok (0 known, 3 warnings)",
        ])
        heads = [p for m, p in _Handler.seen if m == "HEAD"]
        self.assertEqual(sorted(heads), sorted(set(heads)), "each link asked once")
        self.assertNotIn(("GET", "/ok"), _Handler.seen)

    def test_only_current_pages_outside_code(self):
        b = self.base
        self.page("docs/stale.md", f"[a]({b}/gone)\n", status="stale\nwhy: behind")
        self.write("docs/log/2026-01-02.md", f"# Then\n\n[a]({b}/gone)\n")
        self.page("docs/new.md", f"`{b}/gone` and\n\n```\n{b}/gone\n```\n")
        rc, out, err = self.nightly()
        self.assertEqual((rc, out), (0, "docsx check: ok (0 known)\n"), err)
        self.assertEqual(_Handler.seen, [])

    def test_skip(self):
        self.edit(".docsx.toml", '"*.example.org"]', '"*.example.org", "127.0.0.*"]')
        self.page("docs/new.md", f"[a]({self.base}/gone)\n")
        rc, out, err = self.nightly()
        self.assertEqual((rc, out), (0, "docsx check: ok (0 known)\n"), err)
        self.assertEqual(_Handler.seen, [])

    def test_skip_a_path(self):
        self.edit(".docsx.toml", '"*.example.org"]', '"*.example.org", "127.0.0.1/private/*"]')
        self.page("docs/new.md", f"[a]({self.base}/private/x) [b]({self.base}/gone)\n")
        rc, out, err = self.nightly()
        self.assertEqual(out.splitlines()[0], f"warning web docs/new.md: {self.base}/gone: 404")
        self.assertEqual([p for _, p in _Handler.seen], ["/gone", "/gone"])

    def test_a_failure_still_fails(self):
        self.page("docs/new.md", f"[a]({self.base}/gone) [b](nowhere.md)\n")
        rc, out, err = self.nightly()
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(out.splitlines()[0], "links docs/new.md: nowhere.md: no such file")
        self.assertEqual(out.splitlines()[-2:], [f"warning web docs/new.md: {self.base}/gone: 404",
                                                "docsx check: failed: 1 new (0 known, 1 warning)"])

    def test_nightly_is_every_check(self):
        rc, out, err = self.check("--nightly", "--only", "links")
        self.assertEqual(rc, 2)
        rc, out, err = self.check("--nightly", "--list")
        self.assertEqual([ln.split()[0] for ln in out.splitlines()], list(dx.CHECKS))

    def test_warnings_never_known(self):
        self.page("docs/new.md", f"[a]({self.base}/gone)\n")
        rc, out, err = self.check("--full", "--write-known")
        self.assertEqual(rc, 0, out + err)
        self.assertNotIn("web", self.read(".docsx-known"))

    def test_bad_skip(self):
        self.edit(".docsx.toml", 'skip = ["example.org", "*.example.org"]', 'skip = "example.org"')
        self.assertEqual(self.check("--nightly")[0], 2)


class WebPartsTest(unittest.TestCase):
    def test_http_links(self):
        d = parse(HEADER + "[a](https://a.org/x) <http://b.org/y> bare https://c.org/z. and (https://d.org/w),\n"
                  "`https://e.org/` [f](mailto:x@y.org) [g](other.md)\n\n[h]: https://h.org/\n")
        self.assertEqual(dx.http_links(d), ["http://b.org/y", "https://a.org/x", "https://c.org/z",
                                            "https://d.org/w", "https://h.org/"])

    def test_at_most_eight_at_once(self):
        lock = threading.Lock()
        now = [0, 0]

        def fetch(url):
            with lock:
                now[0] += 1
                now[1] = max(now[1], now[0])
            time.sleep(0.05)
            with lock:
                now[0] -= 1
            return 200

        got = dx.fetch_all([f"u{i}" for i in range(30)], fetch)
        self.assertEqual(len(got), 30)
        self.assertEqual(now[1], 8)
        self.assertEqual((dx.WEB_JOBS, dx.WEB_TIMEOUT), (8, 10))

    def test_unreachable_is_no_answer(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        self.assertIsNone(dx.web_status(f"http://127.0.0.1:{port}/x"))


SITE = HERE / "fixtures" / "docsx" / "site"


def parse_yaml(text):
    """The subset `docsx site` writes into mkdocs.yml: `# ` comments, `key: <scalar>`, `key:` with a block under it
    (a map or a list, indented more), `- <scalar>`, `- <key>: <scalar>` and `- <key>:` with a block; a scalar is
    JSON (strings double-quoted) or `true`/`false`; a key plain or JSON-quoted."""
    lines = [ln for ln in text.split("\n") if ln.strip() and not ln.lstrip().startswith("#")]

    def scalar(s):
        return {"true": True, "false": False}.get(s) if s in ("true", "false") else json.loads(s)

    def key(s):
        return json.loads(s) if s.startswith('"') else s

    def split(s):
        if s.startswith('"'):
            k, rest = json.JSONDecoder().raw_decode(s)
            assert rest < len(s) and s[rest] == ":", s
            return k, s[rest + 1:].strip()
        k, _, v = s.partition(":")
        return k, v.strip()

    def block(i, indent):
        if lines[i].startswith(" " * indent + "- "):
            out = []
            while i < len(lines) and lines[i].startswith(" " * indent + "- "):
                item = lines[i][indent + 2:]
                if item.startswith('"') and json.JSONDecoder().raw_decode(item)[1] == len(item):
                    out.append(json.loads(item))
                    i += 1
                    continue
                k, v = split(item)
                if v:
                    out.append({key(k) if not k.startswith('"') else k: scalar(v)})
                    i += 1
                else:
                    sub_indent = len(lines[i + 1]) - len(lines[i + 1].lstrip())
                    assert sub_indent > indent, lines[i + 1]
                    val, i = block(i + 1, sub_indent)
                    out.append({k: val})
            return out, i
        out = {}
        while i < len(lines) and len(lines[i]) - len(lines[i].lstrip()) == indent:
            k, v = split(lines[i][indent:])
            if v:
                out[key(k) if not isinstance(k, str) or not k.startswith('"') else k] = scalar(v)
                i += 1
            else:
                sub_indent = len(lines[i + 1]) - len(lines[i + 1].lstrip())
                assert sub_indent > indent, lines[i + 1]
                out[k], i = block(i + 1, sub_indent)
        return out, i

    val, end = block(0, 0)
    assert end == len(lines), lines[end:]
    return val


def tree(root):
    """{path: bytes} of every file under root."""
    root = pathlib.Path(root)
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


UNPLACED = [
    "one/README.md: docs/nope.md: no such file",
    "two/README.md: src/main.c: not on the site, and two has no url in site.toml",
    "docsx site: 2 links not placed, left as text; built 13 pages from 2 repos",
]


class SiteTest(unittest.TestCase):
    """`docsx site --no-fetch` over the two fixture repos copied into a temporary folder: `one` with a
    `.docsx.toml` (its docs, records, skip, `[site] add`, decisions) and headers of each status, `two` with neither;
    the clones' folders are named apart from the repos, so a link between them is rewritten; both have
    `docs/log.md` (Review Focus 6)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        shutil.copytree(SITE, self.base / "site")
        self.out = self.base / "out"

    def tearDown(self):
        self.tmp.cleanup()

    def site(self, *extra, config=None):
        rc, out, err = run("site", "--config", str(config or self.base / "site" / "site.toml"), "--out",
                           str(self.out), *(extra or ("--no-fetch",)), cwd=self.base)
        self.assertNotIn("Traceback", err)
        return rc, out, err

    def page(self, rel):
        return (self.out / "src" / rel).read_text()

    def test_the_tree(self):
        rc, out, err = self.site()
        self.assertEqual((rc, out.splitlines()), (1, UNPLACED), err)
        self.assertEqual(sorted(tree(self.out / "src")), [
            "decisions.md", "index.md", "llms.txt",
            "one/AGENTS.md", "one/docs/install.md", "one/docs/log.md",
            "one/docs/log/2025-12-30-a.md", "one/docs/log/2026-01-05-b.md", "one/docs/old.md",
            "one/docs/proposed.md", "one/docs/web.md", "one/index.md", "one/llms.txt", "one/roles/web/README.md",
            "two/docs/log.md", "two/docs/notes.md", "two/index.md", "two/llms.txt",
        ])
        self.assertTrue((self.out / "mkdocs.yml").is_file())
        self.assertFalse((self.out / "worktrees").exists())  # --no-fetch reads the clone as it is

    def test_same_path_in_both_repos(self):
        self.site()
        self.assertIn("# The old log", self.page("one/docs/log.md"))
        self.assertIn("# Two's log", self.page("two/docs/log.md"))

    def test_links_rewritten(self):
        self.site()
        self.assertEqual(self.page("one/index.md").split("\n## Pages\n")[0], """---
tags:
  - "current"
---

# One

*current, checked 2026-01-02*

See [the web page](docs/web.md#ports), [two's notes](../two/docs/notes.md), [the tool](https://git.example.org/one/blob/main/tools/deploy),
[the roles](https://git.example.org/one/tree/main/roles), gone and `[code](docs/web.md)`.
""")
        self.assertEqual(self.page("two/index.md").split("\n## Pages\n")[0], """# Two

See [notes](docs/notes.md), code and [one's web](../one/docs/web.md).
""")

    def test_page_with_fences_image_definition(self):
        self.site()
        self.assertEqual(self.page("one/docs/web.md"), """---
tags:
  - "web1"
  - "current"
---

# Web

*current, checked 2026-01-02*

The proxies (Ann, 2026-01-02: "yes, two") stand in front.

## Ports

```sh title="on web1"
tools/deploy --port 80   # see [x](docs/nope.md)
```

```sh
echo hi
```

![the rack](https://git.example.org/one/raw/main/docs/rack.png) and [a page of two](../../two/index.md) and [back](../index.md#one).

[def]: https://git.example.org/one/blob/main/tools/deploy
""")

    def test_stale_record_proposed(self):
        self.site()
        self.assertEqual(self.page("one/docs/old.md"),
                         '---\ntags:\n  - "stale"\n---\n\n# Old\n\n!!! warning "STALE"\n    the ports moved\n\n'
                         'Text.\n')
        self.assertEqual(self.page("one/docs/install.md"),
                         '---\ntags:\n  - "record"\n---\n\n# Install\n\n!!! note "record since 2025-12-31"\n\n'
                         'Kept as it was.\n')
        self.assertIn("\n*current, checked 2026-01-03 (proposed)*\n", self.page("one/docs/proposed.md"))

    def test_no_header_and_no_config_left_as_is(self):
        self.site()
        for rel in ("one/AGENTS.md", "one/roles/web/README.md", "one/docs/log/2026-01-05-b.md",
                    "two/docs/notes.md", "two/docs/log.md"):
            src = rel.replace("one/", "one-clone/", 1).replace("two/", "two-clone/", 1)
            self.assertEqual(self.page(rel), (self.base / "site" / src).read_text(), rel)

    def test_record_link_rewritten(self):
        self.site()
        self.assertEqual(self.page("one/docs/log/2025-12-30-a.md"), "# Then\n\nSee [web](../web.md).\n")

    def test_link_not_gathered_without_url_reported(self):
        rc, out, _ = self.site()
        self.assertIn("two/README.md: src/main.c: not on the site, and two has no url in site.toml", out)
        self.assertIn("See [notes](docs/notes.md), code and", self.page("two/index.md"))

    def test_all_placed_exit_0(self):
        for rel, old, new in (("one-clone/README.md", "[gone](docs/nope.md)", "gone"),
                              ("two-clone/README.md", "[code](src/main.c)", "code")):
            p = self.base / "site" / rel
            p.write_text(p.read_text().replace(old, new))
        rc, out, err = self.site()
        self.assertEqual((rc, out, err), (0, "docsx site: built 13 pages from 2 repos\n", ""))

    def test_mkdocs_yml(self):
        self.site()
        text = (self.out / "mkdocs.yml").read_text()
        got = parse_yaml(text)
        self.assertEqual(got, {
            "site_name": "Example docs",
            "site_url": "https://docs.example.org",
            "docs_dir": "src",
            "strict": True,
            "theme": {"name": "material"},
            "markdown_extensions": ["admonition", "attr_list", "pymdownx.highlight", "pymdownx.superfences"],
            "nav": [
                {"Home": "index.md"},
                {"Repo one": [
                    "one/index.md", "one/AGENTS.md", "one/docs/install.md", "one/docs/old.md",
                    "one/docs/proposed.md", "one/docs/web.md", "one/roles/web/README.md",
                    {"Records": [
                        {"2026": [{"2026-01": ["one/docs/log/2026-01-05-b.md"]}]},
                        {"2025": [{"2025-12": ["one/docs/log/2025-12-30-a.md"]}]},
                        {"docs": ["one/docs/log.md"]},
                    ]},
                ]},
                {"two": ["two/index.md", "two/docs/log.md", "two/docs/notes.md"]},
                {"Decisions": "decisions.md"},
            ],
        })

    def test_nav_records_by_month_newest_first(self):
        for name in ("2026-01-01-c.md", "2026-01-09-d.md", "2025-11-02-e.md"):
            (self.base / "site" / "one-clone" / "docs" / "log" / name).write_text("# E\n")
        self.site()
        nav = parse_yaml((self.out / "mkdocs.yml").read_text())["nav"][1]["Repo one"][-1]["Records"]
        self.assertEqual(nav, [
            {"2026": [{"2026-01": ["one/docs/log/2026-01-09-d.md", "one/docs/log/2026-01-05-b.md",
                                   "one/docs/log/2026-01-01-c.md"]}]},
            {"2025": [{"2025-12": ["one/docs/log/2025-12-30-a.md"]},
                      {"2025-11": ["one/docs/log/2025-11-02-e.md"]}]},
            {"docs": ["one/docs/log.md"]},
        ])

    def test_index_pages(self):
        self.site()
        self.assertEqual(self.page("index.md"), "# Example docs\n\n- [Repo one](one/index.md)\n- [two](two/index.md)\n"
                         "- [Decisions](decisions.md)\n")
        one = self.page("one/index.md")
        self.assertTrue(one.startswith('---\ntags:\n  - "current"\n---\n\n# One\n'), one)
        self.assertEqual(one.split("\n## Pages\n")[1], """
| path | status | checked | summary |
|---|---|---|---|
| [docs/install.md](docs/install.md) | record |  | How it was installed |
| [docs/old.md](docs/old.md) | stale |  | An old page |
| [docs/proposed.md](docs/proposed.md) | current | 2026-01-03 | A page nobody held yet |
| [docs/web.md](docs/web.md) | current | 2026-01-02 | The web tier: proxies |

### Other pages

- [Agents](AGENTS.md)
- [Role web](roles/web/README.md)
""")
        self.assertEqual(self.page("two/index.md"), "# Two\n\nSee [notes](docs/notes.md), code and [one's web]"
                         "(../one/docs/web.md).\n\n## Pages\n\n- [Two's log](docs/log.md)\n- [Notes](docs/notes.md)\n")

    def test_index_without_readme(self):
        (self.base / "site" / "two-clone" / "README.md").unlink()
        self.site()
        self.assertEqual(self.page("two/index.md"), "# two\n\n- [Two's log](docs/log.md)\n- [Notes](docs/notes.md)\n")
        nav = parse_yaml((self.out / "mkdocs.yml").read_text())["nav"][2]
        self.assertEqual(nav, {"two": ["two/index.md", "two/docs/log.md", "two/docs/notes.md"]})

    def test_decisions_page(self):
        self.site()
        self.assertEqual(self.page("decisions.md"), """# Decisions

The owner's decisions as the docs write them, `(<Name>, <date>[, <how>]: "<words>")`, newest first, each with \
the places it stands in.

- **2026-01-02** Ann: "yes, two": [one/docs/web.md](one/docs/web.md) "Web"
""")

    def test_decision_words_lose_their_links(self):
        p = self.base / "site" / "one-clone" / "docs" / "old.md"
        p.write_text(p.read_text() + '\nThen (Ann, 2026-01-04: "as [the page](web.md) says").\n')
        self.site()
        self.assertIn('- **2026-01-04** Ann: "as the page says": [one/docs/old.md](one/docs/old.md) "Old"\n',
                      self.page("decisions.md"))

    def test_llms_txt_byte_for_byte(self):
        self.site()
        self.assertEqual((self.out / "src" / "llms.txt").read_bytes(), b"""# Example docs

- [one/AGENTS.md](one/AGENTS.md): Agents
- [one/README.md](one/index.md): Repo one's front page
- [one/docs/install.md](one/docs/install.md): How it was installed
- [one/docs/old.md](one/docs/old.md): An old page
- [one/docs/proposed.md](one/docs/proposed.md): A page nobody held yet
- [one/docs/web.md](one/docs/web.md): The web tier: proxies
- [one/roles/web/README.md](one/roles/web/README.md): Role web
- [one/docs/log.md](one/docs/log.md): The old log
- [one/docs/log/2025-12-30-a.md](one/docs/log/2025-12-30-a.md): Then
- [one/docs/log/2026-01-05-b.md](one/docs/log/2026-01-05-b.md): Later
- [two/README.md](two/index.md): Two
- [two/docs/log.md](two/docs/log.md): Two's log
- [two/docs/notes.md](two/docs/notes.md): Notes
""")
        self.assertEqual((self.out / "src" / "two" / "llms.txt").read_bytes(),
                         b"# two\n\n- [README.md](index.md): Two\n- [docs/log.md](docs/log.md): Two's log\n"
                         b"- [docs/notes.md](docs/notes.md): Notes\n")

    def test_markdown_copies(self):
        self.site()
        md = tree(self.out / "md")
        src = {k: v for k, v in tree(self.out / "src").items() if k.endswith(".md")}
        self.assertEqual(md, src)

    def test_twice_the_same_tree(self):
        self.site()
        first = tree(self.out)
        (self.base / "site" / "one-clone" / "docs" / "proposed.md").unlink()
        self.site()
        self.assertNotIn("src/one/docs/proposed.md", tree(self.out))
        (self.base / "site" / "one-clone" / "docs" / "proposed.md").write_text(
            (SITE / "one-clone" / "docs" / "proposed.md").read_text())
        self.site()
        self.assertEqual(tree(self.out), first)

    def test_bad_site_toml(self):
        cases = (('name = "x"\n', "no [[repo]]"),
                 ('name = "x"\n[[repo]]\nname = "a/b"\nclone = "c"\n', "name"),
                 ('name = "x"\n[[repo]]\nname = "a"\n', "clone"),
                 ('name = "x"\nbogus = 1\n[[repo]]\nname = "a"\nclone = "c"\n', "bogus"),
                 ('name = "x"\n[[repo]]\nname = "a"\nclone = "one-clone"\n[[repo]]\nname = "a"\nclone = "c"\n',
                  "twice"))
        for text, word in cases:
            cfg = self.base / "site" / "bad.toml"
            cfg.write_text(text)
            rc, out, err = self.site(config=cfg)
            self.assertEqual(rc, 2, (text, out, err))
            self.assertIn(word, err)

    def test_clone_not_there(self):
        cfg = self.base / "site" / "gone.toml"
        cfg.write_text('name = "x"\n[[repo]]\nname = "a"\nclone = "nowhere"\n')
        rc, out, err = self.site(config=cfg)
        self.assertEqual(rc, 3, err)
        self.assertIn("nowhere", err)


class SiteGitTest(unittest.TestCase):
    """Gather from git: the clone fetched, `origin/<branch>` checked out into `<out>/worktrees/<name>` (an old one
    removed first); what is only in the clone's checkout is not on the site."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.up = self.base / "up"
        self.up.mkdir()
        git(self.up, "init", "-q", "-b", "main")
        (self.up / "docs").mkdir()
        (self.up / "docs" / "a.md").write_text("# A\n\nSee [code](../x.c).\n")
        (self.up / "x.c").write_text("int x;\n")
        git(self.up, "add", "-A")
        git(self.up, "commit", "-qm", "one", date="2026-01-02")
        git(self.base, "clone", "-q", str(self.up), "clone")
        (self.base / "site.toml").write_text('name = "S"\n[[repo]]\nname = "r"\nclone = "clone"\n'
                                             'url = "https://git.example.org/r"\n')
        self.out = self.base / "out"

    def tearDown(self):
        self.tmp.cleanup()

    def site(self):
        rc, out, err = run("site", "--config", str(self.base / "site.toml"), "--out", str(self.out), cwd=self.base)
        self.assertNotIn("Traceback", err)
        return rc, out, err

    def test_fetch_and_worktree(self):
        (self.up / "docs" / "b.md").write_text("# B\n")
        git(self.up, "add", "-A")
        git(self.up, "commit", "-qm", "two", date="2026-01-03")
        (self.base / "clone" / "docs" / "local.md").write_text("# Only here\n")
        rc, out, err = self.site()
        self.assertEqual((rc, out), (0, "docsx site: built 2 pages from 1 repo\n"), err)
        self.assertEqual(sorted(tree(self.out / "src")), ["decisions.md", "index.md", "llms.txt", "r/docs/a.md",
                                                          "r/docs/b.md", "r/index.md", "r/llms.txt"])
        self.assertIn("(https://git.example.org/r/blob/main/x.c)", (self.out / "src/r/docs/a.md").read_text())
        self.assertTrue((self.out / "worktrees" / "r" / "docs" / "b.md").is_file())
        first = tree(self.out / "src")
        rc, out, err = self.site()  # the worktree is made again
        self.assertEqual(rc, 0, err)
        self.assertEqual(tree(self.out / "src"), first)
        p = subprocess.run(["git", "worktree", "list"], cwd=self.base / "clone", capture_output=True, text=True)
        self.assertEqual(len(p.stdout.splitlines()), 2, p.stdout)

    def test_fetch_fails(self):
        shutil.rmtree(self.up)
        rc, out, err = self.site()
        self.assertEqual(rc, 2, out + err)
        self.assertIn("r: git fetch", err)


if __name__ == "__main__":
    unittest.main()
