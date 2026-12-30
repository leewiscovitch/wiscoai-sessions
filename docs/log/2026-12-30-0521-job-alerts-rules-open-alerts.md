# 2026-12-30 · lane job-alerts-rules · the coordinator reads the open alerts

Model: opus. Started by the coordinator on the owner's yes to it (2026-12-30, ~04:48 UTC): "yes, try and do as much
tonight as you can on the open sessions/issues", to its three proposals; this repo carries the first.

## Done

- Why: every nightly job of a project failed for three nights, its alerts were quiet and gave no reason, and it was
  found by chance
- `rules/coordinator.md` "The open alerts": read at the coordinator's start and daily; a failed job is looked into
  unasked and stays in every hand-over until it passes. The command is the project's own, in its instruction file
- The file is at its limit (860 words): the room came from wording only (the first bullet's list of verbs, why a
  question box is not used, which `lanes.md` says, and the sentence on a host without a clone)
- `tests/rules_test.sh`: three key phrases of the new rule

Checked: `tests/rules_test.sh` after the last change; every other test of `./test` passed before it (run in two parts:
the first run was cut by a time limit of 15 minutes). **`tests/no_lab_values_test.sh` fails, as on main**: two lines of
`2026-12-24-0601-check-guard-check-guard.md`, an old entry, not edited. Not run: `./test` in one piece.

Next block: the owner's word on that old entry's two lines, in a fresh lane of this repo, model sonnet.
