## 2026-12-09: the coordinator's rules (plan coord-fix, Task 3)

Lane `coord-fix`, model sonnet; started by the coordinator, scope approved by the owner.

- **`rules/coordinator.md`** (857 words, limit 860): two bullets after "Starting a lane" (attached or said: `open "starting"`
  before `create_session`, a first turn within 2 minutes; the next task to the lane's idle session when the model is the
  same and it has done fewer than three tasks); "Reports" names `PENDING`, `QUIET`, `FULL` and says a handled one changes
  the board; "Tidying" archives when the lane stops or closes. **Added from today's finding:** a `QUIET` alert fired for a
  lane whose session was restarted, because the lane's state still had the old time: a restarted or re-sent task
  refreshes the state (`lanex state <lane> running "..."`).
- **Words:** the plan's text counted 842 without that sentence; with it 891. About 35 words of other lines were tightened
  to fit 860 (one more clause lost: a question box "queues the relayed answer"). No limit change beyond the planned 860.
- **`tests/rules_test.sh`:** limit 860 with its comment; key phrases `open "starting"`, `PENDING`, `QUIET`,
  `fewer than three tasks`. `AGENTS.md`: 860. The lanex plan's Task 9 Step 3a: the three lines and `--once`.
- The coordinator reads the file anew at its next start.
- `./test`'s rules test passes.

Next block: Task 4 of plan `2026-12-09-coord-fix.md` is the adopting lab's repo (a lane `session-host` there, opened by the coordinator), model per its task line.
