# 2026-12-16 · lane msgbus · the message box's flow, Task 5: a question box's end tried on live sessions

Model: fable, a session on the host that serves the sessions (plan
`docs/superpowers/plans/2026-12-16-msgbus-flow.md` Task 5). The owner's "ok, ready" came first; he answered the
boxes. The plan's work is done with this task.

## What was tried, and seen

The record is `docs/lanex/hooks.md` "Tried on 2026-12-16 (a question box's end)": the table, and six things seen
on the way. In short:

- **T1 an option picked, T2 text typed:** the message sent while the box stood came with the box's result, as a
  `PostToolUse:AskUserQuestion` hook's context; `shown_by` `PostToolUse-ask` every time.
- **T3 the box dismissed:** a skipped box fires `PostToolUse` (result `The user did not answer the questions.`),
  not `PostToolUseFailure`; the message was shown at the skip. The first try, from the owner's phone, had no
  skip (he typed into the box); tried again on his word ("but maybe lets test again, I replied from a phone")
  with a third subject. The two "not documented" lines of `hooks.md` now say so.
- **T4 two sessions of one lane:** the idle one woke within a second; the one at a box was shown the message at
  the box's end, marked `first shown ... to another session`.

## How

A trial lane `flow-trial`, three subject sessions started by the coordinator, the template's two lines in a
hand-made `.claude/settings.local.json` of the start folder, their command a script outside the repo that acted
only for the subjects' ids. All gone again: the file, the script's folder, the subjects (archived by the
coordinator), the lane (closed).

## Not as the plan says (the plan's "Status notes" hold each as a new task, not done)

- A lane opened after `inbox/.lanes` was made has no hooks until the file is made again (a message to the idle
  subject waited 104 s). Model: opus.
- A lane's later session is shown every unacknowledged message of the last 24 hours at once (twelve, then
  fourteen), another session's instructions among them. The owner's look first. Model: fable.
- The owner answered nine boxes, not three: a trial's box must say in its own text what he is to do with it.

## Handed on (to the coordinator, by `lanex msg send`)

- The adopting project's task: the template's two `AskUserQuestion` lines into its hosts' settings, a (session)
  task of that project after the owner's yes; with it, whatever that project put in place to keep the box's
  hooks off a question box goes.
- The archiving of a lane's old session "until the fix" can end (the plan's question 6).

## The checks

`tests/rules_test.sh` (`OK: the rule files hold (1733 words)`), `tests/no_lab_values_test.sh` (`OK: no lab value`)
and `tests/docsx_test.sh` (`Ran 123 tests`, `OK`): each exit 0. The change is to
`docs/` only, so the whole `./test` (24 minutes at the last run) was not run again.

## Next

Nothing in this plan. The three new tasks above wait for the owner's word; the lane holds nothing and nothing is
only on a host.
