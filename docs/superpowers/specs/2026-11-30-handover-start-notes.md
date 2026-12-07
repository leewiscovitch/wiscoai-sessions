# Notes on the hand-over start: how it meets scripted runs and the credit chat (2026-11-30)

Comments, not decisions. Written in a credit chat talk on `host-a` (model sonnet) after the owner asked for thoughts on
this repo; nothing here is approved, built or tested. Read with the design
(`2026-11-26-handover-start-design.md`) and its plan. The owner wants to pick this work up again and use Claude
(Claude Code or the credit chat) more deliberately with it.

## What the talk was about (the other repo's side)

Pausing a long piece of work (a lab project's emulator run) raised the question of resuming it in a credit chat,
a chat paid by an API credit where **one turn is one headless `claude -p` run, capped at $3, with no background
task that wakes the chat later and no pictures for the owner**. The answer in the lab repo's design note
(its `docs/superpowers/specs/2026-11-30-scripted-runs-design.md`): make long runs scripts that write a results
file and can be resumed, split a plan by model, and put checks on the scripts. This repo's hand-over start is the
other half of that: the step from one session to the next.

## Where the two meet

1. **The owner's yes at each gate is already in the design.** A chain of models (a thinking step on one model, a
   scripted run on a cheaper one) needs a successor started at the right place and model. The design's start dialog
   (`Start it`, `Start it, wait for me`, `Not now`, free text) is that gate. An automatic driver with no yes would
   spend credit unwatched: not wanted.
2. **A results file makes a better hand-over than a transcript.** The successor reads a file the last session left
   (one line per finished unit) instead of rebuilding state. The `Next:` line can name that file.
3. **The guardrail pattern is the one `tests/check` uses** (word limit, key phrases, no project names, fails the
   commit). The lab repo's check over its scripts is the same idea; it does not belong in the five imported rule
   files, which hold 1175 of 1200 words. This repo's own answer to the limit (one bullet, the procedure in a sixth
   file that is not imported: `handover-start.md`) would fit a "scripts" guideline too, if one is ever shared. A
   skill is the later learning project the design already names.

## Where they do not fit yet

- **A credit chat cannot start a session.** The design says headless sessions cannot, and a chat turn is headless.
  In a chat the fenced block stays the hand-over. A chat's own version would be something like `/next`: a new
  its own `new <name> --model <x>` with the first message; it belongs in the credit chat rework, not here. Keep the
  procedure's steps 1 to 3 and 5 to 7 neutral enough that a chat can follow the same order with its own "start"
- **The plan is mid-way.** Task 1 is done (2026-11-26). Tasks 2 to 4 (the rule, the procedure, the live runs with
  the owner there) are open; the log's `Next:` is Task 3 on opus. Decide the order against the lab's scripts work
  before either starts
- **The four-session limit on `host-a`.** A successor on a full host is queued, from seconds to over four minutes
  after a slot frees, not in order. The 90-second check should say "waiting for a free place", not "failed"
  (already in the design's "Left to whoever builds it")

## Suggestions for the next session here

- Re-read the design's table and the plan's status notes first; they are current as of 2026-11-26
- Add to Task 4's live runs one with the successor reading a **results file** the old session left, to see that
  the hand-over line plus a file is enough
- Decide whether the scripts guideline is a bullet in `working.md` plus a sixth file, or stays in each project's own
  file (the word limit says the second until a rule is dropped)
- Note for the credit chat design session: the successor start is the feature to carry over
- No rule file changed by this note; `tests/check` is unaffected
