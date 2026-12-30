# lanes-list: the watcher asks the board once, not once a lane

**Done.** `lanex lanes` prints lane, worktree and state for every lane in one call; `lanex-msg`'s watcher uses it on a
host whose board is elsewhere.

**Why.** There, `lanex` is an SSH login to the board's host. Every five minutes the watcher asked `lanex` and then
`lanex show` for each lane: with 58 lanes about 16,700 logins a day, over half of all the lines in that host's journal,
growing with every lane. Now it is 288 a day, whatever the number of lanes.

**Also.** A board that can't be reached no longer empties `inbox/.lanes`: the file stays as it was. A `lanex` without
`lanes` (exit 2) is still asked lane by lane, so the two hosts need not be updated together.

**Left.** The Go `lanex` has no `lanes` yet (`docs/lanex/commands.md`).

**Found.** `tests/lanex_msg_test.py`'s hook tests fail at random on a busy host (load near 20), main's as well as this
branch's when run side by side: a hook answers within a second or not at all. Different tests each time.

Checked: the three new watcher tests and the `lanes` test, failing before; `TestWatch` whole; every other test file, the
Go build and `go test`. Not run: `./test` in one clean pass (the hook tests above; each failed one passes when run again
or fails on main too); `tests/go/*_test.sh` (no Go code changed).

Next block: none planned.
