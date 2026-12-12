# 2026-12-12 23:00 UTC · lane coord-pointer · `lanex coordinator`: the board names the coordinator

Model: sonnet, started by the coordinator with the owner's yes (2026-12-12, tooling fixes first): lanes and jobs lose
track of which session is the coordinator after a hand-over or a reload.

## Done (tests first, seen failing)

- **`lanex coordinator set <session-id> [--note "<text>"]`**, **`lanex coordinator`** (`session=`, `since=`,
  `host=`, `note=`; none set: exit 1, `lanex: no coordinator set`), **`--history`** (newest first), **`--line`** (the
  hook's one line, nothing when none, exit 0). Both `bin/lanex` and the Go `lanex` (`internal/lanes/coordinator.go`).
- **Stored** as `coordinator` (the record) and `coordinators/<since without colons>-<n>` (the earlier ones, moved
  there by the next `set`; `n` keeps two sets in one second apart). Journal subject `coordinator - <session>`.
  `format.md`, `commands.md`, `hooks.md` have it.
- **Other hosts:** the Go `lanex` keeps both files in the git board, so every read (the job runner's too) sees them.
  The bash `lanex` has no board: its two files are in its own state folder, this host only. Say so where it matters.
- **The hook:** `hooks/coordinator-line` (quiet when none, no `lanex`, a failing or slow one; 4 s cap) and a second
  `SessionStart` entry `lanex coordinator --line` in `template/hooks-settings.json`. No host's settings were touched:
  the host's own settings (Ansible) get the entry when the owner says.
- **Rules:** `coordinator.md` (a new coordinator runs `set` first), `lanes.md` (report to the session `lanex
  coordinator` names). Both trimmed elsewhere to stay inside the word limits (6 files 1622 of 1625; coordinator.md
  under 860).
- Tests: `tests/lanex_coordinator_test.sh`, `tests/go/coordinator_test.sh` (incl. a second host reading),
  `tests/coordinator_line_test.sh`.

## Worth knowing

- **Later, optional, the lab repo's:** mirror the coordinator in a DNS TXT record. Not done here (no DNS).
- Times print as stored (UTC), also in `--line`.

## Next

The owner or the coordinator adds `hooks/coordinator-line` (or the template's entry) to the hosts' settings and runs
`lanex coordinator set <id>` in the coordinator's first act; the Go switch (Task 9) makes the board version the one
every host reads.
