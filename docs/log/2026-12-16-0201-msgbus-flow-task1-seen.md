# 2026-12-16 · lane msgbus · the message box's flow, Task 1: a mark per session (schema 2), not merged

Model: opus, as a job on the queue paid by the API credit (plan `docs/superpowers/plans/2026-12-16-msgbus-flow.md`
Task 1). This is the second run: the first stopped at Step 1 (`2026-12-16-0110-msgbus-flow-task1-seen.md`); the host
now has PostgreSQL's server programs (`/usr/lib/postgresql/*/bin/initdb`, `pg_ctl`), so the tests ran.

## What was built

- **The launcher** `tests/lanex_msg_test.sh <names...>` passes its names on to `python3 tests/lanex_msg_test.py`
  (a class or `Class.test`; with none, all); its head says so. Its executable bit is set too (git mode 100755),
  since the task's `Run:` line calls it directly (the first run's note). `tests/lanex_msg_test.sh TestBox`:
  `Ran 11 tests`, `OK`.
- **The tests** (commit `a7edd90`): `TestSeen(TestHooks)`, 12 tests as the step lists them, and three in
  `TestMessages` (`test_read_by_a_second_session`, `test_read_without_a_session_id_is_lane_wide`,
  `test_senders_side_is_the_first_showing`); `COLUMNS_SEEN`, `SCHEMA_1_SQL` (the schema-1 `INIT_SQL`, copied,
  version 1), `FIRST_SHOWN` (the header's end as a pattern). `drop_all()` also drops `message_seen`.
- **Seen failing** (Step 3), `tests/lanex_msg_test.sh TestSeen`: 7 failures of 12, no error of the test file
  (`schema 1` where `schema 2` was wanted, `nothing shown` where another session's message should be, `read` on
  a schema-1 box exiting 0); `message_seen` was named by `TestMessages.test_read_without_a_session_id_is_lane_wide`
  (`relation "message_seen" does not exist`), run beside it.
- **The tool** (commit `e3f80e8`), `bin/lanex-msg`, as "The record" says: `SCHEMA = 2`, `SEEN_WINDOW_H = 24`,
  `SEEN_BY`, `NEW_TO`; `INIT_SQL` makes `message_seen` and `update msg_schema ...` inside its one transaction (the
  migration of a schema-1 box); `SHOW_SQL` has two more parts, `prev` (the row's `first_shown`, read before the
  update, when the session had not seen it) and `mark` (`insert into message_seen ... on conflict do nothing`,
  none for session `''`); `render` adds ` · first shown <HH:MM> UTC to another session`; `cmd_read` and every
  event of `hook_where` use `NEW_TO` in place of `UNSHOWN` (the at-tool hook keeps `urgency in ('next','stop')`
  and its flag). `UNSHOWN` stays in the flag's count, `COUNT_SQL`, `SWEEP_SQL`, `UNREAD`, `LIST_SQL`; `SHOWN_SQL`
  untouched. A `BoxError` naming `message_seen` as missing: `read` exits 3 with `the box is at schema <n>, this
  tool needs 2: lanex msg init` (`<n>` asked from `msg_schema`), a hook writes the same words in `msg.log`. The
  head gains two bullets (what a mark per session is for; the flag is the lane's) and the `init`/`read` lines.
- **The contract** `docs/lanex/msg.md`: `init` (`schema 2`, the migration), `status`'s example, "Words" (*seen by
  a session*, *new to a session*, 24 hours), `read` (and with no session id), the showing's text with a `first
  shown` header, the hooks' table (the tool-call row: the flag is the lane's, what that delays), "The table"
  (`message_seen`, the way back's two statements), "What goes wrong" (the schema line).

## Two calls made inside the task's words

- **`reshown` is set only for a message that wants an acknowledgement.** The plan's
  `test_shown_to_one_session_is_new_to_another` wants a note shown to a second session to keep `reshown` empty,
  while the earlier `test_stop_reshows_an_unacknowledged_task_once` wants a task given again to get it. Today's
  tool took an already-shown row only through `UNACKED_SHOWN`, which wants an acknowledgement, so "set as today"
  holds for every case the old tool could reach; a note new to another session is the new case, and is left alone.
- **psql's `ERROR:` line** is now what a failed showing's `BoxError` carries (`error_line`, used in `show_rows`
  only): psql prints `LINE n:` and a caret after it, which `last_line` took. Other commands are unchanged.

## The tests' count

- Before: `tests/lanex_msg_test.sh`, the whole file, `Ran 102 tests`, `OK`.
- After: `Ran 117 tests in 135.371s`, `OK` (102 + 12 `TestSeen` + 3 `TestMessages`). `TestSeen`'s inherited
  `TestHooks` tests are set to `None` in it, so they run once, not twice.
- **Earlier tests changed** (only where the contract changed): `TestBox.test_init_makes_the_table_twice`
  (`schema 1` → `schema 2`, `msg_schema`'s version 1 → 2) and `TestBox.test_status_reachable` (`schema: 1` →
  `schema: 2`); `Box.drop_all` drops `message_seen` too. No other earlier test changed or failed.

## What Task 2 must know

- The plan's boxes are **not ticked**: the plan is not in this task's `Writes:` line, and a commit outside it is a
  stop. The steps are done as this entry says.
- `SHOW_SQL` takes `@WHERE@`, `@UNSHOWN@` and `@SEEN_BY@` (replaced in `show_rows`); its `messages` is aliased `m`,
  so a new `where` may use `NEW_TO`/`SEEN_BY`. The `PostToolUse-ask` handler can use `hook_where`'s `NEW_TO` with
  no flag check; the row lock (`for update skip locked`) and the mark's `on conflict do nothing` hold for two
  handlers at once.
- A row's JSON has `first_shown` (null or `HH:MM`); `render` reads it with `.get`.
- `TestSeen` inherits `TestHooks`' helpers; a Task 2 class that does the same should null the inherited tests as
  `TestSeen` does (the loop under it), or the count grows by `TestHooks`' tests.
- The live box is still at schema 1: Task 4's `lanex msg init` from this worktree takes it to 2.
