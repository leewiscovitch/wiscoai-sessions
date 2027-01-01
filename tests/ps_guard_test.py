#!/usr/bin/env python3
"""Tests hooks/ps-guard as the session program runs it: the template's own line through `sh -c`, the call's JSON on
stdin, the answer on stdout. Holds both sides: a PowerShell function named after an alias is refused however it is
carried (a .ps1 file, a heredoc, a quoted -Command), and other languages, prose and searches pass; and a broken
checker passes everything.
Usage: python3 tests/ps_guard_test.py (by tests/ps_guard_test.sh). Exit codes: 0 all pass, 1 not."""
import json
import os
import pathlib
import shutil
import socket
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "template" / "ps-guard-settings.json"

# The script that deleted files it was meant to read, as it was sent (the paths are neutral)
INCIDENT = r"""cd /tmp/t12; . ./ssm.sh
cat > srv3.ps1 <<'E'
$r='C:\Program Files (x86)\Some Server'
function rd($p){ $fs=[IO.File]::Open($p,'Open','Read','ReadWrite'); $sr=New-Object IO.StreamReader $fs; $t=$sr.ReadToEnd(); $sr.Close(); $t }
$t=(rd "$r\stat\log.csv") -split "`n"; "lines $($t.Count)"
E
ssm i-0 srv3.ps1"""


