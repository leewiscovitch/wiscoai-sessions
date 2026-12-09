## 2026-12-09: the coordinator's stalls: design and plan

Lane `coord-fix`, model fable; opened by the coordinator on the owner's yes ("Approve as is"). Design and plan
only: no host changed, nothing in the adopting lab's repo.

- **Written:** `docs/superpowers/specs/2026-12-09-coord-fix-design.md`, `docs/superpowers/plans/2026-12-09-coord-fix.md`
  (six tasks: three here in lane `coord-fix`, two in a lane of the lab's repo, one the owner's)
- **Checked on the main host:** the unattended upgrade of the C library at 06:57:16 to :23 and the unit
  stopping at 06:57:24 (apt's history, the journal), the server's process started 06:57:32 with `--capacity 8`;
  each session is given an `--allowedTools` list of the connector's reading tools only
- **Decided:** the watcher reads local traces only (the board, the conversation files' change time and last
  `cwd`, the process list) and prints `PENDING`, `QUIET`, `FULL`; a second run `--once` from a host timer in the
  owner's waking hours feeds the lab's alerting (also `RESTARTED`); a needrestart rule and twelve places in the
  lab's role; no window for the unattended upgrade; the hand-made settings file removed; the coordinator file's
  limit 720 to 860
- **Found (part D):** the three asking tools cannot be approved in advance by any settings file: the
  documentation's two cases of a connector tool that asks on every call (the organisation's `ask`, the tool's
  own `requiresUserInteraction`) both ignore allow rules (pages cited in the spec). One look by the owner in
  claude.ai's connector settings is Task 6 Step 4
- **Found:** the program keeps a status file per session process (`busy`, `idle`, the session's id); not
  documented, not used, named in the spec for the Go `lanex`
- `./test` passes

Next block: Task 1 of plan `2026-12-09-coord-fix.md` (`lanex-watch` prints `PENDING`, `QUIET`, `FULL`) in lane `coord-fix`, model sonnet.
