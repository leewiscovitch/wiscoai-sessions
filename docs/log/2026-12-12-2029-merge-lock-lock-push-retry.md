# 2026-12-12 20:29 UTC · lane merge-lock · a merge lock, `lanex push`, a retry after a refused push

Model: opus, started by the coordinator with the owner's yes (2026-12-12: "so we can avoid this issue"; fixes to
how the sessions run go first).

## Why

In a busy repo `lanex merge` rebased, ran `.lanex/check` (11-15 minutes when everything runs), then its push was
refused because `main` moved meanwhile (another lane's merge, or a session's direct doc push); the lane started
over, and two lanes could keep losing to each other. One lane lost three times in a row today.

## Done (both `bin/lanex` and the Go `lanex`, tests first)

- **The merge lock:** `merge` takes an `flock` on `<git dir of the main checkout>/lanex-merge.lock` after the
  lane's own checks, holds it from the fetch to the fast-forward; a second one waits and says so once
  (`lanex: waiting for the merge of <lane> (since HH:MM EST)`: the display zone, as every time shown to a
  person); `--no-wait` refuses at once (exit 1). The file holds `pid=`, `lane=`, `cmd=`, `since=` (UTC); a holder
  whose pid is gone is taken over. The script closes the descriptor for the check and git's network calls, the Go
  one opens it close-on-exec, so an ssh master left by a push never keeps the lock.
- **`lanex push [main|HEAD] [--no-wait]`:** a direct commit on `main` in a main checkout, under the same lock:
  fetch, rebase, push (2 retries); no check; refused when dirty, outside a main checkout, without `origin`.
- **The retry:** a push refused while a new fetch shows `origin/main` moved (a push that bypassed the lock) is
  rebased, checked again with `LANEX_CHECK_SINCE=<the origin/main checked before>` and pushed; at most 2 retries,
  then the old message. A refusal while `origin/main` did not move is not retried (no 15-minute rerun for nothing).
- Tests: `tests/lock_cases.inc`, sourced by `tests/lanex_lock_test.sh` (the script) and `tests/go/lock_test.sh`
  (the Go binary, `LANEX_BIN`): wait, `--no-wait`, takeover, held through the check, retry once, give up after 3
  checks, a conflict on the retry, and `push` (rebase, nothing, dirty, waits, conflict, in a worktree).
- `docs/lanex/commands.md` (the lock, the retry, `push`'s table, `LANEX_CHECK_SINCE`), the script's head,
  `rules/lanes.md` (one line: a direct commit to `main` is `lanex push`; 1624 of 1625 words),
  `template/.lanex/check` (the hint, in a comment).

## Worth knowing

- The lock is per host: a merge on another host or clone is not queued; the retry covers it.
- A project's `.lanex/check` can read `LANEX_CHECK_SINCE` to run only what the new commits touch; until one does,
  a retry runs the whole check again.
- `lanex push` replaces a session's `git pull --rebase && git push` on a main checkout; the coordinator's and
  closing sessions' habits change only once they read the rule line.
