# 2026-12-16 · lane msgbus · the message box's flow, Task 2: the hook at a question box's end, `read --answer`, not merged

Model: opus, as a job on the queue paid by the API credit (plan `docs/superpowers/plans/2026-12-16-msgbus-flow.md`
Task 2). PostgreSQL's server programs are on the host (`/usr/lib/postgresql/18/bin/initdb`): the tests ran, no
skip line.

## What was built

- **The tests** (commit `eccd810`): `TestAskEnd(TestHooks)`, ten tests as Step 1 lists them (its inherited
  `TestHooks` tests nulled, as `TestSeen`'s are; `ASK_ENTRY` the template's new entry), and six in `TestMessages`
  (`ans()`, `test_read_answer_*`).
- **Seen failing** (Step 2), `tests/lanex_msg_test.sh TestAskEnd TestMessages`: `Ran 45 tests`, 10 failures and
  1 error, all new tests: `""` where a text was wanted (the error: `test_ask_end_shows_without_a_flag` parsing
  `""` as JSON), the template's list without the entry, exit 2 (usage) for `read --answer`. The old tests passed.
  Five new tests passed already, since they ask for silence or usage, which an unknown event and an unknown
  option give today: `test_ask_end_silent_cases`, `..._nothing_is_silent`, `..._database_slow`,
  `..._and_tool_end_at_once` (only the old handler showed) and `test_read_answer_with_all_is_usage`.
- **The tool** (commit `f9e8823`), `bin/lanex-msg`: `ASK_END = "PostToolUse-ask"` in `SHOWING`, not in
  `AT_TOOL`; `hook_body` returns at once when the input has a `tool_name` that is not `AskUserQuestion`; its
  `hook_where` is the default `NEW_TO`; its answer's `hookEventName` is the input's `hook_event_name` when it is
  in `AT_TOOL`, else `PostToolUse`; `shown_by`/`seen_by` is the event's name, as for every hook. `read --answer`:
  `WAITING_ANSWER` (the step's `id = (select max(id) ...)`) through `show_rows`; no row: exit 1 with the step's
  words; `render(..., answer=True)` adds `-> lanex msg ack <id> "<what you did with it>"` to a row that has no
  ack line already (an answer never wants one). `USAGE` and the head gain both.
- **The template**: each of `PostToolUse` and `PostToolUseFailure` gains the `AskUserQuestion` entry on a second
  line after its own; nothing else moved.
- **The contract** `docs/lanex/msg.md`: `read [--all | --answer]` and what `--answer` gives; the hooks' head
  ("eight lines, six events", the `Stop-wait` line counted apart as the idle session's), the table's
  `PostToolUse-ask` row, "both handlers run at a box's end" with what the session program passes in three lines,
  `.down`'s paragraph naming `PostToolUse-ask` among the hooks that ask whatever it says, and the "By hand" line.

## Calls made inside the task's words

- **`test_ask_end_database_slow`** uses the same slowness as `test_hook_database_slow_shows_nothing_and_marks_
  nothing`: a second `psql` holding an exclusive lock on `messages` (that test has no stand-in `psql`; the step
  calls it "the slow stand-in"). Asserted: `""` within the helper's 1.2 s, the row unshown.
- **The ack line of `--answer`** is added only where `render` adds none already, so a row is never given two.
- **The plan's boxes are not ticked**: the plan is not in this task's `Writes:` line (as Task 1 found).

## The checks

- `tests/lanex_msg_test.sh` (Step 7): `Ran 133 tests in 173.217s`, `OK` (117 + 10 + 6), 2 min 53 s wall clock:
  the Expect line `~ ^OK, within 20m` holds. `test_ask_end_and_tool_end_at_once` run three more times alone: OK.
- `grep -c '"matcher": "AskUserQuestion"' template/msg-hooks-settings.json`: `2`.

## What Task 3 and Task 4 must know

- `read --answer` is the command the lane rule's "As the coordinator relays" names; its exit 1 line is
  `lanex msg: no answer with the owner's words waits for lane <lane>`.
- The hosts' settings need the template's two new lines (Task 4/5); without them nothing changes. `./test` (with
  `tests/no_lab_values_test.sh` and `tests/rules_test.sh`) was not run here: a job runs only its `Run:` lines.
