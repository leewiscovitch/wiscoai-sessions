#!/usr/bin/env python3
"""Offline tests of bin/docsx: reading a doc (the header's subset, headings, fences), the config, and the commands
`map`, `section`, `head`, `--version`. The fixture repo is tests/fixtures/docsx/repo/ (six small docs, one of each
kind); files that are not clean text (CRLF, a BOM, bytes that are not UTF-8, an empty file, a symlink) are made in
a temporary folder, so the fixture stays plain text.
    python3 tests/docsx_test.py        (from the repo root; tests/docsx_test.sh runs it for ./test)"""
import datetime
import importlib.machinery
import importlib.util
import os
import pathlib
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
        self.assertEqual(run("--version"), (0, "1\n", ""))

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


if __name__ == "__main__":
    unittest.main()
