## 2026-12-08: `lanex-watch`, and a waiting lane answered at once

Lane `watch`, model sonnet; the owner approved ("Approve as is", "or address it I should say").

- **Why:** the coordinator's poll woke only when a lane left `running`, so a lane going from `waiting` straight to
  `stopped` was missed; and a finished lane stayed on the board because its prompt said `stopped`.
- **Built:** `bin/lanex-watch` (polls `lanex` and `lanex show` a minute apart, up to `--deadline`, default 2 h; one
  line `LEFT <lane>: <was> -> <now|gone>`, `WAITING <lane>: <note>` or `DEADLINE`; a lane already waiting at the
  start is not reported). `tests/lanex_watch_test.sh` with a fake `lanex` on the PATH.
- **Rules:** `rules/coordinator.md` "Reports" (the watch; a waiting lane addressed at once: the owner's questions put
  to him as approve / edit / cancel, the rest answered by the coordinator), "Starting a lane" (the prompt ends with
  `lanex close <lane>`, `stopped` only for a lane that carries on), "Tidying". 715 words (limit 720; other lines tightened,
  "never switches its own model" dropped as it cannot).
- **Plan:** `lanex watch` added as Task 9 Step 3a.
- `./test` passes.

Next block: Task 8 of the lanex plan (moving over, in code) in lane `lanex-design`, model opus.
