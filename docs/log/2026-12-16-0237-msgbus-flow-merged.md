# 2026-12-16 · lane msgbus · the message box's flow, Task 4: the owner's look, the box to schema 2, the merge

Model: opus, a session on the host that holds `msg.conf` (plan `docs/superpowers/plans/2026-12-16-msgbus-flow.md`
Task 4).

## The owner's look

- **Step 1:** `git log --oneline main..HEAD`: the nine commits of Tasks 1 to 3 (their log entries included);
  `git diff --stat main`: only the files of "The files" and `docs/log/`. `main` had not moved since the plan.
- **Step 2, the two looks** were put to the owner in this session's message as plain text (the rules' diff whole
  with the limit 1653 → 1733; the tool: the re-showing within 24 hours with `first shown`, the box's end once a
  host's settings hold the two lines, `read --answer`, the stat, the way back, Step 3 before the merge; the count
  of messages a running session would be shown again at once: at most 8 to the coordinator, 1 or 2 to four
  other lanes). The question went as `lanex state msgbus waiting` and one notification; the coordinator put it
  to the owner and relayed his answer as message 148 (`--kind answer --owner-words`): **both looks, "Approve as
  is"** (the owner, 2026-12-16 about 02:36 UTC, to the coordinator, in its question box: "msgbus Task 4: approve
  both looks as they are (rules text with the limit raised to 1733 words; the tool change with the live box moved
  to schema 2 before the merge)?" = "Approve as is"). The session checked it in the coordinator's transcript
  before acting (the relay's text said "~02:40", its row was sent 02:36:23), then acknowledged 148.
- No edit, so no task's tests ran again.

## The box (Step 3, before the merge)

- `bin/lanex-msg status` (the lane's tool): `schema: 1`. `bin/lanex-msg init`: `schema 2`, exit 0.
- `\d message_seen`: `message_id bigint`, `session text` (check `session <> ''`), `seen timestamptz default
  now()`, `seen_by text`; primary key `(message_id, session)`; foreign key to `messages(id)`.
- `lanex msg status` with the host's own (old) tool: `database: reachable`, `schema: 2`.
- The proof: `lanex msg send --wait 120 coordinator "msgbus flow: the box is at schema 2, the old tool still
  shows this"`: message 149, exit 0, shown 02:37:00 UTC by the coordinator's `Stop` hook.

## The merge (Step 4)

- **`./test`, first run** (02:36 to 03:00 UTC, load up to 9): exit 1. 26 test files passed, one failed:
  `tests/lanex_msg_test.sh`, `TestMessages.test_read_two_at_once`. It also failed three times alone.
- **Why:** the test (from the first msgbus plan) has two *different* sessions (`r0`, `r1`) read 20 messages at
  once and wants each message once between them. Since Task 1 a message shown to one session is new to the
  lane's other sessions (24 hours, unacknowledged), so when the two reads do not overlap, both sessions are
  shown all 20, as the contract says. It held in Task 2's job run only because the reads overlapped there (the
  row lock, `skip locked`). The tool is right; the test's assertion was from schema 1.
- **The fix, in the test only** (no change to the tool or rules the owner approved): two reads by one session
  at once: each message exactly once (the old assertion; holds overlapping or not); two sessions at once: no
  message twice to either, none lost. Alone: OK three times.
- **The check after the fix:** only `tests/lanex_msg_test.py` changed since the first run, whose other 26 test
  files passed on the same tree, so the whole `tests/lanex_msg_test.sh` and `tests/no_lab_values_test.sh` ran
  again (not all of `./test`, 24 minutes at this load): see "The checks". This repo has no `.lanex/check`:
  `lanex merge` runs no tests itself.

## What Task 5 needs

- **The owner at a session for three boxes** (Task 5, model fable, his "ready" first): the trial lane
  `flow-trial`, the hook's two lines in a hand-made `.claude/settings.local.json`.
- **The adopting project's task:** the template's two new lines (`"matcher": "AskUserQuestion"`, `lanex-msg hook
  PostToolUse-ask`, under `PostToolUse` and `PostToolUseFailure`) into its hosts' settings, a (session) task of
  that project's plan after the owner's yes; until then no host shows a message at a box's end. Task 5's last
  step hands it to the coordinator.
- The archiving of a lane's old session "until the fix" ends with Task 5's record (the owner's answer to question 6).

## The checks

- `tests/lanex_msg_test.sh`, after the fix: `Ran 133 tests in 205.468s`, `OK`, exit 0.
- `tests/no_lab_values_test.sh`: `OK: no lab value`, exit 0.
- `./test`'s first run, the 26 other test files (the rules test at 1733 words, jobx, docsx, lanex's, the Go ones):
  `pass`, on the same tree but the one test.

## Next

Task 5 (a session, model fable, the owner's hands for three boxes and his "ready" first): the box's end tried on
a live session, the record in `docs/lanex/hooks.md`, the line handed to the adopting project. The lane holds
nothing; nothing is only on a host; the live box is at schema 2.