class Guard(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="ps-guard-test."))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.hooks = ROOT / "hooks"
        self.line = json.loads(TEMPLATE.read_text())["hooks"]["PreToolUse"][0]["hooks"][0]["command"]

    def call(self, tool, tool_input, raw=None):
        """The hook's answer: the refusal's reason, or None when the call passes. Always exit 0, never on stderr."""
        data = raw if raw is not None else json.dumps(
            {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input})
        env = dict(os.environ, PATH=f"{self.hooks}:{os.environ['PATH']}", LANEX_HOME=str(self.tmp))
        # A socket, as the session program gives it: /dev/stdin can't be opened on one, where a pipe would do
        ours, theirs = socket.socketpair()
        with ours, subprocess.Popen(["sh", "-c", self.line], stdin=theirs, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, env=env) as proc:
            theirs.close()
            try:
                ours.sendall(data.encode())
                ours.shutdown(socket.SHUT_WR)
            except BrokenPipeError:   # a hook that is not there reads nothing
                pass
            out, err = proc.communicate(timeout=20)
        run = subprocess.CompletedProcess(self.line, proc.returncode, out, err)
        self.assertEqual(run.returncode, 0, run.stderr)
        if not run.stdout.strip():
            return None
        out = json.loads(run.stdout)["hookSpecificOutput"]
        self.assertEqual((out["hookEventName"], out["permissionDecision"]), ("PreToolUse", "deny"))
        return out["permissionDecisionReason"]

    def refused(self, command, name="rd", real="Remove-Item"):
        reason = self.call("Bash", {"command": command})
        self.assertIsNotNone(reason, f"passed: {command}")
        self.assertIn(f"`{name}`", reason)
        self.assertIn(real, reason)
        self.assertIn("Verb-Noun", reason)
        self.assertNotIn("\n", reason)

    def passes(self, command):
        self.assertIsNone(self.call("Bash", {"command": command}), command)

    def ps1(self, text, path="C:/x/a.ps1"):
        return self.call("Write", {"file_path": path, "content": text})

    # --- refused ---
    def test_the_incident(self):
        self.refused(INCIDENT)

    def test_every_form_of_a_definition(self):
        for text in ("function rd($p){ $p }", "FUNCTION RD { 1 }", "function global:rd($p) { }", "filter rd { $_ }",
                     "function rd\n{\n}", "  function script:rd() { }", "$a=1; function rd([string]$p) { }",
                     "Set-Item function:rd { 1 }", "Set-Item -Path Function:\\global:rd -Value { 1 }",
                     "New-Item -Path function:rd -Value { 1 }", "$function:rd = { 1 }", "${function:global:rd} = { 1 }",
                     "if ($x) { function rd($p) { } }", "& { function rd { } }"):
            self.assertIn("Remove-Item", self.ps1(text) or "passed", text)

    def test_harmless_aliases_and_both_powershells(self):
        for name, real in (("ls", "Get-ChildItem"), ("curl", "Invoke-WebRequest"), ("gerr", "Get-Error"),
                           ("sc", "Set-Content"), ("h", "Get-History"), ("where", "Where-Object"),
                           ("scb", "Set-Clipboard")):
            self.assertIn(real, self.ps1(f"function {name}($p) {{ }}") or "passed", name)

    def test_heredocs(self):
        body = "\nfunction rd($p) { Get-Content $p }\nrd x\n"
        for head in ("cat > s.ps1 <<'EOF'", "tee /tmp/x.psm1 >/dev/null <<EOF", "cat <<'EOF' > s.ps1",
                     "ssh box 'powershell -NoProfile -Command -' 2>/dev/null <<'EOF' | grep -v x",
                     "timeout 50 ./winps <<'EOF'", "pwsh - <<-EOF"):
            self.refused(f"cd /tmp\n{head}{body}EOF\necho done")

    def test_a_heredoc_inside_a_shell_script(self):
        self.refused("cat > run.sh <<'OUT'\n#!/bin/sh\ncat > s.ps1 <<'IN'\nfunction rd($p) { }\nIN\nOUT")
        self.assertIsNotNone(self.call("Write", {"file_path": "/x/run.sh", "content": INCIDENT}))

    def test_an_escaped_dollar_in_an_unquoted_heredoc(self):
        self.refused("cat > s.ps1 <<E\nfunction rd(\\$p) { \\$p }\nE")

    def test_quoted_commands(self):
        for cmd in ("pwsh -NoProfile -c 'function rd($p) { $p }; rd x'",
                    "ssh box \"powershell -Command \\\"function rd(\\$p) { \\$p }; rd x\\\"\"",
                    "powershell.exe -Command '\n$a = 1\nfunction rd($p) { $p }\nrd x'",
                    "echo 'function rd($p) { $p }' | pwsh -Command -",
                    "printf '%s\\n' 'function rd($p) { $p }' > /tmp/s.ps1",
                    "enc=$(printf %s 'function rd($p) { $p }' | iconv -t UTF-16LE | base64 -w0); ssh box x $enc"):
            self.refused(cmd)

    def test_other_tools(self):
        self.assertIsNotNone(self.call("PowerShell", {"command": "function rd($p) { }"}))
        self.assertIsNotNone(self.call("Monitor", {"command": INCIDENT}))
        self.assertIsNotNone(self.call("Edit", {"file_path": "/x/a.ps1", "old_string": "$a", "new_string":
                                                "function rd($p) { }"}))

    def test_a_template_of_a_script(self):
        self.assertIsNotNone(self.ps1("function rd($p) { }", "/x/a.ps1.j2"))

    # --- passes ---
    def test_good_powershell(self):
        for text in ("function Read-Shared($p) { rd $p }", "function rd-all($p) { }", "function sortx { }",
                     "# function rd($p) was wrong\n", "<#\nfunction rd($p) { }\n#>\n", "Get-Item function:rd",
                     "$m = 'never write: function rd($p)'", "$js = @'\nfunction del(name) { }\n'@",
                     "Remove-Item alias:rd -Force\nfunction rd($p) { }", "$x | where { $_ }"):
            self.assertIsNone(self.ps1(text), text)

    def test_an_edit_around_an_old_definition(self):
        self.assertIsNone(self.call("Edit", {"file_path": "/x/a.ps1", "old_string": "function rd($p) { 1 }",
                                             "new_string": "function rd($p) { 2 }"}))

    def test_shell_functions(self):
        for cmd in ("function rm() { command rm -i \"$@\"; }\nrm x", "function rm { echo no; }",
                    "function ps() { ssh box \"powershell -Command $1\"; }; ps 'Get-Date'",
                    "function cat { pwsh -c 'Get-Content x'; }",
                    "bash -s <<'E'\nfunction kill() { $x = 1; }\nE",
                    "ssh box bash -s <<'E'\nfunction ls { pwsh -c 'Get-Item x'; }\nE"):
            self.passes(cmd)

    def test_other_languages(self):
        js = "function select(a, b) { return a; }\nfunction start() { }\n"
        for head in ("cat > a.js <<'E'", "node - <<'E'", "cat > x.ts <<'E'", "./helper <<'E'"):
            self.passes(f"{head}\n{js}E")
        self.passes("cat > a.php <<'E'\nfunction sort($a) { $x = 1; }\nE")
        for path in ("/x/a.js", "/x/a.php", "/x/a.ts", "/x/Makefile"):
            self.assertIsNone(self.ps1(js + "function sort($a) { }", path))

    def test_prose_tests_and_searches(self):
        for cmd in ("cat > docs/a.md <<'E'\nIt said:\nfunction rd($p) { Remove-Item $p }\nE",
                    "python3 - <<'E'\ns = '''\nfunction rd($p) { Get-Content $p }\n'''\nE",
                    "git commit -m 'pwsh -c: a guard\n\nfunction rd($p) { } is refused' && pwsh -c 'Get-Date'",
                    "grep -rn 'function rd($p){' tools; pwsh -c 'Get-Date'",
                    "pwsh -c 'Get-Date' # don't\ngrep 'function rd($p){' x",
                    "grep 'function rd($p) {' log > found.ps1",
                    "echo 'function rd($p) { }'", "cat x <<< 'function rd($p) { }'"):
            self.passes(cmd)
        self.assertIsNone(self.ps1("function rd($p) { }", "/x/README.md"))
        self.assertIsNone(self.ps1("x = 'function rd($p) { }'", "/x/ps_test.py"))

    # --- never in the way ---
    def test_odd_input_passes(self):
        for raw in ("", "{", "[]", "null function", '{"tool_name":"Bash","tool_input":"function"}',
                    '{"tool_name":"Bash","tool_input":{"command":["function"]}}'):
            self.assertIsNone(self.call("", {}, raw=raw), raw)

    def test_a_broken_checker_passes(self):
        self.hooks = self.tmp / "hooks"
        shutil.copytree(ROOT / "hooks", self.hooks)
        for broken in ("import sys; sys.exit(2)", "def (", None):
            target = self.hooks / "ps-guard.py"
            target.unlink() if broken is None else target.write_text(broken)
            self.passes(INCIDENT)
        (self.hooks / "ps-guard").write_text("#!/bin/bash\necho 'unclosed\nexit 2")
        self.passes(INCIDENT)
        (self.hooks / "ps-guard").unlink()
        self.passes(INCIDENT)

    def test_the_switch(self):
        self.refused(INCIDENT)
        (self.tmp / "ps-guard.off").touch()
        self.passes(INCIDENT)

    def test_large_input_is_quick(self):
        big = "cat > s.ps1 <<'E'\n" + "function Get-A($p) { $x = 'function' } # \"\n" * 20000 + "E\n"
        for cmd in (big, "echo '" + "function <<'A' ( " * 20000, "x='" + "<# function " * 20000):
            self.passes(cmd)   # call() stops at 20 s; the settings' line has 5


if __name__ == "__main__":
    unittest.main(verbosity=0)
