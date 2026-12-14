# 2026-12-14 · lane msgbus · the message box: Task 0, the trials by hand

Model: fable, started by the coordinator on the owner's yes to the plan. Nothing built; a hand-made settings file
and a trial folder on the main host for forty minutes, both gone again.

## Done

- **Every line the design stands on was tried** on two short subject sessions (session program 2.1.337) and is in
  `docs/lanex/hooks.md` "Tried on 2026-12-14 (the message box)", a row a trial:
  - text at a tool call (`PostToolUse`, `additionalContext`): shown after that call
  - a turn held at its end (`Stop`, `decision: block`): the turn goes on with the reason
  - text at a message and at a start: shown
  - `asyncRewake`: an idle session starts a turn within a second, the hook's text in it; nothing left behind
    when the session is archived
  - a background command also wakes its session, but shows nothing of its output
  - `lanex msg send ...` as a command's text: no prompt, no refusal (as far as today's `lanex` can show)
  - the built-in local messaging: no prompt, wakes an idle session; by the session's local name, not its title
- **The waiter:** `asyncRewake`. **The nudge:** the built-in `SendMessage` on one host, else `send_message`.
- **What later tasks must know** is under the plan's "Status notes" (Tasks 4, 5, 6).
- `./test` exit 0 (the whole run, before and after).

## Findings

- A settings file written into the start folder reaches the sessions already running there within seconds, and
  stops as fast when removed. Four other sessions called the trial's hook that way (fenced: logged, nothing
  answered).
- A subject asked by another session's message to run a `send` with `--owner-words` declined: the words were not
  said to it. The driver ran the three commands itself.
- The session program keeps `~/.claude/sessions/<pid>.json` a live session (both ids, the local name, idle or
  busy). Not documented.

## Next

The gate: the owner's yes on the record. Then Task 1 here, and the adopting project's Task 1 after Task 2.

Next block: Task 1 of plan 2026-12-14-msgbus.md (the box, `init`, `status`) in lane msgbus, model opus, once the owner has said yes to Task 0's record.
