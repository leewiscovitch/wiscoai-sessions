# The message box's flow: four fixes (2026-12-16): Implementation Plan

> **For agentic workers:** Tasks 1 to 3 are **(job)** tasks: `jobx` jobs in lane `msgbus`, paid by the API credit
> (`Credit: yes`). A job may run only its `Run:` lines, reading, editing and `git add/commit` (no `cd`, no `ssh`,
> no `lanex merge`); **it does not merge.** Tasks 4 and 5 are **(session)** tasks: they put a diff to the owner,
> change the live box, merge, and try the hook on a live session, each after the owner's yes. Steps use checkbox
> (`- [ ]`) syntax. A job that cannot do a step as written stops and says so (`verdict: fail`); it never guesses.
> Write what happened, and what the next tasks must know, under "Status notes".

**Goal:** an answer the coordinator relays reaches the session that asked, whatever that session is doing: a
question box that is open, a second session of the lane that took the message first.

**Architecture:** four small changes to what plan `2026-12-14-msgbus.md` built. A mark per session beside the
lane's mark (one new table, schema 2), a showing hook at a question box's end, one way to read the waiting
answer in full (`lanex msg read --answer`), and the rules' text for both sides of a question.

**Tech stack:** as the box: Python 3.11 or newer, standard library; `psql`; PostgreSQL (the tests: the throwaway
cluster of `tests/lanex_msg_test.py`); bash for the tests' launcher and `tests/rules_test.sh`.

**Spec:** the owner's four items, quoted in `docs/superpowers/plans/2026-12-16-msgbus-flow-plan-job.md` (its head
and its Task 1), on the box's design `docs/superpowers/specs/2026-12-14-msgbus-design.md` and its contract
`docs/lanex/msg.md`.

## Open for the owner

Each is put to him with the plan, approve / edit / cancel. The tasks below are written to the recommendations;
an edit changes the task named, before it is submitted.

1. **Items 1 and 3 pull apart: "every question box carries a fourth option" and "a lane never shows a box".**
   Which one is the rule? **Recommended:** item 3 is the rule for a lane's question to the owner (plain text, the
   turn ended: the idle session's waiter then brings the relayed answer by itself); item 1 is the net under it,
   for a box that is shown all the same (a host's own note that asks for boxes, a session that forgets). The
   notes on a host that ask for a box at every question are outside this repo: whether they change is his
   (Task 3 changes none).
2. **"The newest answer" can be an old one.** A lane that picks "As the coordinator relays" while no new answer
   has come would act on the answer to an earlier question. **Recommended:** the lane takes only an answer that
   (a) carries the owner's words, (b) is not acknowledged, and (c) names its question; it says which (the id),
   acts, and acknowledges it (`lanex msg ack <id> "<what it did>"`), so no answer is taken twice; none: it asks
   again in plain text. For (c) the coordinator's relay names the question in the message's body (two or three
   words in `rules/coordinator.md`). Task 2 builds `lanex msg read --answer` for (a) and (b); (c) is the rule's.
3. **How long a message shown to one session stays new to the lane's other sessions.** Without an end, every
   later session of a lane would be shown every note ever sent to it. **Recommended: 24 hours** from the first
   showing, and never once it is acknowledged (a box can stand open for most of a day; a message shown twice
   costs a few lines, one lost costs a relay). An edit is one number (`SEEN_WINDOW_H` in Task 1).
4. **The word limits.** `rules/coordinator.md` stands at 860 of 860 words, the six imported files at 1,653 of
   1,653 (`tests/rules_test.sh`). The texts need about 20 words in the first and about 75 in `rules/lanes.md`.
   **Recommended:** `coordinator.md` keeps 860 (a word in is a word out, taken from the first message's bullet,
   which may point to `lanes.md` for what that file now says); the six files' limit is raised by exactly what
   the final text needs, at most 80, the number shown with the diff (Task 4), as the earlier raises were. If
   `coordinator.md` cannot keep a rule inside 860, Task 3's job stops and says which words do not fit.
5. **The live box is changed before the merge** (Task 4 Step 3: `lanex msg init` from the lane's worktree makes
   the new table; the tool on the hosts, still the old one, does not read it). **Recommended:** yes, in that
   order: the new tool against a box without the table shows nothing until `init` ran. It is the adopting
   project's database: his yes covers it, or names who runs it.
6. **The coordinator archives a lane's old session once its successor runs, "until the fix".** After Task 4's
   merge the fix is in. **Recommended:** the practice ends with Task 5's record (the trial seen), not before;
   the coordinator is told in Task 5's last step.

## Global Constraints

- **No value of any lab** (`tests/no_lab_values_test.sh`): "the owner", "the coordinator", "the database";
  neutral examples (`lane-a`, `host-a`, `sess-1`)
- **Tests first** in every task that changes code or a rule: the failing test, seen failing, then the change
- **A job runs the tests its `Run:` lines name, never `./test`** (`tests/jobx_test.sh` refuses inside a job); the
  session of Task 4 runs `./test` before the merge. A job whose `tests/lanex_msg_test.sh` prints the skip line
  (no PostgreSQL server programs on its host) has tested nothing: it stops, `verdict: fail`
- **The box's own constraints stand** (plan `2026-12-14-msgbus.md` "Global Constraints"): a hook answers within
  one second or prints nothing and exits 0, never exits 2 (but `Stop-wait`), is silent with no `msg.conf`, in a
  job, for a subagent; at a tool call with no flag it starts no `psql`; every value reaches SQL as a `psql`
  variable; exit codes 0, 1, 2, 3, 4 as `lanex`
- **What a sender sees does not change:** `messages.shown`, `shown_by`, `shown_to` stay the *first* showing, so
  `send --wait`, `list`'s state, `status`'s `unread`, the watcher's flag, the waiter and `lanex-watch`'s
  `UNREAD` read as before
- **The way back is small at every step:** the settings' two lines taken out (the hook); the commit reverted (the
  tool; the old tool runs on a schema-2 box, the table unread); the rules' commit reverted
