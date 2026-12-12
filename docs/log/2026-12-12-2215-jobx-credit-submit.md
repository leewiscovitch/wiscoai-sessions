# 2026-12-12 22:15 UTC · lane jobx-credit-s · `jobx submit` on the credit: the submit's side (lab plan Task 6)

Model: sonnet, started by the coordinator with the owner's yes (2026-12-12: run Task 6 now). The lab repo's lane
`jobx-credit` owns the plan (`docs/superpowers/plans/2026-12-12-jobx-credit.md`); this lane is its half in this repo.

## Done (`bin/jobx`, tests first, seen failing)

- **`Credit: yes` / `Credit: no`** on a task's head line, read beside `Model:` (its own line or joined by ` · `);
  another word is refused at submit (exit 2, also for a whole chain, before any job is submitted).
- **`jobx submit ... --credit` / `--plan`** (a task or a chain; both together: exit 2). A script's own arguments
  are untouched (the flags are not read after `--script`).
- **What a job wants** is kept in `<key>.job.json` as `credit`: `no` (`Credit: no` or `--plan`, wins over
  everything), `yes` (`Credit: yes` or `--credit`), else `default`. `jobx show` prints `credit: <word>`.
- **A `credit` block in the settings:** every claude job gets a second rules file `<key>.credit.json` = `<key>.json`
  plus `apiKeyHelper` = the block's `key_helper`, written root's by the same `put_root`. A block without a
  `key_helper` is refused (exit 3, nothing submitted). Script jobs get none. `jobx answer` (a job anew under a new
  key) writes both files for the new key too.
- **With no `credit` block** one rules file, as before: `test_no_credit_block_one_file_as_today` lists the rules
  folder (`<key>.json`, `.job.json`, `.sh` only); the 98 older tests pass unchanged (the plan's Expect line).
- `tests/lanex_chain_test.sh`: a `Credit:` line, and a changed word, change the chain's fingerprint.
- `README.md`, `AGENTS.md`, the head of `bin/jobx` (usage, the rule, the setting).

## Worth knowing

- **The fingerprint test could not be seen failing:** `lanex-chain` already hashes the whole text of a task, so a
  `Credit:` line was covered from the start; the test pins it. No change to `bin/lanex-chain` (its reader ignores the
  word; `jobx` reads it).
- The `credit` field in `.job.json` is written even without a block (the wish is recorded; the run's side, Task 7,
  decides what a missing block means: the plan).
- `./test` takes about 6 minutes here; `tests/lanex_chain_test.sh` alone is 6 of them on a loaded host.

## Next

Task 7 of the lab's plan (the run's side: reserve, settle, the two files at `jobx run`), model opus, lane
`jobx-credit`, once the owner says.
