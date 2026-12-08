## 2026-12-08: `lanex` as a tool, Task 5: the session reports itself

On the owner's main host, model opus, lane `lanex-design`, unattended. `bin/lanex` unchanged; the Go binary is
`build/lanex`, on no path; no host's settings touched.

- **Built:** `lanex hook start|ask|prompt|turn-end|end` (the event's JSON on stdin; the lane by session, else by
  folder; a write only on a change; always exit 0, silent, within 2 s), `pending` (written when the board is out of
  reach or locked, sent by the next command, dropped when the lane moved on), `lanex ask`, the board's deadline,
  `template/hooks-settings.json`
- **Tests:** `tests/go/hook_test.sh` (every event's effect, a second `turn-end` makes no commit, by session outside
  the folder, another session left alone, a subagent, `clear`, no lane, no board, bad input, offline under 2 s and
  sent by `list`, a stale pending dropped, the lock held); Go tests for the session-process rule
- **Found:** this host's session process is `.../claude/versions/<version>`, under a shared `claude remote-control`;
  the naive rule would have taken the server for the session. hooks.md now says what was seen and the rule. What
  needs a live session with the hooks waits for the switch (Task 9)
- `./test` passes

Next block: Task 6 of the plan (alive or not: the beat) in lane `lanex-design`, model opus.
