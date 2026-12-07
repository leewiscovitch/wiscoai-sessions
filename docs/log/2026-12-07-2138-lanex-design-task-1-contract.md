## 2026-12-07: `lanex` as a tool, Task 1: the contract's three documents

From the owner's main host, model fable, lane `lanex-design`, started by the coordinator on the owner's pick.
Documents only: no code, `bin/lanex` unchanged, no host touched.

- **Written:** `docs/lanex/format.md` (the board's files and keys, who writes each, the write step in nine
  numbered steps, the journal's subjects as a complete list, the author, the beat ref, `$LANEX_HOME`, mending by
  hand), `docs/lanex/commands.md` (the nine old commands from the script's text and a run of each against a
  throw-away state folder, then every new command with its output's form and exit codes, the board, `--json`'s
  keys, a plan's lines), `docs/lanex/hooks.md` (the session program's events as read on its hooks page and its
  status line's page, the settings' lines)
- **What `hooks.md` found missing:** the session's process id (not documented: Task 5 tries the hook's parent);
  the session's cost in any hook's input (only the status line's input has it: `lanex spent` is the contract,
  `lanex hook status` the stand-in for Task 14 to try); the transcript's format; an event when the owner
  interrupts a turn; whether a dismissed question dialog fires anything
- **What the reading added:** the dialog's answer is a tool result, not a message (two more events call `hook
  prompt`); a session that `cd`s into its lane after starting is caught by `CwdChanged`; a session's end has 1.5
  seconds for all its hooks unless the settings raise it
- **Calls made here** (the plan's status notes list them all): `limit`, `queue --where`, `close --gone`, the key
  `started=`, a local lock for the clone; `start` commits the lane and its claims in one; the reason's text
  where the spec has two forms
- Task 1 ticked; `AGENTS.md` names `docs/lanex/`. `./test` passes

Next block: Task 2 of the plan (the store) in lane `lanex-design`, model opus; it needs a Go toolchain on the host that develops, which the adopting project installs first.
