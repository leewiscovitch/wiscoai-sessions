## 2026-12-08: `lanex` as a tool, Task 3: the old commands on the store

On the owner's main host, model opus, lane `lanex-design`, unattended (the coordinator's start, the owner's yes
of ~08:00). `bin/lanex` unchanged; the Go binary is `build/lanex`, on no path.

- **Built:** `release`, `thing add|rm`, `open`, `state` (all eight states, `open` stored as `queued`; `stopped`
  pushes the lane's branch and stores `pushed=`; `waiting` with a note stores `question=`), `show` (the record,
  `worktree=`, `branch=`, claims, commits, newest log entry), `log`, `merge`, `close` (the record moved to
  `closed/<date>-<lane>` with `ended=`, `held=`, `time=`; `--gone`), the lane from the folder
- **Tests:** `tests/go/{claims,lanes,merge}_test.sh`, the script's three set up on a board (`thing add`,
  `board_kv`), plus `odd_values`, `open_path`, `other_host`, the closed record; checked to fail against the script
- **Found:** a test whose `open` failed ran `git -C "" reset --hard` in the lane's own worktree and took the
  uncommitted work with it; got back from the reflog (the test's own `commit -am` had caught it). Every test that
  makes worktrees now runs from its temp folder with `GIT_CEILING_DIRECTORIES`
- The plan's status notes list every message that differs from the script's. `./test` passes

Next block: Task 4 of the plan (the board) in lane `lanex-design`, model sonnet.
