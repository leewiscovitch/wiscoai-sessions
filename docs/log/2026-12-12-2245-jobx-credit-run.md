# 2026-12-12 22:45 UTC · lane jobx-credit-s · `jobx run` on the credit: the run's side (lab plan Task 7)

Model: opus, started by the coordinator with the owner's yes (2026-12-12: run Task 7 now). The lab repo's lane
`jobx-credit` owns the plan (`docs/superpowers/plans/2026-12-12-jobx-credit.md`); this lane is its half here.

## Done (`bin/jobx`, tests first, seen failing: 19 of the 21 new tests, then 4 of the reviewer's 5)

- **Who tries:** a claude job with a `credit` block, a wish that is not `no`, a budget for its model and its
  `<key>.credit.json`; then `yes`, or `credit.try_all`, or its model in `credit.models`.
- **Reserve** between the claims and the gate: `credit.reserve` + `jobs <budget> --what <lane>:<task>#<job>
  --model <m> --asked|--default`, under `credit.timeout_seconds` (15). An id: `--settings <key>.credit.json`,
  `paid by the credit (reservation <id>, $3.00 held)`. Exit 6, 5, anything else, a timeout, no id: `<key>.json`
  with the spec's line; 7 says nothing. A job put back for a claim reserved nothing.
- **Settle** after the run (`<id> <usd> --model <m> --what ...`); killed or no result: at its budget; a
  reservation never used (the gate refused, `Not before:`) at 0, in `go()`'s `finally`. A failed settle goes to
  `state_dir/credit-unsettled` and is settled before the next job's reserve.
- **Refused by the API** (by `api_error_status`/`_type` first, then `credit.refusal_words` for money,
  `credit.key_refusal_words` for the key): settled at what it reports, `credit.exhausted "<line>"` for money only,
  then once on the plan: `--resume <session> -p "go on with the task"` with turns, from the start (a new session)
  with none, in what is left of the limit. While the owner's pause or the plan's usage limit stands: put back to
  its end when nothing began (no turns, no open gate), else a stop. A second refusal is a miss.
- **The ledger:** `paid` (`credit`|`plan`) per line, a changed-over run two lines (the plan's share = the
  resumed session's sum less the first). `show`/`history`: `$0.15 credit`, `$0.05 credit + $0.25 plan`.
- **The day's cap** sums the `plan` lines only and **only warns:** `submit` holds nothing for it, `run` defers
  nothing; once a UTC day a hook line `cap <day> $<booked> of $<cap>` and `state_dir/cap-asked`, shown by `queue
  --needs-owner` (and `--needs-lee`). **`jobx pause --words "..." [--until <time>]`** (to the next UTC midnight)
  and **`jobx resume --words "..."`**: refused inside a job, the words in the ledger; while paused a claude job on
  the plan puts itself back to the pause's end; credit and script jobs run.
- `jobx run` refuses any `ANTHROPIC_` variable before anything (names only in the message).
- A job on the credit does not look at `limit`; an opus job that wanted the plan still waits.

## The reviewer (fable, given the two tasks' diff and the spec's "The key on the board", cold)

Fixed, test first: words to an `ssh` command are `shlex.quote`d (the API's line reached `admin`'s shell);
`credit_cmd`'s own error is 126, and a kept settle is dropped only for the ledger's "already settled" / "no
reservation" (exit 2 alone could be a usage error); kept lines are checked (id, what, amount) and rewritten
through a temporary file; the settle and its record run with SIGTERM held off, `settled` set after; the
change-over waits for the pause too; a usage-limit text writes `limit` only for a plan run; a killed run is booked
at its budget even with a readable result (as before); the plan's share is never below 0; the first run's
`claude.json` is kept as `claude.credit.json`.

Answered, not changed (for the lab's Task 8 and the status note): a job runs as the user who holds the vault, so
it could run `claude --settings /etc/jobx/rules/<key>.credit.json` or `labx-credit settle|exhausted` itself, and
write `state_dir`'s files (`pause`, `limit`, `cap-asked`, `credit-unsettled`): a fence, as the design says; the
lab's `jobx_deny` should gain `Bash(*labx-credit*)` and `Bash(*.credit.json*)` beside the key's lines. A user
`~/.claude/settings.json` with `apiKeyHelper` or an `env` block is not checked by `jobx` (role `api_credit`'s guard
covers it on the board). A reserve that times out after the ledger took it, and a key refusal (no stamp: each
later job tries and changes over), stay open; `labx-credit status` lists a stale reservation.

## Worth knowing

- With no `credit` block nothing changes for a job but the day cap (it warns now) and `show`'s cost, which says
  `plan`. `test_no_credit_block_runs_as_today` pins the order of calls and the rules file.
- **Open from Task 1:** a bad key takes about 249 s to fail (retries); the second run gets what is left of the
  limit. Watching the stream for the first 401 is not built.
