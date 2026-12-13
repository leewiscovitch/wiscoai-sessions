#!/usr/bin/env python3
"""Offline tests of bin/docsx: reading a doc (the header's subset, headings, fences), the config, and the commands
`map`, `section`, `head`, `--version`; the checks (`check`: `header`, `links`, `refs`, `gen`; the known list), and
`gen`. The fixture repos are tests/fixtures/docsx/repo/ (six small docs, one of each kind, for reading) and
tests/fixtures/docsx/check/ (every check passes, one failure known; each failing case is a copy of it in a temporary
folder with one change); files that are not clean text (CRLF, a BOM, bytes that are not UTF-8, an empty file, a symlink) are made in
a temporary folder, so the fixture stays plain text.
    python3 tests/docsx_test.py        (from the repo root; tests/docsx_test.sh runs it for ./test)"""
import datetime
import importlib.machinery
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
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
        self.assertEqual(run("--version"), (0, "2\n", ""))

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
        self.assertEqual([ln.split()[0] for ln in out.splitlines()], ["header", "links", "refs", "gen"])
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
        self.assertEqual(list(dx.CHECKS), ["header", "links", "refs", "gen"])
        f = dx.Failure("links", "docs/a.md", "x.md: no such file")
        self.assertEqual(f.line, "links docs/a.md: x.md: no such file")

    def test_old_needs(self):
        self.edit(".docsx.toml", "needs = 2", "needs = 3")
        rc, out, err = self.check()
        self.assertEqual(rc, 2)
        self.assertIn("needs docsx 3", err)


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


if __name__ == "__main__":
    unittest.main()
