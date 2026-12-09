## 2026-12-09: `lanex-watch` prints `PENDING`, `QUIET`, `FULL` (plan coord-fix, Task 1)

Lane `coord-fix`, model sonnet; started by the coordinator, scope approved by the owner. Tested only against a fake
`lanex`, fake conversation files and a fake `/proc`; the coordinator's running watch was not touched.

- **Built:** `bin/lanex-watch` reads the whole board (one `lanex show` per lane and round) and prints `PENDING <lane>: <n> min`
  (lane `open`, note `starting...`, older than `--pending`, default 180 s), `QUIET <lane>: <n> min` (lane `running`,
  newest conversation file for its worktree unchanged for `--quiet`, default 1800 s; no file: `since=` stands in),
  `FULL: <n> of <N> places` (session processes within `--spare`, default 2, of the server's `--capacity`; only when it
  becomes true during the run). Order: LEFT, WAITING, PENDING, QUIET, FULL. The first round checks at once, no sleep
  first. Seams `LANEX_WATCH_TRANSCRIPTS`, `LANEX_WATCH_PROC`. Old lines and exit codes unchanged.
- **Tests:** `tests/lanex_watch_test.sh`: the fake `lanex` now prints `since=` and `worktree=`; each new case written
  first and seen failing. `shellcheck` clean.
- **Note for Task 2:** `board()` and `full()` are separate functions that Task 2's `--once` can call per round.

Next block: Task 2 of plan `2026-12-09-coord-fix.md` (`lanex-watch --once`, for a timer) in lane `coord-fix`, model sonnet.
