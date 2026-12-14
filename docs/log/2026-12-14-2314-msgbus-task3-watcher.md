# 2026-12-14 · lane msgbus · the message box: Task 3, the watcher and its unit

Model: opus. Code and tests only: no host changed, no unit installed, no database but the tests' throwaway cluster.

## Done

- **`bin/lanex-msg watch [--once] [--sweep <s>]`:** one `psql` kept open (`LISTEN lanex_msg`, `;` each second),
  a notification makes `inbox/<lane>` within about a second; a sweep through the same `psql` every 60 s (at the
  start and after a new connection at once) sets and removes the flags; it ends with a `\echo` marker, and no
  marker within 10 s replaces the `psql` (killed by its PID). A lost connection: again after 5 s. `.watch` only
  after a sweep that reached the database; `.lanes` every five minutes (from `$LANEX_HOME/lanes/*`, else `lanex`,
  in a thread); `sessions/<id>` older than 30 days removed. One watcher a `LANEX_HOME` by `flock`, else exit 1
  `a watcher runs`. `SIGTERM` ends it and its `psql`.
- **`status`:** `watcher: <n> s ago`, `dead (<n> min)` past 180 s, `none`.
- **`template/lanex-msg-watch.service`:** a user unit, `Restart=always`, `RestartSec=5`, its head the install lines.
- **Tests:** 12 new in `tests/lanex_msg_test.py` (class `TestWatch`, its own cluster, which the tests stop,
  start and freeze by `SIGSTOP` on the postmaster and its children), each seen failing first; about 45 s.
- **Docs:** `docs/lanex/msg.md` "the watcher" (how it works, by hand, what goes wrong), the status line;
  `AGENTS.md`; the plan's status notes (Task 2's pointer, Task 3's notes for Task 4 and after).

## Calls made

- `.watch` is written per sweep, not per tick: a status of 0 to 60 s is healthy; 180 s is dead (`WATCH_DEAD`)
- The plan's hung-connection test stops the postmaster **and its children**: the postmaster alone leaves the
  watcher's own backend answering, and the test would pass without testing anything. That test and the restart
  test also check the watcher's log line, so each proves the path it names
- The unit has an `[Install]` section (`WantedBy=default.target`), which `template/lanex-watch.service` (started by
  its timer) does not need

## Next

Task 4: the showing hooks. What it must know is in the plan's status notes (Task 3).

Next block: Task 4 of plan 2026-12-14-msgbus.md (the showing hooks) in lane msgbus, model opus.
