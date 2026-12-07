## 2026-12-07: `lanex state <lane> open "<condition>"`: queued work on the board

From the owner's admin host, model opus, the coordinator of the first lanes.

- **Why:** the owner wants work queued for later ("at my moment", "after lane x") visible on the board and kept across
  a coordinator's hand-over. A lane opened ahead of time already reads `open`, but its note could only be "no session
  yet": `state` refused `open`
- **Now:** `state` takes `open` with a note: the condition the coordinator checks before it starts the lane's
  session. `lanex` itself checks no condition (later, in the tool's own design). Test `state_open_queued`
- `./test` passes; `shellcheck` clean

Next: the coordinator queues its next lanes this way.
