# 2026-12-16 · lane lanes-file · a lane opened after `inbox/.lanes` was made gets its hooks at once

Model: opus, a session on the host that serves the sessions (the first "Not as the plan says" task of plan
`docs/superpowers/plans/2026-12-16-msgbus-flow.md`; the owner's yes to the coordinator, about 18:12 UTC: "yes,
approved").

## What was built

- **The hook writes `inbox/.lanes` again** (`bin/lanex-msg`: `hook_lane_by_folder`, `lanes_newer`): on a folder
  the file does not know, when `$LANEX_HOME/lanes/` changed after the file was written (two stats), it writes the
  file from `lanes/*` as the watcher does and looks once more. Used by every hook that finds a lane by its folder
  (`SessionStart`, `CwdChanged`, the showing hooks, `Stop-wait`'s waiter).
- `refresh_lanes` stamps the file with the folder's time as read before it (a lane written meanwhile stays newer)
  and is quiet for a hook (a hook never writes on stderr).
- `docs/lanex/msg.md` (the silent list, the `.lanes` row, "What goes wrong"), the script's head, the plan's status
  note.

## Why the hook and not `lanex open`

Every writer of `lanes/` is seen alike: `open`, `close`, `state`, and the Go `lanex` after its switch, with no
second copy of the file's code in the bash `lanex`. A hook still never asks `lanex`: it reads the same local files
the watcher reads. A host with no `lanes/` folder (not the board's own) still waits for its watcher, up to five
minutes, as before.

## How the hosts get it

`lanex-msg` on the PATH is a link into this repo's main clone, which `lanex merge` fast-forwards and
`hooks/memory-sync` keeps up to date: the next hook call runs the new code. No role run. The running watcher needs
no restart: its old code writes `.lanes` stamped with the time it writes, never older than `lanes/`.

## The checks

- Four new tests (`TestHooks`: a lane opened later is found and the file rewritten; `lanes/` older leaves the file;
  a known folder does not rewrite it. `TestWait`: the waiter starts for a lane opened later). The two that test
  the new behaviour were seen failing first, the two guards passing.
- `tests/lanex_msg_test.sh`: one run with three failures, one with one
  (`test_post_tool_use_flag_and_nothing_removes_the_flag`), one clean: a different test each time, none in the
  new path, the one named passing five times out of five alone. Load at the time 3 to 6; timing flakes, not this
  change.
- `./test`: exit 0 (`tests/lanex_msg_test.sh` 137 tests, the Go tests, the rules, no lab value).

## Next

Nothing in this lane. Still open in the plan: the second new task (a lane's later session shown every
unacknowledged message at once), the owner's look first, model fable.
