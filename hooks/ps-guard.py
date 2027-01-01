#!/usr/bin/env python3
"""ps-guard.py: refuses a tool call that holds PowerShell defining a function named after a built-in alias.

Why: PowerShell looks a name up as an alias before it looks for a function. `function rd($p) {...}`, meant to read a
file, is never called: `rd x` runs Remove-Item and deletes it. Any alias is refused, a harmless one too: the function
never runs, and the script goes on with something else's output.

Usage: run by hooks/ps-guard with a PreToolUse hook's JSON on stdin; prints the refusal's JSON, or nothing.
Exit codes: 0; anything unexpected is an exception, which the launcher drops: the call passes.

How it knows PowerShell (an unclear case passes; docs/ps-guard.md has the list):
- a file by its name: .ps1, .psm1, .psd1, also with a template's ending (.ps1.j2); a .sh file is read as a command;
- a heredoc by the file it is written to, else by the program that gets it, else (a helper of one's own) by its
  text: a cmdlet or a `$name =` line;
- a quoted string of a command that also runs powershell or pwsh with a flag, encodes for it (iconv
  UTF-16LE) or writes a .ps1.
"""
import json
import re
import sys

# Get-Alias of Windows PowerShell 5.1.26100 (Windows 11) and PowerShell 7.7.0 (Linux), their built-in modules
# imported, without profiles, read 2027-01-01; PowerShell 7's Windows-only ones (its InitialSessionState.cs) are all
# among them. Left out: Get-PSResource, an alias that is a Verb-Noun name itself.
ALIASES = dict(pair.split("=", 1) for pair in """
%=ForEach-Object ?=Where-Object ac=Add-Content algm=Add-LocalGroupMember asnp=Add-PSSnapIn cat=Get-Content
cd=Set-Location cfs=ConvertFrom-String chdir=Set-Location clc=Clear-Content clear=Clear-Host clhy=Clear-History
cli=Clear-Item clp=Clear-ItemProperty cls=Clear-Host clv=Clear-Variable cmres=Compress-PSResource
cnsn=Connect-PSSession compare=Compare-Object copy=Copy-Item cp=Copy-Item cpi=Copy-Item cpp=Copy-ItemProperty
curl=Invoke-WebRequest cvpa=Convert-Path dbp=Disable-PSBreakpoint del=Remove-Item diff=Compare-Object
dir=Get-ChildItem dlu=Disable-LocalUser dnsn=Disconnect-PSSession ebp=Enable-PSBreakpoint echo=Write-Output
elu=Enable-LocalUser epal=Export-Alias epcsv=Export-Csv epsn=Export-PSSession erase=Remove-Item
etsn=Enter-PSSession exsn=Exit-PSSession fc=Format-Custom fdres=Find-PSResource fhx=Format-Hex fl=Format-List
foreach=ForEach-Object ft=Format-Table fw=Format-Wide gal=Get-Alias gbp=Get-PSBreakpoint gc=Get-Content
gcb=Get-Clipboard gci=Get-ChildItem gcm=Get-Command gcs=Get-PSCallStack gdr=Get-PSDrive gerr=Get-Error
ghy=Get-History gi=Get-Item gin=Get-ComputerInfo gjb=Get-Job gl=Get-Location glg=Get-LocalGroup
glgm=Get-LocalGroupMember glu=Get-LocalUser gm=Get-Member gmo=Get-Module gp=Get-ItemProperty gps=Get-Process
gpv=Get-ItemPropertyValue gres=Get-InstalledPSResource group=Group-Object gsn=Get-PSSession gsnp=Get-PSSnapIn
gsv=Get-Service gtz=Get-TimeZone gu=Get-Unique gv=Get-Variable gwmi=Get-WmiObject h=Get-History
history=Get-History icm=Invoke-Command iex=Invoke-Expression ihy=Invoke-History ii=Invoke-Item ipal=Import-Alias
ipcsv=Import-Csv ipmo=Import-Module ipsn=Import-PSSession irm=Invoke-RestMethod ise=powershell_ise.exe
isres=Install-PSResource iwmi=Invoke-WMIMethod iwr=Invoke-WebRequest kill=Stop-Process lp=Out-Printer
ls=Get-ChildItem man=help md=mkdir measure=Measure-Object mi=Move-Item mount=New-PSDrive move=Move-Item
mp=Move-ItemProperty mv=Move-Item nal=New-Alias ndr=New-PSDrive ni=New-Item nlg=New-LocalGroup nlu=New-LocalUser
nmo=New-Module npssc=New-PSSessionConfigurationFile nsn=New-PSSession nv=New-Variable ogv=Out-GridView
oh=Out-Host pbres=Publish-PSResource popd=Pop-Location ps=Get-Process pushd=Push-Location pwd=Get-Location
r=Invoke-History rbp=Remove-PSBreakpoint rcjb=Receive-Job rcsn=Receive-PSSession rd=Remove-Item
rdr=Remove-PSDrive ren=Rename-Item ri=Remove-Item rjb=Remove-Job rlg=Remove-LocalGroup
rlgm=Remove-LocalGroupMember rlu=Remove-LocalUser rm=Remove-Item rmdir=Remove-Item rmo=Remove-Module
rni=Rename-Item rnlg=Rename-LocalGroup rnlu=Rename-LocalUser rnp=Rename-ItemProperty rp=Remove-ItemProperty
rsn=Remove-PSSession rsnp=Remove-PSSnapin rujb=Resume-Job rv=Remove-Variable rvpa=Resolve-Path
rwmi=Remove-WMIObject sajb=Start-Job sal=Set-Alias saps=Start-Process sasv=Start-Service sbp=Set-PSBreakpoint
sc=Set-Content scb=Set-Clipboard select=Select-Object set=Set-Variable shcm=Show-Command si=Set-Item
sl=Set-Location sleep=Start-Sleep slg=Set-LocalGroup sls=Select-String slu=Set-LocalUser sort=Sort-Object
sp=Set-ItemProperty spjb=Stop-Job spps=Stop-Process spsv=Stop-Service start=Start-Process stz=Set-TimeZone
sujb=Suspend-Job sv=Set-Variable svres=Save-PSResource swmi=Set-WMIInstance tee=Tee-Object trcm=Trace-Command
type=Get-Content udres=Update-PSResource usres=Uninstall-PSResource wget=Invoke-WebRequest where=Where-Object
wjb=Wait-Job write=Write-Output
""".split())

