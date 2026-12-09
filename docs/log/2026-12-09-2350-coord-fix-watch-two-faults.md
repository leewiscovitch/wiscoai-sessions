## 2026-12-09: the watch's two faults (plan coord-fix)

Lane `coord-fix`, model fable; started by the coordinator, the owner's yes quoted in the first message. Read: the
coordinator's and the lanes' conversation files on the main host (read only), the main checkout's reflog. The
coordinator's running watch was not touched.

- **The false `QUIET` (218 min for a lane 30 min old): found, reproduced, fixed.** The lane's session ran
  `lanex merge`, so for four minutes its lines named the main checkout; `lanex-watch` looked only at each file's last
  line, passed that file over and took the earlier session's file for the same worktree (last changed 218 minutes
  before, to the minute). Replayed with the two real files as they stood then: 346 min before the fix, 126 after.
  Now a file is a lane's when any line written since the lane's `since=` names the worktree, and a file older than
  `since=` never counts (`since=` stands in), so `QUIET` is never older than the lane's own state. Accepted: another
  session that stood in the worktree since `since=` (a coordinator tidying there) counts as the lane's while it works.
- **The 15:00-16:23 miss: explained, and it was not the watcher.** No watcher ran. The coordinator wrote two calls in
  one message: a message to a session (14:59:54) and the watcher (14:59:55). The first waited for the owner's approval
  until 16:22:32; the session program ran the second only then (both results carry 16:22:32). The watcher told the
  first change after its real start, 66 s later, and could not know of the three before it. Ruled out, each with
  evidence: the script replaced while running (reflog: written 14:59:02, 53 s before the call), a failing
  `lanex show`, a late `since=`. Not reproducible as a fault of the script: on a scratch board with the real `lanex`,
  that day's script tells a lane leaving while three stay.
- **What makes the gap harmless:** `lanex-watch --carry <file>`: the lanes running or waiting are written after every
  round and read at the next start, so a watcher tells what changed while none ran (one line per run; the rest stay
  for the next run). `rules/coordinator.md` (860 of 860 words): the watch runs with `--carry` and is restarted first
  after a wake, never behind a call that asks the owner. Two sentences went to make room ("State and log entry are
  its report", "not kept for a sweep").
- **The round log:** `--log <file>` or `LANEX_WATCH_LOG`: the start with its flags, every round (each lane's state,
  the standing lines), a failed `lanex`, the line printed. Its first line would have shown this miss at once.
- **Found on the way, fixed:** a failed `lanex show` was not "no change" as the head said: the lane was printed as
  `LEFT <lane>: running -> gone` (a failed board: `LEFT ... running -> running`). Now the last row, or the whole last
  board, stands; `--once` prints nothing, keeps its state file and exits 4. The script's end is one block read whole
  before it runs, as `bin/lanex` has been since 2026-12-07.
- **Tests:** `tests/lanex_watch_test.sh`: each new case written first and seen failing (the first one with the
  real line, `QUIET a: 218 min`). `./test` exit 0, `shellcheck` clean.
- **For the coordinator, at its next watcher:** `lanex-watch --carry <a file of its own>` (and `--log <file>` while
  a miss is still feared); it reads `rules/coordinator.md` anew at its next start.

Next: nothing is planned in lane `coord-fix`; it is closed. The Go `lanex` (plan `2026-12-07-lanex-tool.md`, Task 9,
the owner's moment, model opus) takes over `--carry`, the log and the reading of sessions.
