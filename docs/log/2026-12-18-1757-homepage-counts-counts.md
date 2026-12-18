# 2026-12-18 17:57 UTC · lane homepage-counts · `jobx counts`: the queue in numbers for a status widget

Model: opus. A lane of the owner's lab project's start-page work (its plan's Task 9, the owner's approval of the
design relayed by the coordinator): a status page that can change nothing shows how many jobs wait, run and stop.

## Done

- `jobx counts`: one JSON line, `{waiting, running, queued, stopped, chains_waiting}`. Read from `gate_board`, the
  same board the gate's `list` draws, so the two never disagree: waiting is the chains held or approved part way plus
  held jobs of no chain, running and queued are jobs (the held ones aside), stopped is chains, `chains_waiting` the
  waiting chains as `lane/chain`. No command, no job or approval id, no words: the line may leave the host.
- Six tests in `tests/jobx_test.py` (a held chain, a running chain and its queued jobs, a stopped chain, a held job of
  no chain, an empty queue, nothing private in the line). `./test` passes.

## Next

The adopting project copies the new `jobx` to its board (its role) and runs the poster that sends the line on.

Next block: none in this repo; the lab's lane homepage deploys it, model opus.