NAME = r"(?:\w+:)?([\w?%]+)"
# A definition where a statement can start, its name followed by a body or by parameters as PowerShell writes them
DEFINES = r"(?im)(?:^|[;{}(&|QUOTES])[ \t]*(?:function|filter)[ \t]+" + NAME + r"\s*(?:\{|\(\s*(?:\\*\$|\[|\)))"
IN_FILE, IN_QUOTES = re.compile(DEFINES.replace("QUOTES", "")), re.compile(DEFINES.replace("QUOTES", "'\""))
BY_DRIVE = re.compile(r"(?i)\b(?:Set-Item|New-Item|Set-Content|si|ni|sc)\b[^\n;|]{0,200}?\bfunction:[\\/]?" + NAME
                      + r"(?![\w-])|\$\{?function:" + NAME + r"\}?\s*=(?!=)")
LOOKS_LIKE_PS = re.compile(r"\b(?:Get|Set|New|Remove|Write|Select|Where|ForEach|Start|Stop|Invoke|Out|Import|Test"
                           r"|Join|Add|Convert\w*)-[A-Z][A-Za-z]+\b|(?m:^)[ \t]*\\?\$\w+[ \t]*=")
RUNS_PS = re.compile(r"(?i)\b(?:pwsh|powershell)(?:\.exe)?\b[^\n]*?\s-(?:c|command|e|ec|enc|encodedcommand)\b"
                     r"|\biconv\b[^\n|]*utf-?16le|>[ \t]*[^\s|;&<>()]+\.ps(?:1|m1|d1)\b")