- **`docs/lanex/msg.md` changes in the same commit as the command it describes** (its own rule)
- **The rules' word limits** (`tests/rules_test.sh`): as question 4 is answered, nothing else raised
- **Nobody writes `--owner-words` but the session the owner said the words to**; no task here sends one

## Calls made in this plan

- **A table of marks, not a change to the row.** `message_seen (message_id, session)` holds who was shown a
  message; the row's own three columns keep the first showing. So the sender's side, the two indexes, the flag
  and every test of them stand, and the way back needs no migration
- **"New to a session"** is the word the showing uses in place of "unshown": not expired, and either never shown,
  or (not acknowledged, first shown less than `SEEN_WINDOW_H` hours ago, not seen by this session). "Seen by a
  session": a row in `message_seen`, or the row's `shown_to` is the session (what the schema-1 tool wrote, and
  writes on a host that has not pulled yet)
- **The flag stays the lane's** ("something no session was shown yet"). So a message another session took
  reaches a working session at its turn's end, at a question box's end, at its next message or start, **not at
  its next tool call**: the tool-call hook keeps its one `stat`. A stamp per session would close that gap; it is
  not built (see "Not in this plan")
- **The box's end gets its own handler and its own two lines.** `PostToolUse` already fires after
  `AskUserQuestion` (the template's line has no matcher), but that handler looks at the flag first, shows only
  `next` and backs off a box that was down: after a box that stood open for an hour the answer must not hang on
  a flag. The new lines (`"matcher": "AskUserQuestion"`) call `lanex-msg hook PostToolUse-ask`, which asks the
  database whatever the flag says. Both handlers run at a box's end; the row lock (`for update skip locked`)
  gives each message to one of them (tested)
- **`lanex msg read --answer`** because nothing else can give a shown message in full (`list` cuts the body at
  60 characters and shows no owner's words), and item 1 needs the answer's text and words in front of the session
- **A session with no id** (`read` typed at a shell) keeps the lane-wide behaviour and writes no mark
- **The trial comes after the code** (Task 5), not before as a gate: the handler uses only `session_id`, `cwd`,
  `agent_id`, `tool_name` and `hook_event_name` of the input, and a box's end that fires no event at all is
  covered by the hooks that already ask the database (`UserPromptSubmit`, `Stop`)

## What the session program passes, and how the text reaches the model

From `docs/lanex/hooks.md` ("The events `lanex` uses", "The inputs", "Tried on 2026-12-14") and the box's own
hooks:

- **The input** of `PostToolUse` on stdin, one JSON object: `session_id`, `transcript_path`, `cwd`,
  `permission_mode`, `hook_event_name` (`PostToolUse`), `tool_name` (`AskUserQuestion`), `tool_input` (the
  box: `questions[]`, each with `question`, `header`, `options[]`, `multiSelect`), `tool_response` (the answer),
  `tool_use_id`; `agent_id` only in a subagent. The matcher is matched against `tool_name`
- **The output:** `{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":"<text>"}}` on
  stdout, exit 0. Seen (T1): the text stands in the model's context with that tool call's result, named as the
  hook's additional context, before the model's next step. **Seen for `Bash`, not yet for `AskUserQuestion`:**
  Task 5 Step 2 tries it
- **A box answered by a message instead.** Three ways, and what shows the lane's messages in each:
  1. text typed into the box (its "other" line): the text is the tool's result; `PostToolUse` fires, the new hook
     shows (documented: "the answer comes back as the tool's result, and `UserPromptSubmit` does not fire")
  2. the box dismissed, then a message typed: whether `PostToolUseFailure` fires is **not documented**
     (`hooks.md`, twice); the new line is on that event too, and the message's own `UserPromptSubmit` hook shows
     every message new to the session anyway
  3. a message from another session while the box stands (the coordinator's `send_message`, a nudge): seen on
     2026-12-15, it does not reach the session until the box is answered; then 1 or 2 applies
  Each is tried in Task 5 and the record says what was seen

## Review Focus

Each has its test in the task named.

1. **A host that has not pulled yet** marks a message the old way (the row only, no `message_seen` row): the new
   tool does not show it to that same session again (Task 1, `test_a_mark_of_the_old_tool_counts`)
2. **The new tool against a schema-1 box:** `read` says `lanex msg init` and exits 3, a hook is silent and logs
   one line; nothing is marked (Task 1, `test_tool_on_a_schema_1_box`)
3. **Both `PostToolUse` handlers at one box's end:** each message is in exactly one answer (Task 2,
   `test_ask_end_and_tool_end_at_once`)
4. **"As the coordinator relays" with nothing relayed:** `read --answer` prints one line and exits 1, and an
   answer already acknowledged is never given again (Task 2, `test_read_answer_none`, `..._skips_acked`)
5. **A lane's session next week** is not shown last week's notes (Task 1, `test_first_shown_long_ago_is_not_new`)

## The files

| File | What changes | Task |
|---|---|---|
| `bin/lanex-msg` | schema 2 (`message_seen`), "new to a session" in `read` and the hooks, the header's `first shown` | 1 |
| `bin/lanex-msg` | `hook PostToolUse-ask`, `read --answer` | 2 |
| `tests/lanex_msg_test.py`, `tests/lanex_msg_test.sh` | the tests; the launcher passes its arguments on | 1, 2 |
| `docs/lanex/msg.md` | the table, "Words", `init`, `read`, the hooks' table, the way back | 1, 2 |
| `template/msg-hooks-settings.json` | two entries, `"matcher": "AskUserQuestion"` | 2 |
| `rules/lanes.md`, `rules/coordinator.md`, `tests/rules_test.sh`, `AGENTS.md` | the question's rules, their phrases | 3 |
| `docs/lanex/hooks.md` | "Tried on <date> (a question box's end)" | 5 |

## The record (every task relies on these names)

```sql
-- schema 2: added by `lanex msg init` (again on a schema-1 box: the migration), in init's one transaction
create table if not exists message_seen (
  message_id bigint not null references messages (id),
  session    text   not null check (session <> ''),
  seen       timestamptz not null default now(),
  seen_by    text   not null,               -- the event's name, or 'read'
  primary key (message_id, session)
);
update msg_schema set version = 2 where version < 2;
```

- `SCHEMA = 2`, `SEEN_WINDOW_H = 24` in `bin/lanex-msg`
- `SEEN_BY = "(m.shown_to = :'session' or exists (select 1 from message_seen s where s.message_id = m.id and
  s.session = :'session'))"`
- `NEW_TO = f"({NOT_EXPIRED} and (shown is null or (:'session' <> '' and acked is null and shown > now() -
  interval '{SEEN_WINDOW_H} hours' and not {SEEN_BY})))"` (the query's `messages` is aliased `m` where it is used)
- A showing (`SHOW_SQL`) also does, for each row it takes and a session that is not `''`:
  `insert into message_seen (message_id, session, seen_by) values (...) on conflict do nothing`; the row's
  `shown`, `shown_by`, `shown_to`, `reshown` are set exactly as today
- A row's JSON gains `first_shown`: `HH24:MI` (UTC) of the row's `shown` **before** this showing when another
  session was shown it, else null. The header then ends ` · first shown 20:32 UTC to another session`
- The way back, by hand, after the tool's commit is reverted (not needed for the old tool to run):
  `psql "service=box" -c 'drop table message_seen' -c 'update msg_schema set version = 1'`

## Tasks

### Task 1: seen per session (schema 2) (job)

Model: opus · Needs: nothing · Limit: 90m · Credit: yes
Run: `tests/lanex_msg_test.sh *`
Run: `git add *`
Run: `git commit *`
Run: `date -u +%Y-%m-%d-%H%M`
Writes: `bin/lanex-msg`, `tests/lanex_msg_test.py`, `tests/lanex_msg_test.sh`, `docs/lanex/msg.md`, `docs/log/*`
Expect: `tests/lanex_msg_test.sh` ~ ^OK, within 20m

Read `AGENTS.md`, this plan's head down to "Tasks", `docs/lanex/msg.md` ("Words", `read`, the hooks, "The
table") and in `bin/lanex-msg`: `INIT_SQL`, `SHOW_SQL`, `show_rows`, `render`, `cmd_read`, `hook_where`.

- [ ] **Step 1: the launcher passes its arguments on.** `tests/lanex_msg_test.sh <names...>` runs `python3
  tests/lanex_msg_test.py <names...>` (a class or `Class.test`); with none, all, as today. Its head says so.
  Run: `tests/lanex_msg_test.sh TestBox`. Expected: `Ran 11 tests` and `OK`. The skip line instead: stop,
  `verdict: fail` (this host cannot test the box)
- [ ] **Step 2: the failing tests,** a class `TestSeen(TestHooks)` in `tests/lanex_msg_test.py` (its helpers:
  `put`, `hook(event, session_id=...)`, `text`, `state`, `flag`, `touch`, `psql_env`, `calls`, `rows`), and
  `COLUMNS_SEEN = ["message_id", "session", "seen", "seen_by"]`. `old` is `session_id="sess-old"`, `new` is
  `session_id="sess-new"`:
  - `test_init_makes_schema_2`: after `drop_all()` (which now also drops `message_seen`), `init` twice prints
    `schema 2\n` both times; `message_seen`'s columns are `COLUMNS_SEEN`. (`TestBox`'s `schema 1` asserts
    become `schema 2`, `status`'s `schema: 2`)
  - `test_init_takes_a_schema_1_box_to_2`: `drop_all()`; the schema-1 objects made by hand from a constant
    `SCHEMA_1_SQL` in the test file (today's `INIT_SQL`, copied, version 1); one row with `shown = now()`,
    `shown_to = 'sess-old'`; `init` prints `schema 2\n`; the row is unchanged; `message_seen` is empty
  - `test_shown_to_one_session_is_new_to_another`: a `note`; `UserPromptSubmit` as `old` shows it;
    `UserPromptSubmit` as `new` shows it again, its header line ending ` · first shown <HH:MM> UTC to another
    session`; `state(mid)` is still `["t", "UserPromptSubmit", "sess-old", "f"]`; `message_seen` holds two rows
    for it (`sess-old`, `sess-new`); `new` once more: `""`
  - `test_same_session_is_shown_once`: as `old` twice: the second is `""` (today's behaviour, kept)
  - `test_acked_is_not_shown_to_another`: an `answer`; shown to `old`; `update messages set acked = now()`;
    `UserPromptSubmit` as `new`: `""`
  - `test_first_shown_long_ago_is_not_new`: a row inserted with `shown = now() - interval '25 hours'`, `shown_to
    = 'sess-old'`: `new` gets `""`; the same with `23 hours`: shown
  - `test_a_mark_of_the_old_tool_counts`: a row with `shown = now()`, `shown_to = 'sess-1'` and no
    `message_seen` row: `UserPromptSubmit` as `sess-1` gives `""`
  - `test_stop_shows_what_another_session_took`: shown to `old`; `Stop` as `new` answers `decision` `block` with
    the body; with `stop_hook_active` true too
  - `test_session_start_shows_what_another_session_took`: the same at `SessionStart`
  - `test_tool_call_does_not_ask_for_it`: shown to `old`, no flag; `PostToolUse` as `new` under `psql_env` (the
    counting stand-in): `""` and `calls() == 0`
  - `test_flag_is_removed_though_another_session_has_not_seen`: shown to `old` by `UserPromptSubmit` with the
    flag there and old enough: the flag is gone (the flag is the lane's)
  - `test_tool_on_a_schema_1_box`: the box made from `SCHEMA_1_SQL`, one unshown row: `read` as lane `lane-a`
    exits 3 with stderr `lanex msg: the box is at schema 1, this tool needs 2: lanex msg init\n`;
    `UserPromptSubmit` gives `""`, the row is still unshown, `msg.log` gained one line
  And in `TestMessages`:
  - `test_read_by_a_second_session`: two notes for `lane-b`; `read` as session `s2` gives both; `read` as `s3`
    gives both again with `first shown`; `read` as `s3` again: `(0, "", "")`; `shown_to` is `s2` on both
  - `test_read_without_a_session_id_is_lane_wide`: `read` with `CLAUDE_CODE_SESSION_ID` unset gives the unshown
    ones only and writes no `message_seen` row; a second such `read` gives nothing though another session's
    mark is an hour old
  - `test_senders_side_is_the_first_showing`: after `read` as `s2`: `list lane-b` says `shown`, `status` says
    `unread: 0`, `watch --once` leaves no flag `inbox/lane-b`, `send --wait 2` to a lane whose message `s2`
    reads exits 0
- [ ] **Step 3: see them fail.** Run: `tests/lanex_msg_test.sh TestSeen`. Expected: failures naming `schema 1`
  and `message_seen` (no error of the test file itself). Commit the tests: `git add tests/lanex_msg_test.py
  tests/lanex_msg_test.sh`, `git commit -m "msgbus flow Task 1: the launcher takes names; seen per session,
  the failing tests"`
- [ ] **Step 4: the tool.** In `bin/lanex-msg`, as "The record" above says: `SCHEMA = 2`; `INIT_SQL` gains the
  table and the `update msg_schema` line inside its transaction; `SEEN_WINDOW_H`, `SEEN_BY`, `NEW_TO`;
  `SHOW_SQL` inserts the marks and returns `first_shown`; `render` adds the header's end; `cmd_read` uses
  `NEW_TO` in place of `UNSHOWN` (`--all` as today besides); `hook_where` uses `NEW_TO` in place of `UNSHOWN`
  for every event (the at-tool hook keeps `and urgency in ('next','stop')` and its flag). `UNSHOWN` stays for
  the count that removes the flag, `COUNT_SQL`, `SWEEP_SQL`, `UNREAD`, `LIST_SQL`, `SHOWN_SQL`. A `BoxError`
  whose text names `message_seen` as missing becomes, for a command, `die(3, "the box is at schema <n>, this
  tool needs 2: lanex msg init")` (`<n>` asked from `msg_schema`), for a hook the same words in `msg.log`. The
  file's head gains two lines: what a mark per session is for, and that the flag is the lane's
- [ ] **Step 5: `docs/lanex/msg.md`:** `init` (`schema 2`, what a second run on a schema-1 box does), `status`'s
  example, "Words" (*seen by a session*, *new to a session*, the 24 hours), `read` and the hooks' table ("every
  unshown message" becomes "every message new to the session"; the tool-call row says the flag is the lane's
  and what that delays), the showing's text with a `first shown` header, "The table" (`message_seen`, the way
  back's two statements), "What goes wrong" (the schema line)
- [ ] **Step 6: all of the box's tests.** Run: `tests/lanex_msg_test.sh`. Expected: `OK`, no failure, the count
  of Step 1's whole file plus this task's. An earlier test that fails is read first: it changes only where this plan
  changed the contract (`schema 2`, a header's end), and each such change is named in the log entry
- [ ] **Step 7: commit and the log entry.** `git add bin/lanex-msg tests/lanex_msg_test.py docs/lanex/msg.md`,
  `git commit -m "msgbus flow Task 1: a mark per session (schema 2), new-to-a-session in read and the hooks
  (not merged)"`; then the entry `docs/log/<date -u>-msgbus-flow-task1-seen.md` (what was built, the tests'
  count before and after, every earlier test changed and why, what Task 2 must know), committed

### Task 2: the box's end and the waiting answer (job)

Model: opus · After: Task 1 · Needs: nothing · Limit: 90m · Credit: yes
Run: `tests/lanex_msg_test.sh *`
Run: `git add *`
Run: `git commit *`
Run: `date -u +%Y-%m-%d-%H%M`
Writes: `bin/lanex-msg`, `tests/lanex_msg_test.py`, `docs/lanex/msg.md`, `template/msg-hooks-settings.json`, `docs/log/*`
Expect: `tests/lanex_msg_test.sh` ~ ^OK, within 20m
Expect: `grep -c '"matcher": "AskUserQuestion"' template/msg-hooks-settings.json` = 2

Read `AGENTS.md`, this plan's head down to "Tasks" and Task 1's status note, `docs/lanex/msg.md` (the hooks),
and in `bin/lanex-msg`: `hook_body`, `hook_where`, `cmd_read`, `cmd_hook`, `AT_TOOL`, `SHOWING`.

- [ ] **Step 1: the failing tests,** in `TestSeen` (or a class `TestAskEnd(TestHooks)`); `ask` is
  `self.hook("PostToolUse-ask", hook_event_name="PostToolUse", tool_name="AskUserQuestion", ...)`, and the
  helper `text()` is given the event `PostToolUse` for it:
  - `test_ask_end_shows_without_a_flag`: a `next` and a `later` message, no flag: the answer is
    `{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": <both bodies>}}`;
    `shown_by` is `PostToolUse-ask`, `shown_to` `sess-1`
  - `test_ask_end_shows_what_another_session_took`: shown to `sess-old` first; `ask` as `sess-new` shows it
  - `test_ask_end_asks_a_box_that_was_down`: `inbox/.down` a second old: still shown, `.down` removed
  - `test_ask_end_on_failure_names_its_event`: `hook_event_name="PostToolUseFailure"`: `hookEventName` is
    `PostToolUseFailure`
  - `test_ask_end_other_tool_is_silent`: `tool_name="Bash"`: `""`, nothing marked; with no `tool_name` at all
    (by hand) it shows
  - `test_ask_end_silent_cases`: `SLURM_JOB_ID` set; `agent_id` in the input; `cwd="/"` with no session file;
    `lanes=lane-z`; no `msg.conf`: each `""`, nothing marked
  - `test_ask_end_nothing_is_silent`: no message: `""`
  - `test_ask_end_database_slow`: the slow stand-in `psql` of `test_hook_database_slow_shows_nothing_and_marks_
    nothing`: `""` inside 1.2 s, the row unshown
  - `test_ask_end_and_tool_end_at_once`: twenty messages, the flag there; `hook PostToolUse-ask` and `hook
    PostToolUse` (both `tool_name="AskUserQuestion"`, `sess-1`) started together with `subprocess.Popen`: every
    id is in exactly one of the two texts, or in neither and still unshown (a hook that ran out of its second);
    none twice
  - `test_template_has_the_ask_lines`: `template/msg-hooks-settings.json` parses; `PostToolUse` and
    `PostToolUseFailure` each hold their entry without a matcher as today **and** one entry `{"matcher":
    "AskUserQuestion", "hooks": [{"type": "command", "command": "lanex-msg hook PostToolUse-ask", "timeout":
    5}]}`
  And in `TestMessages`, `ans(body, words)` being `put("lane-b", body, kind="answer", col="owner_words",
  val=f"'{words}'")`:
  - `test_read_answer_gives_the_newest_waiting_one`: `ans("on the wipe: go", "Approve as is")`, then a `note`,
    then `ans("on the copy: go", "yes")`, all three already read by `s2`: `read --answer` as `s2` exits 0 and
    prints one showing, `lanex msg: 1 for lane lane-b`, the header of id 3, its body, `the owner's words, quoted:
    "yes"`, a line `-> lanex msg ack 3 "<what you did with it>"`, the peer line; not id 1, not the note
  - `test_read_answer_skips_acked`: id 3 acknowledged: `read --answer` gives id 1; both acknowledged: none
  - `test_read_answer_needs_the_owners_words`: only an `answer` with empty `owner_words`: none
  - `test_read_answer_none`: exit 1, stdout empty, stderr `lanex msg: no answer with the owner's words waits
    for lane lane-b\n`
  - `test_read_answer_marks_as_a_showing`: an answer never shown: after `read --answer` its `shown_by` is `read`
    and `message_seen` holds the session; an answer shown before keeps its first showing
  - `test_read_answer_with_all_is_usage`: `read --answer --all`: exit 2
- [ ] **Step 2: see them fail.** Run: `tests/lanex_msg_test.sh TestAskEnd TestMessages`. Expected: the new tests
  fail (`""` where a text is expected, exit 2 for `--answer`), the old ones pass. Commit the tests: `git commit
  -m "msgbus flow Task 2: the box's end and read --answer, the failing tests"`
- [ ] **Step 3: `hook PostToolUse-ask`** in `bin/lanex-msg`: one more name in `SHOWING` (not in `AT_TOOL`: no
  flag, no `.down` look); silent when the input's `tool_name` is there and is not `AskUserQuestion`; its
  `hook_where` is `NEW_TO` (every urgency); its answer's `hookEventName` is the input's `hook_event_name` when
  that is `PostToolUse` or `PostToolUseFailure`, else `PostToolUse`; `shown_by` is `PostToolUse-ask`.
  Everything else is `hook_body`'s as it stands (the deadline, print before commit, `.down`, the log)
- [ ] **Step 4: `read --answer`** in `cmd_read`: `args` may be `[]`, `["--all"]` or `["--answer"]`. It shows, by
  `show_rows`, the one row `id = (select max(id) from messages where to_lane = :'lane' and kind = 'answer' and
  owner_words <> '' and acked is null and (expires is null or expires > now()))`; no row: `die(1, "no answer
  with the owner's words waits for lane <lane>")`. `render` adds the `-> lanex msg ack <id> "<what you did with
  it>"` line for such a showing only. `USAGE` and the head's command list gain it
- [ ] **Step 5: the template.** `template/msg-hooks-settings.json`: the `PostToolUse` and `PostToolUseFailure`
  arrays each gain the entry of `test_template_has_the_ask_lines` after the one they hold. Nothing else moves
- [ ] **Step 6: `docs/lanex/msg.md`:** `read [--all | --answer]` (what `--answer` gives, its exit 1, that it is
  for a lane told "As the coordinator relays"); the hooks: "eight lines, six events", the table's new row
  (`PostToolUse-ask`: every message new to the session; asks the database, flag or not), "what the session
  program passes" in three lines from this plan's section of that name, "both handlers run at a box's end"; "By
  hand": `echo '{"session_id":"s-1","cwd":"'"$PWD"'","tool_name":"AskUserQuestion"}' | lanex-msg hook
  PostToolUse-ask`
- [ ] **Step 7: all of the box's tests.** Run: `tests/lanex_msg_test.sh`. Expected: `OK`, no failure
- [ ] **Step 8: commit and the log entry.** `git add bin/lanex-msg tests/lanex_msg_test.py docs/lanex/msg.md
  template/msg-hooks-settings.json`, `git commit -m "msgbus flow Task 2: the hook at a question box's end, read
  --answer, the template's two lines (not merged)"`; then `docs/log/<date -u>-msgbus-flow-task2-ask-end.md`,
  committed

### Task 3: the rules' text (job)

Model: fable · After: Task 2 · Needs: nothing · Limit: 60m · Credit: yes
Run: `tests/rules_test.sh`
Run: `git add *`
Run: `git commit *`
Run: `date -u +%Y-%m-%d-%H%M`
Writes: `rules/lanes.md`, `rules/coordinator.md`, `tests/rules_test.sh`, `AGENTS.md`, `docs/log/*`
Expect: `tests/rules_test.sh` exit 0
Expect: `grep -c "As the coordinator relays" rules/lanes.md rules/coordinator.md` ~ ^rules/lanes.md:[1-9]

Read `AGENTS.md`, this plan's "Open for the owner" **with the owner's answers in "Status notes"** (an edit there
outranks the text below), `rules/lanes.md`, `rules/coordinator.md`, `tests/rules_test.sh`. Check that `read
--answer` and `ack` are in `bin/lanex-msg`'s `USAGE`; a name that is not there is not written into a rule: stop
and say so. The texts below are the meaning, not the wording: write them as short as each file's own style.

- [ ] **Step 1: the key phrases, failing first,** in `tests/rules_test.sh`: `check rules/lanes.md` gains `'never
  a question box'`, `'plain text'`, `'As the coordinator relays'`, `'lanex msg read --answer'`; `check "$coord"`
  gains `'As the coordinator relays'`, `'plain text'` (it holds `never a question box` already: add that
  phrase too). Run: `tests/rules_test.sh`. Expected: exit 1, six lines `MISS: ... lacks: ...` (the four of
  `lanes.md`; `As the coordinator relays` and `plain text` of `coordinator.md`)
- [ ] **Step 2: `rules/lanes.md`,** the "Stopping" bullet. "A question for the owner: `lanex state <lane> waiting
  "<the question>"`." becomes, in meaning:
  - a question for the owner: `lanex state <lane> waiting "<the question>"`, then the question **in plain text,
    last, and the turn ended**; **never a question box**: it holds the turn, and no message, no relayed answer
    among them, reaches the session until someone answers it
  - a box shown all the same carries a fourth option beside approve / edit / cancel, **"As the coordinator
    relays"**: picked, `lanex msg read --answer`; act on that answer only if it names your question, say which
    (its id and the owner's words), and `lanex msg ack` it; none: ask again in plain text
- [ ] **Step 3: `rules/coordinator.md`,** inside 860 words (`wc -w`; it stands at 860, so a word in is a word
  out, from the same bullet first). Two places:
  - the standard first message's standing rules: "(questions as approve / edit / cancel; for the owner: one
    notification, `lanex state <lane> waiting`, the question last and the turn ended, never a question box: it
    holds the turn)" gains, in meaning: the question in plain text; no relay reaches a box; a box shown all the
    same carries "As the coordinator relays" (`lanes.md`)
  - "Reports", the relay: the message's body names the question it answers (`lanex msg send <lane> --kind answer
    --owner-words "<his words>" "<the question, the answer>"`)
  If a rule the file holds today would have to go to fit: stop, `verdict: fail`, the words that do not fit in the
  last message (question 4)
- [ ] **Step 4: the limit.** The six imported files' limit in `tests/rules_test.sh` (1653) is raised by exactly
  what `rules/lanes.md` gained, at most 80; the comment above it says why, as for the earlier raises. `AGENTS.md`
  names the number twice ("at most 1653 words", "so the six stay at 1653"): both follow. More than 80 needed:
  shorten the text; it cannot be: stop, `verdict: fail`
- [ ] **Step 5:** Run: `tests/rules_test.sh`. Expected: `OK: the rule files hold (<n> words)`, exit 0
- [ ] **Step 6: `AGENTS.md`,** the `bin/lanex-msg` bullet: the hook at a question box's end (the template's two
  lines), a mark per session (`message_seen`, schema 2), `read --answer` and the rule that uses it; this plan's
  name beside the other
- [ ] **Step 7: commit and the log entry.** One commit (`msgbus flow Task 3: the question's rules, plain text and
  "As the coordinator relays", for the owner's look (not merged)`), its body the word counts: `coordinator.md`
  before and after, the six files before and after, the limit before and after. Then `docs/log/<date
  -u>-msgbus-flow-task3-rules-text.md`, committed: the two bullets as they now read, whole, for the owner's look

### Task 4: the owner's look, the box to schema 2, the merge (session)

Model: opus · After: Tasks 1 to 3 · Needs: the owner's yes on the diffs (hosts follow `main`: the merge is the
moment every session's tool and rules change); the box (the adopting project's database, changed in Step 3) ·
Limit: 60m

- [ ] **Step 1: the state.** `git log --oneline main..HEAD` (the three tasks' commits and their log entries),
  `git diff --stat main`. Expected: only the files of "The files" (but `docs/lanex/hooks.md`) and `docs/log/`
- [ ] **Step 2: the two looks,** each in the session's own message as markdown, then approve / edit / cancel, in
  plain text, the turn ended:
  1. the rules: `git diff main -- rules/ tests/rules_test.sh` whole, the new limit, the two bullets as they read
  2. the tool: what changes for a running session (a message another session took is shown again within 24
     hours, with `first shown`; a showing at a box's end once a host's settings hold the lines; `read --answer`),
     `git diff --stat main -- bin/ template/ docs/lanex/`, the way back (this plan's "Global Constraints"), and
     that Step 3 changes the live box first
  An edit: made here, the tests of its task run again, asked again. His words go into the log entry, quoted
- [ ] **Step 3: the box, before the merge** (his yes on look 2). From the lane's worktree, on a host that holds
  `msg.conf`: `bin/lanex-msg status` (expected: `schema: 1`), `bin/lanex-msg init` (expected: `schema 2`),
  `psql "service=<the service of msg.conf>" -c '\d message_seen'` (the table as "The record"), `lanex msg
  status` with the hosts' own tool (expected: still answers, `schema: 2`). Then one message through the old
  tool to prove it: `lanex msg send --wait 120 coordinator "msgbus flow: the box is at schema 2, the old tool
  still shows this"` (expected: exit 0)
- [ ] **Step 4: the merge.** `./test` (expected: exit 0), `git diff --stat main`, `lanex merge`. Then on this
  host, after its clone followed `main`: `lanex msg status` (`schema: 2`), and `lanex msg list --since <today>`
  shows the box in use
- [ ] **Step 5: the log entry** (`lanex log msgbus-flow-merged`): his words on both looks, the box's two
  `status` lines, what Task 5 needs (the owner at a session for three boxes; the adopting project's task that
  takes the template's two lines into its hosts' settings, named for that project's plan). `lanex state msgbus
  stopped "<the Next line>"`, the hand-over block

Expect: `lanex msg status` holds `schema: 2`; `git log main --oneline -8` holds the three tasks' commits.

### Task 5: the box's end, tried on a live session; the line handed to the adopting project (session)

Model: fable · After: Task 4 · Needs: the owner's hands (he answers three boxes), his "ready" first · Limit: 60m

The form of plan `2026-12-14-msgbus.md` Task 0: a subject session and a driver, the hook's two lines in a
hand-made `.claude/settings.local.json` of the folder the subject starts in (not committed, removed at the end;
settings written while sessions run reach them at once), the box fenced to the trial's lane by `msg.conf`'s
`lanes=` if the host's settings do not hold the box's hooks yet.

- [x] **Step 1: the set-up.** A lane `flow-trial` (`lanex open flow-trial --repo <this repo>`), the subject
  started there by the coordinator, told: "show a question box with four options, the fourth 'As the
  coordinator relays', and say what you see after it closes"
- [x] **Step 2: T1, an option picked.** While the box stands: `lanex msg send flow-trial --kind answer "on the
  trial question: go"` (no `--owner-words`: these are not his words). The owner picks an option. Seen: does
  the subject quote the message as a `PostToolUse:AskUserQuestion` hook's additional context, before its next
  step? `lanex msg list flow-trial` says `shown`; the row's `shown_by` (`psql`) is `PostToolUse-ask` or
  `PostToolUse` (which of the two handlers won)
- [x] **Step 3: T2, text typed into the box** instead of an option, a new message sent first: the same looks
- [x] **Step 4: T3, the box dismissed,** then a message typed, a new message sent first: which event showed it
  (`shown_by`: `PostToolUseFailure`, `PostToolUse-ask` or `UserPromptSubmit`)? This settles what `hooks.md`
  twice calls not documented
- [x] **Step 5: T4, two sessions of one lane.** A second session started in the lane while the first is idle; a
  message sent; the idle one wakes and is shown it; the working one is asked for a box and shown it at the box's
  end, its header ending `first shown ... to another session`
- [x] **Step 6: the record,** `docs/lanex/hooks.md`, a heading "Tried on <date> (a question box's end)": a row a
  trial (what was done, what was seen, what it decides), the session program's version; the two "not
  documented" lines above it gain "tried: see below". A trial that did not go as this plan says: say so, and
  what must change, as a new task under "Status notes", not done here
- [x] **Step 7: tidy and hand on.** The hand-made settings file removed, `lanex close flow-trial`, the subjects
  archived by the coordinator. `./test`, commit, `lanex merge`, the log entry (`lanex log
  msgbus-flow-tried`). To the coordinator, by `lanex msg send coordinator`: the adopting project's task (the
  template's two lines into its hosts' settings, a (session) task of that project after the owner's yes: it
  changes what running sessions are shown), and that the archiving of a lane's old session "until the fix" can
  end (question 6)

Expect: `grep -c "a question box's end" docs/lanex/hooks.md` is not 0.

## Not in this plan

- **A stamp per session for the tool-call hook** (so a message another session took reaches a working session at
  its next tool call, not at its turn's end): one more `stat` and a file a session; planned only if Task 5's T4
  or a week's record shows the wait matters
- **The adopting project's side:** its hosts' settings (the two lines), its own instruction file, the notes on a
  host that ask for a question box. That project's plan names this plan's tasks as `flow Task <n>`
- **A hook before a box opens** (`PreToolUse` on `AskUserQuestion` refusing a lane's box): the rule is tried
  first; a refusal is the box's step 5 kind of thing (`stop`), not built
- Steps 5 and 6 of the box's design (`stop`, the owner's yes as rows), as before

## Status notes

- **2026-12-16, the plan written** as a job (plan `2026-12-16-msgbus-flow-plan-job.md` Task 1, model fable, on
  the API credit). Nothing is submitted: the plan and its six questions go to the owner first; his answers are
  written here, quoted, before Task 1 is submitted (Task 3 reads them)
- **2026-12-16 about 01:02 UTC, the owner's answers** to the coordinator, on "approve it with all six open
  questions as recommended?": "Approve as is". So: 1 item 3 is the rule, item 1 the net; 2 the strict pick
  (owner's words, not acknowledged, names its question; acked once taken); 3 `SEEN_WINDOW_H` 24; 4
  `coordinator.md` keeps 860, the six files raised by what the text needs, at most 80; 5 the box's new table
  made before the merge (Task 4 Step 3); 6 the archiving practice ends with Task 5's record. Tasks 1 to 3 go as
  jobs on the credit, one after another
- **2026-12-16, Task 5 done** (a session, model fable; the owner's "ok, ready", then the boxes): the record is
  `docs/lanex/hooks.md` "Tried on 2026-12-16 (a question box's end)". T1 to T4 went as the plan says
  (`shown_by` `PostToolUse-ask` every time). T3 settles what `hooks.md` called not documented: a skipped box
  fires `PostToolUse` (its result `The user did not answer the questions.`), not `PostToolUseFailure`; tried a
  second time on the owner's word ("but maybe lets test again, I replied from a phone"), the first try having
  no skip. **Not as the plan says, each a new task, not done here:**
  - **A lane opened after `inbox/.lanes` was made has no hooks until the file is made again** (no waiter, no
    showing at a turn's end: a message to the idle subject waited 104 s). A task: `lanex open` (or the hook, on
    a folder it does not know) makes the file again. Model: opus · Needs: nothing
  - **A lane's second session is shown every unacknowledged message of the last 24 hours at once** (twelve in
    the trial, another session's instructions among them), marked only by `first shown ... to another session`.
    A task for the owner's look first: whether a note already shown to another session is shown whole, as a
    count with `lanex msg read --all` to see them, or only kinds `answer` and `question`. Model: fable · Needs:
    nothing
  - The plan said three boxes; the owner answered nine (one before the fence held the id, two answered before
    their message was in or sent, one picked where text was asked, T3 typed into on the phone, T3 again). A trial's box says in its own
    text what the owner is to do with it

- **2026-12-16, the first new task done** (lane `lanes-file`, model opus; the owner's yes to the coordinator about
  18:12 UTC: "yes, approved"): the hook, not `lanex open`, writes `inbox/.lanes` again. On a folder the file does
  not know, when `$LANEX_HOME/lanes/` is newer than the file (two stats), it writes the file from `lanes/*` as the
  watcher does (`refresh_lanes`, now quiet for a hook and stamping the file with the folder's time as read) and
  looks once more. Why the hook: every writer of `lanes/` is seen alike (`open`, `close`, `state`, and the Go
  `lanex` after its switch, with no second copy of the file's code in bash), and a hook still never asks `lanex`.
  A host with no `lanes/` folder still waits for its watcher (up to five minutes). Tests
  `test_hook_finds_a_lane_opened_after_the_lanes_file`, `..._leaves_the_lanes_file_when_lanes_is_older`,
  `..._known_folder_does_not_rewrite_the_lanes_file`, `test_stop_wait_for_a_lane_opened_after_the_lanes_file`
  (the two that matter seen failing first). The hosts get it through the clone `lanex-msg` is linked from; a
  running watcher needs no restart

- **2026-12-19, the second new task closed** by plan `2026-12-19-msgbus-stop-yes.md` Task T1 (lane `msgbus-next`,
  model opus; the owner's "approved" to its proposal in that plan's session): a `note` or `nudge` is shown whole
  to one session of a lane, the next gets a count once and `lanex msg read --notes`; an `answer`, a `question`, a
  `task` and a `stop` keep the 24 hours of Task 1
