## 2026-12-08: `lanex` as a tool, Task 2: the store

On the owner's main host, model opus, lane `lanex-design`, started by the coordinator on the owner's yes
(~08:00, "Go toolchain role on admin, then the next lanex plan tasks"). Unattended. `bin/lanex` unchanged; the Go
binary is `build/lanex`, on no path.

- **Go first:** the adopting project's role installs Go 1.27.4 (its own lane, merged and closed); `go.mod` names
  the same
- **Built:** `go.mod`, `cmd/lanex`, `internal/{exit,gitx,kv,board,lanes}`: the write step (fetch, check, commit,
  push, retried), reads with the fallback and the `board as of` line, `lanex setup`, `claim` (with `--any`,
  `--for`, `--lane`, reservations), `list`. `./test` builds and runs `go vet`, `go test`, `tests/go/*_test.sh`
  when `go` is there
- **Tests:** `tests/go/lib.sh` (the plan's helpers), `tests/go/store_test.sh`: setup, the race for real (a test
  seam, `LANEX_BEFORE_PUSH`, now in the contract; and two claims at once, five times), offline read and write, a
  retry on another file, a newer format refused
- **Found:** two pushes at one moment to a bare repo are refused as `[remote rejected] (incorrect old value)`, not
  as a non-fast-forward: retried as the primary having moved
- **The reviewer** (a subagent on `write.go` against format.md's write step) found three faults, fixed and tested:
  a push cut by its timeout can still land (now watched 15 s); a failed write's commit stayed in the clone and
  showed offline (now reset to `refs/lanex/fetched`); an untracked file stopped every checkout (cleaned first). A
  fourth, for Task 8: a primary switch seen by only one remote can split the board
- format.md, commands.md, AGENTS.md updated; the plan's status notes say what later tasks must know. `./test` passes

Next block: Task 3 of the plan (the old commands on the store) in lane `lanex-design`, model opus.
