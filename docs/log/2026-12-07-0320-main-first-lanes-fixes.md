## 2026-12-07: `lanex`: three faults of the first real lanes mended

From the owner's admin host, model opus, the lanes plan's Task 9 Step 3 (what went wrong, as fixes with tests).

- **A new lane read `stopped`** until its session set `running`: `open` now writes state `open`, note "no session
  yet" (test `open_state`)
- **Log names held the lane twice** (`...-housekeep-housekeep-...`: sessions put the lane in the slug too): `lanex log`
  drops a slug's leading `<lane>-` (test `log_slug_without_lane`)
- **Nobody closed a finished lane:** `close` is refused inside the worktree, where the session works. `merge` now says
  how: `...; once the lane is done: cd <main checkout> && lanex close <lane>` (test `merge_names_close`). No rule
  word added: the rule files are at 1574 of 1575
- `./test` passes; `shellcheck` clean

Next: the lanes plan's Task 9 goes on (the spec's notes, the roadmap) in the project's own session.
