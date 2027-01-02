# 2027-01-02 · lane jobx-wall · an ask of `jobx` behind a wall

Model: opus. From the credit plan's Task 11 in the owner's lab repo (and its plan for questions on a card, Task 1).

## Done

- `bin/jobx`: the settings `ask_wall` (words before an ask's `claude`; none: as before), `ask_login`, `ask_env`, and `jobx ask --walled` for a
  caller that must have it. The head's "An ask's wall" says each rule and why
- The login goes in by a pipe Claude Code reads once (`CLAUDE_CODE_OAUTH_TOKEN_FILE_DESCRIPTOR`), the access token alone; on the credit the key,
  the same way. Undocumented names, in 2.1.341 and 2.1.358: one that goes ends the ask, never the wall
- What the queue and the lanes say is written down before the run: nothing behind the wall can ask them

## Found

- A reviewer (fable, cold, with a shell behind the wall) wrote into the run's own output through `/proc/<pid>/fd`: a pipe is open the same way. So
  a walled run's record sets no usage limit, tells the ledger nothing but a cost between 0 and the budget, and an exit but 0 or 1 is no result
- Not closed: the network is whole behind the wall

Checked: every `tests/*_test.sh` (`jobx_test.py` in six parts side by side), the new tests failing on the code before; two real asks on a machine with
`bwrap`, Slurm a stand-in. Not run: a real ask as a Slurm job (the lab's role run comes first); the key by the pipe on the credit (no live key).

Next: the lab's role run on its job runner, in the lab's lane cards-page, model opus.
