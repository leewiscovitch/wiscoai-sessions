# 2026-12-14 · lane msgbus · the message box: Task 2, `send`, `read`, `ack`, `list`, who is who

Model: sonnet. Code and tests only: no host changed, no database but the tests' throwaway cluster.

## Done

- **`bin/lanex-msg`:** `send`, `read [--all]`, `ack`, `list`, `coordinator`; `status` now counts unread per lane.
  The record's functions are there: `my_session()`, `my_lane()` (mark, `LANEX_LANE`, `sessions/<id>`, `inbox/.lanes`
  by folder, else exit 2 `which lane?`; `coordinator` without the mark exit 1), `show_rows()` (one transaction:
  lock with `skip locked`, mark, read the rows and a "left" count, `commit_after`, commit) and `render()`.
- **`bin/lanex`:** a `msg` case passing through to `lanex-msg` (beside `bin/`, by `readlink -f`), a usage line;
  `tests/lanex_lanes_test.sh` one case (`lanex msg` with no box: exit 3).
- **Tests:** 23 new in `tests/lanex_msg_test.py` (34 in all, about 18 s), each seen failing first.
- **Docs:** `docs/lanex/msg.md` (who is who, words, each command, the text of a showing), `AGENTS.md` one bullet.

## Calls made (Task 3 and 4 rely on them)

- **The header costs 50, not 200,** in the 8,000-character cut: the plan's test (two bodies of 3,900 shown) cannot
  hold with 200 (2 x 4,100 > 8,000). A showing with many tiny messages can pass 8,000 by their headers; the
  program's limit of 10,000 leaves room for about 30
- `show_rows` reads the psql's output with `os.read` and `select`, not `readline()` (its buffer hid the second
  line from `select`: a hang seen once in the tests). Its second line is `{"left": n}`, the unshown count after
  the update, which decides whether `inbox/<lane>` is removed
- `list` has `--sent` (messages from the lane), not in the plan, cheap and what a sender wants
- `build_lanes` (the `inbox/.lanes` made when missing) reads the board's first column as lane names and asks
  `lanex show <lane>` for `worktree=` and `state=`; the watcher (Task 3) is to take it over, and the format of
  the board's lines was not checked against a real board (no test calls a real `lanex`)
- `send` to a lane when `.lanes` is empty or unmade gives no "not a lane here" warning (nothing to compare)

## Next

Task 3: the watcher and its unit.

Next block: Task 3 of plan 2026-12-14-msgbus.md (the watcher and its unit) in lane msgbus, model sonnet.
