# 2026-12-16 · lane watch-quiet · QUIET told once, `--quiet-until`, the double WAITING

Model: opus. A stability fix, no plan (the change is small; this entry is its record). The owner's yes, to the
coordinator, 2026-12-16 about 23:05 UTC: "yes" (to its proposal, after asking "we should try and address the
flagging issue right?").

## The fault, as the coordinator saw it

- `QUIET` is a standing line that `--carry` did not remember (only `MESSAGE`, `UNREAD`, `WATCHER` were told): a
  lane quiet on purpose (an hour's background run, no tool call, its conversation file unchanged) fired `QUIET` at
  once on every restart of the watch; the coordinator looped or turned the watch off.
- The rule's remedy (one `lanex msg send` to the quiet lane) does not reach a lane waiting on its own background
  run: no tool call, so no hook shows the message, and the board does not change.
- `WAITING` once fired on two restarts in a row.

## What changed

- **`bin/lanex-watch`**: with `--carry`, a `QUIET` told is kept as `told QUIET <lane> <the conversation file's
  time> <told at>` and told again only when that file's time changed (the lane wrote, then went quiet again) or
  after `--quiet-remind` s (new flag, 7200). It drops from the carry when the lane is no longer quiet. Inside the
  script a `QUIET` line carries a tab and that time; `say` and `--once` cut it off, so the printed line is as
  before. A lane whose `quiet_until=` is ahead has no `QUIET`, in both modes (the host timer's too).
- **`lanex state <lane> running "<note>" --quiet-until <n>m|<n>h|<UTC time>`**, in the bash `lanex` and the Go
  `lanex`: with `running` only (else exit 2 `--quiet-until goes with running`; a bad value exit 2 `bad time
  '<x>'`), stored as `quiet_until=<UTC time>`; every later `state` write without it drops it (the Go lanex's other
  writes when they leave `running`). Contract: `docs/lanex/commands.md`, `format.md` (the key), `msg.md` (the
  watch's told lines).
- **The double WAITING: a real cause in the code**, not only the stray second watch. `carried <lane>` (what the
  next run starts from after a line) added the lanes new to this round as they stood, and the WAITING branch then
  appended `<lane> waiting` again: a lane not in the carry that began to wait was kept twice, `state_of` gave two
  lines, they were not `waiting`, and the next run told `WAITING` again. Its sibling: after a `LEFT`, a new lane
  that was waiting went into the carry as `waiting` and its `WAITING` was never told. Now `carried` leaves out the
  line's own lane and keeps a new waiting lane as `running`, so its `WAITING` is told once, by the next run. Both
  were seen failing on `main`'s watch with the new tests (the carry held `b waiting` twice). Two watchers writing
  one carry (the coordinator's stray `... &`) can still repeat a line; that is the caller's, not the code's.
- **Rules**: `rules/lanes.md` "Report to": a long background wait sets `--quiet-until` first;
  `rules/coordinator.md`: `QUIET` is told once and long runs set `--quiet-until`; both at their limits still
  (lanes.md 388 by dropping the board's own sentence, `lanex merge`'s parenthesis and two words; coordinator.md
  860 by "on the old time"). `lanex-watch`'s head says what the coordinator does: a lane waiting on its own long
  run is no fault, tell it to set `--quiet-until`. `tests/rules_test.sh` checks for `--quiet-until` in both.

## The checks

- `tests/lanex_watch_test.sh`: all hold; the same file against `main`'s watch: 11 misses, all the new ones.
- `tests/lanex_lanes_test.sh`, `tests/go/lanes_test.sh`: `--quiet-until` (90m, 2h, a time, the flag first, show,
  dropped by a later state, refused with waiting, a bad time, no value); `go test ./internal/...`, `gofmt`, `go vet`.
- `./test` and shellcheck: see the merge (below).

## Next

Nothing planned in this lane. The coordinator restarts its watch with the new script (hosts follow `main`) and,
when a lane starts a long run, expects `lanex state <lane> running "<what>" --quiet-until <time>` from it.
