## 2026-12-08: `lanex` as a tool, Task 6: alive or not

On the owner's main host, model opus, lane `lanex-design`, unattended. `bin/lanex` unchanged; the Go binary is
`build/lanex`, on no path; no timer installed anywhere.

- **Built:** `lanex beat` (this host's lanes checked: boot id the same, the session's process there; the gone ones
  written `lost` with `session gone`, `host restarted` or `never started`, the claims kept; then `refs/beats/<host>`,
  a blob pushed by force, so no history grows); the same check in every writing command; the board and `--json`
  read each host's beat (`alive`, `<host> silent since <HH:MM>`); `show` prints `alive=`; the timer's units in
  `template/`
- **Tests:** `tests/go/beat_test.sh` (the ref and no commit, alive from another host, silent 10 minutes on, a beat
  3 minutes ahead neither silent nor negative, a `sleep` killed by its PID, a boot id changed, never started, another
  host's lane left alone, offline exit 3)
- **Found:** the housekeeping must fetch before it checks (on the old copy it saw nothing); a fresh beat that does
  not name a lane started after it must not count as lost: only a beat newer than the lane's `since=` does
- `./test` passes

Next block: Task 7 of the plan (the release and the launcher) in lane `lanex-design`, model sonnet: it needs the owner's yes before its first tag (a public release).
