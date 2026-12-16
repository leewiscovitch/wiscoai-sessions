# 2026-12-16 · lane msgbus · the message box's flow, Task 1: stopped at Step 1 (this host cannot test the box)

Model: opus, as a job on the queue paid by the API credit (plan `docs/superpowers/plans/2026-12-16-msgbus-flow.md`
Task 1). **Nothing built, nothing committed but this entry; no box of the plan is ticked.**

## What happened

- Step 1 was made in the worktree (the launcher passes its arguments to `python3 tests/lanex_msg_test.py`, its head
  says so) and run: `tests/lanex_msg_test.sh TestBox` printed the skip line
  `skip: no PostgreSQL server programs: tests/lanex_msg_test.py not run`. As the step says: stop, `verdict: fail`.
  The change was undone, so the worktree is as the plan's commit left it.
- Why it skips: the job's host has PostgreSQL 18's client programs (`/usr/lib/postgresql/18/bin`: `psql`,
  `pg_config`, `pg_dump`...) but not the server's (`initdb`, `pg_ctl`; the package `postgresql-18` is not
  installed). `pg_config` is not on the PATH either. Not a root run (uid 1000).

## What the next run must know

- **The job needs a host with the server programs** (`initdb` and `pg_ctl` in `pg_config --bindir` or
  `/usr/lib/postgresql/*/bin`), or this host gains them (e.g. the `postgresql-18` package; the tests start their
  own throwaway cluster and need no running server). That is the owner's choice: an install on a host is outside
  the plan.
- **`tests/lanex_msg_test.sh` is mode 644 in git**, and the task's `Run:` line calls it directly
  (`tests/lanex_msg_test.sh *`): run that way it fails with `Permission denied` (exit 126). Step 1 should also set
  its executable bit (`chmod +x`, recorded by git as mode 100755), as `tests/jobx_test.sh` has. `./test` is not
  affected: it calls each file through `bash`.
