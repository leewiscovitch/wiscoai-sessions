# 2026-12-13 · lane chain-speed · `lanex-chain` cheaper, its test 3m11 → 43 s

Model: opus. The owner's ask, relayed by the coordinator: "why not handle lanex_chain_test now?" (left by
stability-1: "making `lanex-chain` cheaper is left").

## Measured first

- `tests/lanex_chain_test.sh`, idle (load 1.6, 4 cores): **3m11** (user 1m27, sys 2m16). 192 s of it inside
  about 360 `lanex-chain` calls (approve 94, begin 106, end 74, show 60, the rest few)
- One call, the fixture plan: `show` 260 ms (80 forks, 38 execs), `approve` 480 ms (146 / 67), `begin` 700 ms
  (196 / 114), `end` 780 ms (226 / 143). No sleeps, no git beyond one `rev-parse`: the time was forks, a `$(...)`
  or a pipe per small step (each a few ms, much more under load)
- Where: `$(now)` and `$(oneline ...)` on every history line and every record key (`printf | tr`), `awk` per number
  compared (a Judge: line is parsed at every read), `files_of` (a `tr | while | sort` pipeline), `sed` + one
  `sha256sum | cut` per segment and per file, `lanex show | sed | head`, `date` per time, `mkdir -p`/`rm -f` per
  write and check, `$(seg_index)`, `$(trim)`, `sort -u | wc -l` for the models

## Done

- `bin/lanex-chain`: the helpers set variables instead of printing (no subshell); the clock and its formatting
  are bash's `printf '%(...)T'`, a time it wrote itself is read by arithmetic (days from the civil date, any other
  still by `date`); numbers compared in bash (more than 15 significant digits still by awk, so the answer is
  awk's); the words of a check split in bash; every file hashed in one `sha256sum`, every segment in a second, the
  chain in a third (a file it cannot read is hashed alone, as before); `lanex show` read in bash; a FIFO per check
  (no `rm`); `mkdir -p` only when the folder is missing
- Same behaviour: the fingerprints are the same on all 31 chains of this repo's and the lab repo's plans and on a
  plan of edge cases (ticked boxes, tabs, unicode, fences, a file with a space, a glob, an unreadable one, a
  symlink); `num_le` agrees with awk on 3,961 pairs; the epoch with `date` on 3,000 times and the leap days; a
  scripted run (29 commands: approve, begin, judged end, answer, accept, Ask:, stop, cancel, Not before:, status)
  gives byte-equal output, exit codes, records, histories and lane calls against the old script. One change on
  purpose: a time the record cannot read now ends the run with exit 3, as the head always said (some places went
  on with an empty value before)
- After: `show` 120 ms (11 forks), `approve` 145 ms (27), `begin` 185 ms (35), `end` 225 ms (41)
- `tests/lanex_chain_test.sh`: `has`, `rec` and `calls` in bash; shared fixtures (`snap_save`/`snap_load`: the
  chain approved, Task 2 begun, Task 3 ready are made once and copied after); the 21 independent test forms run
  side by side (`form_bg`, each in a scratch of its own; a miss there still fails the test, checked by one made
  to fail)
- **The test: 3m11 → 43 s idle** (load 1.4); under 8 busy loops (load 4.5 → 11) 1m47, passing; its CPU time
  3m43 → 48 s (the old one took 3m48 at load 5, stability-1's trace)

`lanex-chain` on hosts follows main: live once merged. The job runner gets it when the project's role for it next
runs; nothing was deployed from this lane.

Next: nothing planned.
