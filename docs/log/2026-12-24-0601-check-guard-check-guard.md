# 2026-12-24 · lane check-guard · lanex merge refuses a lost check

Model: sonnet. Lee's yes to kord 20261224_01 (~05:52 UTC): "yes".

## Done

- The fault: a commit in the adopting project deleted all 909 lines of `.lanex/check`; the empty file passed, so merges ran no checks
- `bin/lanex` `check_guard`, after the rebase and before the check: refuses (`lanex: merge: <cause>; nothing merged`) a check
  missing or not executable where origin/main has one, empty or only comments, or under half the lines of origin/main's
  (only when that has 10+ lines). `--allow-check-change` passes it. Rule kept simple: line count, no content parse;
  a repo with no check at all merges as before
- `tests/lanex_merge_test.sh` `merge_check_guard` (empty, comments, shrunk, not executable, deleted, each also with the
  flag): 27 misses before, none after; `docs/lanex/commands.md` (the guard, the error table), the script's head

Checked: `tests/lanex_merge_test.sh` passes. Not run: the other lanex tests (the change is in cmd_merge only).
Next: nothing planned; the restore of that project's check is another lane's.
