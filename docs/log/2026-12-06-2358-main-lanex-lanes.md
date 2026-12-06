# 2026-12-06: `lanex`: lanes and the board

Lanes plan, Task 3; model sonnet.

- **Added to `bin/lanex`:** `open`, `state`, `show` and the bare board as the plan's Task 3 gives them;
  `tests/lanex_lanes_test.sh` (the plan's cases, plus a claim from below the worktree, a refused open leaving no lane
  file, `state` with a bad state or unknown lane, `show` listing only the lane's own newest log entry)
- The lane when not given: `--lane`/argument, `$LANEX_LANE`, the lane whose worktree holds the current folder, else
  exit 2 "which lane?". `claim` now uses it (Task 2's tests unchanged)
- `state`'s first argument is a state word, else a lane; a lane named `running`, `waiting` or `stopped` would need
  `$LANEX_LANE`. The board's `free:` line separates things with `, `, `free: -` when none
- `./test` passes; `shellcheck` is clean

Next: the lanes plan's Task 4 (`lanex`: merge, close, the log entry's name) in a fresh session on the main host, model opus.
