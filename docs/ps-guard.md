# `ps-guard`: no PowerShell function named after an alias

A `PreToolUse` hook that refuses a tool call, before it runs, when it holds PowerShell defining a function named after
one of PowerShell's built-in aliases. Code: `hooks/ps-guard` (the launcher), `hooks/ps-guard.py` (the check);
settings: `template/ps-guard-settings.json`; tests: `tests/ps_guard_test.py`.

## Why

PowerShell looks a name up as an alias before it looks for a function. A throwaway script had `function rd($p){...}`,
meant to read a file; `rd` is the alias of `Remove-Item`, so each "read" deleted the file it named. Such a script is
sent from a heredoc and is in no repo, so no repo check sees it: only a hook on the call itself does.

## What is refused

A definition (`function rd`, `filter rd`, `function global:rd`, `Set-Item function:rd`, `New-Item -Path function:rd`,
`$function:rd = {...}`; any case) of any default alias of Windows PowerShell 5.1 or PowerShell 7, their built-in
modules' included: 182 names, in `hooks/ps-guard.py`. The harmless ones (`ls`, `h`, `where`) too: the function never
runs, and the script goes on with another command's output. A name that is an alias in one version or system only
(`sc`, `curl` in 5.1; `ls`, `sort` on Windows) is refused everywhere, as the hook can't know where a script will run.

The session reads one line: the name, the alias's real command, and the fix, a full Verb-Noun name (`Read-Shared`).

## How it knows PowerShell

| Where the text is | Read as PowerShell when |
|---|---|
| `Write`, `Edit` | the file is `.ps1`, `.psm1`, `.psd1`, or a template of one (`.ps1.j2`); a `.sh` file is read as a command |
| a heredoc | it is written to such a file; or its line names `powershell` or `pwsh`; or it goes to a helper of one's own and holds a cmdlet or a `$name =` line. One for a shell is read as a command again |
| a quoted string | the command also runs `powershell`/`pwsh` with a command flag, encodes (`iconv ... UTF-16LE`) or writes a `.ps1`; never the strings of `git`, `gh`, `grep`, `rg`, `sed`, `awk` |
| the `PowerShell` tool | always |

It passes: comments and here-strings in PowerShell, a script that removes the alias first (`Remove-Item alias:rd`), an
edit around a definition that was already there, and everything unclear.

**What it doesn't see:** a `.ps1` changed by a Python (or other) script in a heredoc; PowerShell inside YAML, JSON or a
document; a script built from pieces or already encoded; a script file already on the disk. An unclear case passes on
purpose: a repo's own check is the place for files that are kept.

## Wiring it, and switching it off

Merge `template/ps-guard-settings.json` into the settings, the launcher by its full path.

**Off at once, for every session of the host:** `touch ~/.local/state/lanex/ps-guard.off` (`$LANEX_HOME`, when set);
on again: remove that file. It is looked at on every call, before any file of this repo is read.

## What goes wrong

- **It never blocks by breaking:** the launcher and the settings' line exit 0 whatever happens, and a checker that
  fails prints nothing: the call passes. So a broken hook is silent; try it by hand:
  ```
  echo '{"tool_name":"PowerShell","tool_input":{"command":"function rd($p) { }"}}' | hooks/ps-guard
  ```
  One line of JSON with `"deny"` is right; nothing means it is broken (or `python3` is missing)
- **The input is a socket,** not a pipe: `/dev/stdin` can't be opened by name there. The first version did that, passed
  every call in a live session and worked by hand; the tests give it a socket since
- **A false refusal:** switch it off or write the text another way, and add the call to the tests' passing cases

## Measured (2027-01-01)

- False refusals: 0 in the 84,444 Bash, Monitor, Write and Edit calls of one host's past sessions; the one refused was
  the script above
- Seen: of 157 past calls with PowerShell functions, each renamed to `rd`, 105 are refused; nearly all of the others
  are Python scripts that edit a `.ps1`
- Time: 6 ms a call; 43 ms for the 2 in 100 that hold the word `function` or `filter` (100 runs each)
