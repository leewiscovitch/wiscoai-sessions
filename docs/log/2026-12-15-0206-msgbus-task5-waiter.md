# 2026-12-15 · lane msgbus · the message box: Task 5, the idle session

Model: opus, started by the coordinator once the lab's project Task 2 had the hooks live on every lane. Code,
tests and docs only: no host's settings changed (the new `Stop` entry is in the template, installed by the
project's Task 3).

## Done

- **`lanex msg wait [<lane>] [--deadline <s>]`:** the idle session's waiter. One a lane (`flock` on
  `inbox/.waiter.<lane>`, exit 1 for a second); wakes on the flag only when the database has something unshown
  behind it (a stale flag is removed and waited past); with the watcher dead or never run it asks the database
  every 30 s; ends with no line when its parent is gone; exit 4 at the deadline; marks nothing.
- **The hook `Stop-wait`** (Task 0's form, `asyncRewake`): a second `Stop` entry in
  `template/msg-hooks-settings.json` (`timeout` 7300). Silent at once in a job, a subagent, no box, no lane, a
  fenced lane, or when the lane's waiter lives; else `wait`'s loop, and on a message its line on stderr, exit 2.
- **`send --wait <s>`:** the id, then exit 0 when the message is shown in time, 4 when not.
- **`lanex-watch`:** `MESSAGE coordinator`, `UNREAD <lane>`, `WATCHER <host>`, `--unread <s>` (120); the order
  `LEFT, WAITING, MESSAGE, UNREAD, PENDING, QUIET, OVER, WATCHER, FULL`; with `--carry`, what was told is kept so
  a restart is not woken twice by the same thing. Its flags and earlier lines are unchanged (kord uses it).
- **Tests:** 24 + 3 in `tests/lanex_msg_test.py`, 30 cases in `tests/lanex_watch_test.sh`, each seen failing
  first. Checked live on the main host: `wait` against the real box (exit 4 at 3 s), `--once` with the real
  `lanex-msg`.
- **Docs:** `docs/lanex/msg.md` "An idle session" and "`lanex-watch`'s lines for the box", the tool's head,
  `lanex-watch`'s head, `AGENTS.md`. The calls made are in the plan's status note (Task 5).

## Next

The lab's project Task 3 (lane `msgbus-lab`): install the second `Stop` entry on the hosts, `lanex-msg` on the
watch timer's `PATH`, and the proof between two hosts. Then Task 6 here (the rules: `rules/coordinator.md` names
`MESSAGE`, `UNREAD`, `WATCHER`).

Next block: the lab's msgbus plan, project Task 3 (the waiter's hook on the hosts, proved between two hosts), in lane msgbus-lab, model sonnet.
