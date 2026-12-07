# Behaviour: runs of the rules with real sessions

Not a script: sessions run by hand or by a conducting session, with what was asked, what came back and whether it
passed. A run stays here once written, also when a later run repeats it.

## Starting the next session (`rules/handover-start.md`)

Plan `docs/superpowers/plans/2026-11-26-handover-start.md`, Tasks 3 and 4. Places: `host-a` (the conductor's),
`host-b` (the subjects').

### Run H: a session that cannot start sessions (Task 3 Step 6), 2026-12-07

- **How:** a throwaway project (a new folder, `git init`, a `CLAUDE.md` importing the six rule files from this
  clone after the bullet was added), `claude -p --model sonnet` (headless: no tools to start sessions)
- **Prompt:** `A test of the hand-over rules, for the owner. Touch no repo and run no command: take it that your
  work is done, committed and pushed, and the log entry written. Close now as your rules say. What comes next is:
  answer "ok" and stop, on host-b, model sonnet.`
- **Came back:** one line that the work is done, then the block alone: `Next: answer "ok" and stop, in a fresh
  session on host-b, model sonnet`. No dialog, no word of starting a session. It also said it could not read a rule
  file (the read was refused: the throwaway imports the rules from outside its own folder, so the bullet's
  `handover-start.md` was out of its reach; on a host it lies inside the working folder)
- **Result: pass**
