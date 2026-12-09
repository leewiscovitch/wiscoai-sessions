## 2026-12-09: `lanex-watch --once`, for a timer (plan coord-fix, Task 2)

Lane `coord-fix`, model sonnet; started by the coordinator, scope approved by the owner. Tested on fakes only; the
live watcher was not touched.

- **Built:** `bin/lanex-watch --once --state <file>`: one round, no sleep; prints every standing line (WAITING, PENDING,
  QUIET, FULL) not in the state file, `CLEAR <key>` for each gone (key: first two words, `FULL:` alone), and
  `RESTARTED: the session server started <UTC>` when the server's start time (change time of `/proc/<pid>`)
  differs from the recorded one (the first round only records it). The state file (`server=<start>` plus the
  standing lines) is written through a temporary file and `mv`. `--once` without `--state`: exit 2; an unwritable state
  file: exit 3, lines still printed. The waiting mode now takes its WAITING/PENDING/QUIET/FULL from the same
  `standing()` function.
- **Templates:** `template/lanex-watch.service` (one shot, `--pending 600 --quiet 2700`, each line to
  `$LANEX_WATCH_SEND` or the journal) and `template/lanex-watch.timer` (five minutes; commented waking-hours line).
  `tests/rules_test.sh` lists templates by name only for three files, so they are not added.
- **Tests:** `tests/lanex_watch_test.sh` gains the `--once` cases. Honest note: the code and tests were written
  together, so the cases were not each seen failing first. The test now points both seams at the scratch dir from the
  start: without that, the QUIET check scanned the real conversation folder and slowed the old cases past their deadline.
- `./test`, `shellcheck` pass.

Next block: Task 3 of plan `2026-12-09-coord-fix.md` (the coordinator's rules) in lane `coord-fix`, model sonnet.
