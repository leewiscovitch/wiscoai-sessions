# 2027-01-01 · lane ps-guard · a hook refuses PowerShell functions named after an alias

Model: opus. Started by the coordinator on the owner's yes (2027-01-01) to "open a small lane and start an opus session to
build that check": "yes".

## Done

- `hooks/ps-guard` (bash, the launcher), `hooks/ps-guard.py` (the check), `template/ps-guard-settings.json`,
  `tests/ps_guard_test.py`, `docs/ps-guard.md`. A throwaway script's `function rd($p)`, meant to read three files, had deleted
  two of them: `rd` is `Remove-Item`, and an alias wins over a function
- The 182 names come from `Get-Alias` in Windows PowerShell 5.1 and PowerShell 7.7, their built-in modules imported
- Against 84,444 past calls: one refused, the script itself. Of 157 past calls with PowerShell functions, each renamed to
  `rd`, 105 refused; the rest are nearly all Python scripts that edit a `.ps1`

## Found

- **A hook's stdin is a socket.** `$(< /dev/stdin)` can't open one: the first version worked by hand and in its tests (a pipe)
  and passed every call in a live session. It reads with `cat` now, and the tests give a socket. A hook is not proved until a
  live session has shown it

## Proposed, not built

- A warning (never a refusal) for a PowerShell script without `$ErrorActionPreference='Stop'`: with it, that script would have
  ended at its first error, the file in use, before it deleted anything. The same hook could say it as context
- A repo check with the same name list for the `.ps1` files that are kept: it would see those a Python script edits

Checked: every `tests/*_test.sh` (19, side by side), `go vet`, the build, `go test`, `tests/go/` (10): all pass. A headless session
with the hook: `function rd` refused before it ran, a good script and bash's `function rm()` passed. Not run: a live Write, Edit,
Monitor or PowerShell tool call (the tests give their input).

Next block: nothing planned here.
