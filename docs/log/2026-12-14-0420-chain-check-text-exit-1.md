# 2026-12-14 04:20 UTC · lane chain-check · `= text`, `in`, `~` checks judge the output (exit 1 is no miss)

Model: sonnet. Fault: chain docs-headers, Task 6 `Expect: \`grep -c ... .docsx-known\` = 0`: `grep -c` with no match
prints `0` and exits 1; `lanex-chain` read "saw exit 1" and stopped, though the work was right.

## Done

- `bin/lanex-chain` `run_check`: for `= text`, `in a..b` and `~ regex` a command that exits 0 or 1 is judged by its
  output; exit 2 and up (grep's missing file) stays a miss; `exit N` checks unchanged. A named check's value is
  recorded for exit 0 or 1.
- `rules/chains.md`: the check line says so; a line in "The coordinator" (the owner, 2026-12-13: "rule ok"): a task
  that stopped on a tools or environment fault before any work ran is fixed and run again by the coordinator, the
  approval words quoting the reason, the owner told after; a task whose work ran and missed a check waits. Cap of the
  file raised 500 to 600 words (`tests/rules_test.sh`, `AGENTS.md`).
- `tests/lanex_chain_test.sh`: `grep -c` no match `= 0` holds; `grep -c` on a missing file misses (`saw exit 2`);
  `printf 0; exit 1` holds; `printf 3; exit 1` against `= 0` misses.

Next: deploy to the job runner, then push the two stuck commits of job 213 (same lane's steps 3 and 4).