PS_WORD = re.compile(r"(?i)\b(?:pwsh|powershell)\b")
OTHER_PROGRAM = re.compile(r"\b(?:python[\d.]*|node|deno|bun|tsx|perl|ruby|php|psql|awk|jq|git|gh)\b")
SHELL = re.compile(r"\b(?:ba|da|z)?sh\b(?!-)")
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?[ \t]*\\?(['\"]?)([A-Za-z_][\w-]*)\1")
WRITTEN_TO = re.compile(r"\btee[ \t]+(?:-a[ \t]+)?([^\s|;&<>()]+)|(?<![\d&>])>>?[ \t]*(?!/dev/)([^\s|;&<>()]+)")
SHELL_TOKEN = re.compile(r"""(?s)'[^']*(?:'|\Z)|"(?:\\.|[^"\\])*+(?:"|\Z)|\\.|(?<!\S)\#[^\n]*|[\n;|&()]|[^\s'"\\;|&()]+""")
# Commands whose quoted strings are searched for or kept as text, never run
TEXT_COMMANDS = {"grep", "egrep", "fgrep", "rg", "git", "gh", "sed", "awk"}


def kind(path):
    """What a file holds, by its name: "ps", "sh", "" (no extension) or "other"."""
    name = re.sub(r"(?i)\.(j2|in|tmpl|template|tftpl)$", "", path.strip("'\"")).replace("\\", "/").rsplit("/", 1)[-1]
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return {"ps1": "ps", "psm1": "ps", "psd1": "ps", "sh": "sh", "bash": "sh", "": ""}.get(ext, "other")


def without(text, opening, closing):
    """The text without each opening...closing block (an unclosed one stays); linear, however many are unclosed."""
    out, at = [], 0
    while (start := text.find(opening, at)) >= 0 and (end := text.find(closing, start + len(opening))) >= 0:
        out.append(text[at:start])
        at = end + len(closing)
    return "".join(out) + text[at:]


def in_powershell(text, defines=IN_FILE):
    """The aliases this PowerShell defines as functions; comments and here-strings are not code."""
    for opening, closing in (("<#", "#>"), ("@'\n", "\n'@"), ('@"\n', '\n"@')):
        text = without(text.replace("\r\n", "\n"), opening, closing)
    text = re.sub(r"(?m)^[ \t]*#.*", "", text)
    names = [m[1] for m in defines.finditer(text)] + [m[1] or m[2] for m in BY_DRIVE.finditer(text)]
    # A script that removes the alias first has the function it wants
    return [n for n in names if n.lower() in ALIASES and not re.search(
        r"(?i)(?:\balias:[\\/]?|\bRemove-Alias\b[^\n;|]*[ \t])" + re.escape(n) + r"(?![\w-])", text)]


def in_heredoc(head, tag_at, body):
    """A heredoc's: its line, where << stands in it, its body."""
    before, after = head[:tag_at], head[tag_at:]
    targets = WRITTEN_TO.findall(before)[-1:] or WRITTEN_TO.findall(after)[:1]
    holds = kind(targets[0][0] or targets[0][1]) if targets else ""
    command = re.split(r"[;|&]", before)[-1]
    if not holds and not targets:
        if OTHER_PROGRAM.search(command) and not PS_WORD.search(command):
            holds = "other"
        elif PS_WORD.search(head):
            holds = "ps"
        elif SHELL.search(command):
            holds = "sh"
    if holds == "sh":
        return in_shell(body)
    if holds == "ps" or (not holds and LOOKS_LIKE_PS.search(body)):
        return in_powershell(body)
    return []


def in_shell(text):
    """A shell command's: its heredocs', then its quoted strings' when it runs PowerShell."""
    found, outer, at = [], [], 0
    while m := HEREDOC.search(text, at):
        line_end = text.find("\n", m.end())
        if line_end < 0:
            break
        end = re.compile(r"(?m)^[ \t]*" + re.escape(m[2]) + r"[ \t]*(?:$|[^\w\s-])").search(text, line_end + 1)
        line_start = text.rfind("\n", 0, m.start()) + 1
        found += in_heredoc(text[line_start:line_end], m.start() - line_start,
                            text[line_end + 1:end.start() if end else len(text)])
        outer.append(text[at:line_end + 1])
        at = end.start() + len(end[0].rstrip()) if end else len(text)
    shell = "".join(outer) + text[at:]
    if not RUNS_PS.search(shell):
        return found
    command = ""
    for token in SHELL_TOKEN.findall(shell):
        if token[0] in "\n;|&()":
            command = ""
        elif token[0] in "'\"":
            if command not in TEXT_COMMANDS:
                inner = token[1:-1] if token[0] == "'" else re.sub(r'\\([\\"$`])', r"\1", token[1:-1])
                found += in_powershell(inner, IN_QUOTES)
        elif not command and "=" not in token and token[0] != "#":
            command = token.rsplit("/", 1)[-1]
    return found


def main():
    call = json.load(sys.stdin)
    given = call["tool_input"]
    if call["tool_name"] in ("Write", "Edit"):
        look = {"ps": in_powershell, "sh": in_shell}.get(kind(given["file_path"]))
        # An edit around a definition that is already there is not held up
        names = look(given.get("content") or given["new_string"]) if look else []
        old = {n.lower() for n in look(given.get("old_string") or "")} if names else set()
        names = [n for n in names if n.lower() not in old]
    elif call["tool_name"] == "PowerShell":
        names = in_powershell(given["command"])
    else:
        names = in_shell(given["command"])
    if names:
        name, real = names[0], ALIASES[names[0].lower()]
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason":
            f"ps-guard: a PowerShell function named `{name}`: that is the alias of {real}, and an alias wins over a "
            f"function, so `{name} ...` runs {real}. Nothing was run; give the function a full Verb-Noun name "
            "(Read-Shared) and call it by that."}}))


if __name__ == "__main__":
    main()
