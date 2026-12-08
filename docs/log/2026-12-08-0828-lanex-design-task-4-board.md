## 2026-12-08: `lanex` as a tool, Task 4: the board

On the owner's main host, model opus (the task's line says sonnet; run in this opus lane, unattended), lane
`lanex-design`. `bin/lanex` unchanged; the Go binary is `build/lanex`, on no path.

- **Built:** `lanex`, `lanex --wide`, `lanex --json` from one snapshot of the board: the six columns fitted to the
  terminal (`$COLUMNS`, else 80), cut by display cells with `…` and never inside a character, every lane one line
  at 40 columns, the order of commands.md, the owner's claims as `held` rows, the questions, free and reserved
  things; the JSON with every key of the contract
- **Tests:** `tests/go/board_test.sh` (the spec's board exactly, `cut_80`, `no_tty`, `narrow_40`, `--wide`, a
  multi-byte note, `--json`'s keys and order, odd values, an age ahead of the clock); Go's `fit_test.go`
  (`cut_multibyte`, `Fit`)
- **Found:** the spec's example board is 89 cells wide, so at 80 its `console` line is cut; the contract now says
  so and the cut order of the columns. The reasons are a first version that Task 10 extends
- `./test` passes

Next block: Task 5 of the plan (the session reports itself, the hooks) in lane `lanex-design`, model opus.
