## 2026-12-10: chains with gates, the design and the plan

Lane `chains`, model fable; started by the coordinator on the owner's yes, his words quoted in the first message.
Design and plan only: no script, rule file or host was changed.

- **The design** (`docs/superpowers/specs/2026-12-10-chains-design.md`), approved by the owner ("approved!"): a
  chain is a run of a plan's tasks named by one `Chain:` line; each segment carries a `Limit:` and check lines
  (`Start:`, `Expect:`, `Judge:` with an outer bound, `Allowed:`, `Ask:`, `Not before:`); a script,
  `bin/lanex-chain`, decides pass or miss, not the session; one approval by a fingerprint of the chain's text and
  the scripts its checks call; a stop sets the lane `waiting`, writes a log entry, notifies once, and only the
  owner's recorded words move the chain on. The chain is kept apart from what runs it (the engines): one
  session; a subagent per segment; a runner on the main host; the Go `tick`; a batch scheduler
- **From the owner on the way** (relayed by the coordinator, quoted in the design): the session program stays
  the driver and may judge where a check allows it; a real batch scheduler is the next phase, after this works
  without one; the words (task, job, step, segment) are settled later: the design's open table
- **Where the design differs from the coordinator's first answer:** a session never changes a later segment's
  expectations after a judged call; a later check names the earlier value (`{2.size}`), anything else stops
- **A reviewer read the draft as its builder** and found eight gaps, all folded in: a stopped chain approved
  anew keeps the passes of unchanged segments; the limit's clock starts anew at the owner's answer; the files a
  check calls go into the fingerprint; who notifies; where a chain is approved; which refusals are stops; one
  host per chain until the board carries the record
- **The plan** (`docs/superpowers/plans/2026-12-10-chains.md`), nine tasks: the reader and `show` (1), the
  pass-or-stop path (2), judgement and the owner's answers (3), `OVER` in the watch (4), `rules/chains.md` with
  its text (5), a first chain with the owner on throw-away work (6), the two trials (7, 8), the runner (9).
  Tasks 6, 8 and 9 need the owner
- **The lanex plan** has a status note: what its Tasks 11, 14, 16, 17 and 18 take over. `docs/lanex/` unchanged
- **Not enforced until then:** the cost cap (`Cap:`), until the lanex plan's Task 14 can read a session's cost
- `./test` exit 0

Next block: Task 1 of plan `2026-12-10-chains.md` (the plan's reader, the fingerprint and `show`) in lane `chains`, model sonnet.
