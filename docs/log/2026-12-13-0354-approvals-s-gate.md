# 2026-12-13 · lane approvals-s · `jobx gate` (the lab's approvals plan, Task 7)

Model: opus, on the owner's admin host. The lab repo's plan `2026-12-12-approvals.md` Task 7; design part 5 "The gate
on the board".

## Done

- `jobx gate`: one JSON request on its input, one JSON answer (`ok`, `code`, `said`, the verb's fields). Verbs
  `list` (the chains in the queue with their tasks' head and lines and their jobs, the sizes an approval may have now
  with their words, the jobs of no chain, the approvals log's last lines: what a board page draws without parsing a
  plan), `show`, `approve`, `cancel`, `token`. Every verb but `token` needs `from` in `gate_clients`; `approve` and
  `cancel` act only on what waits for the owner now, by the id `list` gave (a hash of the chain, its fingerprint and
  the jobs held now), through `cmd_approve` / `cmd_cancel` with `via` `screen` or `button` and `from` in the
  approvals log; at most one in 5 s and 30 a UTC day, under a lock. One-time tokens (root's files named by the
  token's hash, taken by `sudo mv` into `used/`) for a notification's button; refused through sudo
- The index keeps `submitted` (UTC) per job, for the page's card
- 33 tests (`-k test_gate`); one fable reviewer: no critical finding, six fixed with tests (the rate raced and
  failed open on an unreadable log; an all-digit chain name read as a job; two submissions of one name; a user's
  hold counted as the owner's; `token` refused for one user name only; odd bytes gave a traceback)

## Left

- The approval id is the gate's own until the manifest (the lab plan's Task 5) gives one
- A stop settled elsewhere still shows as stopped (no "settled" mark): for Task 8 or later
- The destroy and standing-rule counts on a card need Tasks 5 and 6

Next: the lab plan's Task 8 (the page), in the lab repo's lane approvals.

## Afterwards (the board, 04:10 UTC)

- Live, `list` showed the earlier runs of the same chain (121-126) beside the held one (130-132) in each task's
  jobs: the index now keeps a `submission` per submit (an answer keeps it), and `list` shows that submission's
  jobs only; an older index without it: the jobs from the first one in the queue on
