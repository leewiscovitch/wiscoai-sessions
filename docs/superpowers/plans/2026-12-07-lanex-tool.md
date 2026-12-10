# `lanex` as a tool: Implementation Plan

> **For agentic workers:** one task per fresh session, in the lane and on the model its lines name (the owner's
> rule; no subagent per task, a reviewer subagent only where a task asks for one). Steps use checkbox (`- [ ]`)
> syntax. Write what happened, and what the next tasks must know, under "Status notes" before the session ends.
> Read the spec's sections your task names, not the whole spec.

**Goal:** `lanex` becomes one Go binary over a board kept in a git repo: a lane's whole life as commands, state
reported by hooks, liveness, lending and reservations, a queue with reasons, and a dispatcher that starts released
work inside limits.

**Architecture:** The board is a git repo of `key=value` files; every write is fetch, check, commit, push to one
primary remote, redone when the push is refused. The binary calls `git` by its command and is specified by two
contract documents and by shell tests that run whatever `lanex` is given, so another implementation can replace
it. Hosts get the binary as a release through a bash launcher in the clone; today's script stays in place until
one switch moment.

**Tech Stack:** Go (standard library; one TUI library, only in `internal/ui`), git, bash for the launcher, the
hooks' glue and every behaviour test, the hosting service's CI for releases.

**Spec:** `docs/superpowers/specs/2026-12-07-lanex-tool-design.md` (approved by the owner 2026-12-07)

## Global Constraints

- **No value of any lab** in this repo: neutral names in code, tests and docs (`host-a`, `pool1`, "the owner").
  `tests/no_lab_values_test.sh` guards it. The module path is this repo's own path on the hosting service, the
  one name that test allows
- **`bin/lanex` stays today's bash script until Task 9.** Hosts follow `main` and link to it: until the switch
  the Go binary is built to `build/lanex` (ignored by git) and never put on a path
- **The contract first:** a change to a command or a file of the board changes `docs/lanex/commands.md` or
  `docs/lanex/format.md` in the same commit
- **Exit codes**, every command: 0 done, 1 refused (held, not ready, dirty, a conflict, a failed check), 2 usage
  or an unknown name, 3 its own state failed (the board out of reach, git failed)
- **The nine old commands** (`claim`, `release`, `list`, `open`, `state`, `show`, `merge`, `close`, `log`) keep
  their arguments, messages and exit codes
- **git by its command**, every call under a timeout (5 s a fetch, to start from); the write step tries 5 times
- **Behaviour is tested in shell** (`tests/go/*_test.sh` until Task 9, then `tests/*_test.sh`), against
  `${LANEX_BIN:-build/lanex}` and throw-away repos; Go's own tests (`go test ./...`) only for what is inside
  (parsing, the width fitting, the reasons). `./test` runs both when a Go toolchain is there
- **Seams for tests, part of the contract:** `LANEX_HOME`, `LANEX_LANE` (as today), `LANEX_HOST` (the host's
  name), `LANEX_BOOT_ID`, `LANEX_NOW` (the clock, RFC 3339), `LANEX_RELEASE_URL`, `COLUMNS`
- A value never holds a newline (turned into a space on the way in, as today); names match
  `^[a-z0-9][a-z0-9-]*$`
- A claim is never freed by a timer; a session is never started for a held lane or one that needs `owner`
- Each session ends as `sessions.md` says: `./test` passes, `shellcheck` and `gofmt -l` are clean, `git diff
  --stat`, commit, `lanex merge`, a log entry (`lanex log <slug>`)
- Rule files: the six together at most 1625 words, `handover-start.md` at most 560 (`tests/rules_test.sh`); a
  task that changes them stays inside, or asks the owner for the new number

## Review Focus

What the spec implies and a person will meet; each has its test in the task named:

1. **Two hosts write at the same moment** (a claim, a start of one lane): exactly one wins, the other is told
   who holds it; never both, never neither. Task 2 (`race_claim`), Task 11 (`race_start`)
2. **A text with `=`, quotes, a newline, or wider than the screen** in a task, note or question: stored and
   shown whole in `--wide`, cut cleanly (no broken multi-byte character) on the board. Task 3 (`odd_values`),
   Task 4 (`cut_multibyte`)
3. **A hook with no lane, no board, or no network:** exits 0 at once, prints nothing, blocks no session. Task 5
   (`hook_no_lane`, `hook_offline`)
4. **A screen narrower than the fixed columns, or no terminal at all** (a pipe, a session's tool call): still one
   line per lane, 80 columns assumed without a terminal. Task 4 (`narrow_40`, `no_tty`)
5. **Clocks that differ between hosts:** a beat a few minutes in the future is fresh, not an error and not
   `silent`; ages never print negative. Task 6 (`beat_future`)

## Files

```
docs/lanex/format.md      the board repo's files, the write step, the journal's subjects, the beat ref
docs/lanex/commands.md    every command: arguments, output, exit codes
docs/lanex/hooks.md       the session program's events as read, the settings' lines that call `lanex hook`
cmd/lanex/main.go         the dispatch on the command, nothing else
internal/gitx/            git by its command, with a timeout
internal/board/           the clone, reading and writing kv files, the write step, remotes and the primary
internal/lanes/           claims, lanes, the old commands' logic, merge and close
internal/view/            the fitted board, --wide, --json, show
internal/hook/            the events, the pending writes
internal/beat/            the beat, lost and silent
internal/queue/           reasons, limits, next, tick, the plan's reading
internal/ui/              the TUI (the only place with a library)
tests/go/lib.sh           the tests' helpers; tests/go/*_test.sh
bin/lanex-launch          the launcher (becomes bin/lanex in Task 9); `version`, `checksums`
template/                 hooks' settings lines, the timer's units, `.lanex/first-message`, prolog and epilog
```

---

## Part 1: to the switch

### Task 1: The contract and the hooks as read

Model: fable · Lane: lanex-design · Needs: nothing

**Files:** Create `docs/lanex/format.md`, `docs/lanex/commands.md`, `docs/lanex/hooks.md`

**Produces:** the three documents every later task builds to. No code.

- [x] **Step 1:** Read the session program's hooks documentation (not from memory). Into `hooks.md`: each event
  the spec's table "The session reports itself" needs (a session starts, a tool is about to run and which tool
  is the question dialog, the owner sends a message, a turn ends, the session ends), its name, the fields of its
  input (the session's id, the folder, the question's text, the path of the transcript), what a hook's exit
  code and output do, and where the cost so far can be read (the event's input, the transcript, a status line's
  input). An event or field that does not exist is written down as missing, with what the spec says then
  (`lanex ask`, `lanex state`, `lanex spent`)
- [x] **Step 2:** `format.md` from the spec's "The board repo", "States", "Alive or not", "Lending": every file
  and key with its meaning and who writes it; `format` holds `1`; the write step in numbered steps; the commit
  subjects (`<verb> <lane> [<thing>]`) as a complete list, one per command that writes; the commit's author as
  `<lane>@<host>`; `refs/beats/<host>` and what its blob holds (`time=`, `boot=`, `lanes=` space-separated);
  `$LANEX_HOME`'s own files (`board/`, `remotes`, `repos`, `starter`, `pending`, `bin/`)
- [x] **Step 3:** `commands.md`: the nine old commands copied from `bin/lanex`'s head and messages (run each
  against a throw-away `LANEX_HOME` and copy what it prints); then every new command of the spec with its
  arguments, its output's exact form and its exit codes: `setup`, `queue`, `plan`, `hold`, `unhold`, `start`,
  `finish`, `ask`, `hook`, `beat`, `lend`, `return`, `pass`, `reserve`, `unreserve`, `spent`, `report`, `next`,
  `tick`, `ui`, `migrate`, `doctor`, `primary`, `thing add|rm`, the board's `--wide` and `--json` (its keys)
- [x] **Step 4:** `./test`; commit; merge; the log entry names what `hooks.md` found missing

### Task 2: The store

Model: opus · Lane: lanex-design · After: Task 1 · Needs: nothing (a Go toolchain on the host that develops; the
adopting project installs it, pinned to the version `go.mod` names)

**Files:** Create `go.mod`, `cmd/lanex/main.go`, `internal/gitx/gitx.go`, `internal/board/{board,kv,write}.go`
and their `_test.go`, `tests/go/lib.sh`, `tests/go/store_test.sh`; Modify `test`, `.gitignore` (`build/`),
`AGENTS.md` ("bash only" becomes: bash for hooks, the launcher and tests; Go for `lanex`; `gofmt`)

**Produces:**
- `gitx.Run(ctx, dir string, args ...string) (stdout string, err error)`: every git call, with the timeout
- `board.Open(home string) (*Board, error)`; `(*Board).Read() (stale bool, asOf time.Time, err error)` (fetch,
  fall back as the spec's "The primary out of reach"); `(*Board).Write(subject string, step func(tree string)
  error) error` (the write step; `step` checks and edits files under `tree`; `board.ErrRefused` from `step`
  means exit 1 and no retry; a refused push runs `step` again on the fresh tree)
- `kv.Load(path) (map[string]string, error)`, `kv.Save(path, keys []string, m map[string]string) error` (keys in
  the order `format.md` gives, atomically)
- `lanex setup --remote <name> <url> [--primary]`: writes `$LANEX_HOME/remotes`, clones the board, or makes it
  (`format`, `primary`, empty `things`) when the remote is empty
- `tests/go/lib.sh`: `is <exit> <cmd...>` (output in `$out`, as today's tests), `has "<text>"` (in `$out`),
  `new_board` (a bare repo as the primary and `LANEX_HOME=$tmp/home-a` set up on it), `second_home <name>`
  (another `LANEX_HOME` on the same primary), `board_kv <file> <key>` (read from the primary's `main`)

- [x] **Step 1:** `tests/go/store_test.sh`, failing: `setup_empty` (after `new_board`, the primary's
  file `format` holds `1` and `primary` the remote's name); `race_claim` (homes a and b fetched; a commits
  a claim file through `lanex claim host-a --lane one`, b through `--lane two` without fetching between: exits
  are 0 and 1, b's output has `host-a is held by one`); `offline_read` (the primary's folder moved away: `lanex
  list` exits 0 and its first line has `board as of` and `primary not reachable`); `offline_write` (`lanex claim`
  exits 3, no file in the local clone); `retry_other_file` (b claims `host-b` while a's clone is behind: exit 0
  after one retry). `claim` here is the smallest command that writes: implement it fully in this task
- [x] **Step 2:** Run `./test`: the new file fails (`build/lanex` missing)
- [x] **Step 3:** `test` builds `build/lanex` (`go build -o build/lanex ./cmd/lanex`) and runs `go test ./...`
  and `tests/go/*_test.sh` when `go` is on the path; without it, says so and runs the rest
- [x] **Step 4:** `gitx`, `kv`, `board`, `setup`, `claim` (with `--any`, `--for`, `--lane`, as `commands.md`)
- [x] **Step 5:** `./test` passes; a reviewer subagent reads `internal/board/write.go` against `format.md`'s
  write step (the one place a claim could be given twice); commit; merge

### Task 3: The old commands on the store

Model: opus · Lane: lanex-design · After: Task 2 · Needs: nothing

**Files:** Create `internal/lanes/{claims,lanes,merge,close,resolve}.go`, `tests/go/{claims,lanes,merge}_test.sh`

**Consumes:** `board.Write`, `kv`, `lib.sh`. **Produces:** `lanes.Resolve(given string) (lane string, err)`
(given, `$LANEX_LANE`, the folder, else exit 2 "which lane?"); `lanes.Repo(name string) (path string, err)` from
`$LANEX_HOME/repos`; `lanes.Load(b *Board, lane string) (Lane, error)` with a field per key of `format.md`

- [x] **Step 1:** Copy `tests/lanex_{claims,lanes,merge}_test.sh` to `tests/go/`, change only their setup (to
  `lib.sh`'s `new_board`, `things` written with `lanex thing add`, lanes and claims read with `board_kv`), drop
  the assertions on the old board's columns (Task 4 owns the board), keep every other assertion. Add
  `odd_values`: a task `a=b "c" $(d)` and a note with a newline come back from `show` and `--json` whole, the
  newline a space. Add `open_path`: `open --repo <path>` stores `repo=` as the path's last part and adds the
  line to `repos`
- [x] **Step 2:** `./test`: they fail
- [x] **Step 3:** `release`, `list`, `thing add|rm`, `open`, `state` (all eight states accepted; `open` stored
  as `queued`), `show`, `log`, `merge`, `close`, as `bin/lanex` does them, line for line in behaviour; the
  worktree is `<repo path>-<lane>`; `host=` is set by `open`
- [x] **Step 4:** `./test` passes; commit; merge. Status notes: every message that differs from the script's,
  and why

### Task 4: The board

Model: sonnet · Lane: lanex-design · After: Task 3 · Needs: nothing

**Files:** Create `internal/view/{board,fit,json}.go`, `internal/view/fit_test.go`, `tests/go/board_test.sh`

**Produces:** `view.Board(w io.Writer, s Snapshot, width int, wide bool)`; `view.Fit(cols []Col, width int)
[]int`; `view.Cut(s string, n int) string` (by display width, `…` last); `view.JSON(w, s)`;
`board.Snapshot` (lanes, claims, things, reservations, beats, the time) read once per command

- [x] **Step 1:** Tests. Go: `Cut("abcdef", 4) == "abc…"`, a string of two-cell characters cut without half a
  character (`cut_multibyte`), `Fit` gives the last column what is left and never less than 10. Shell, with
  `LANEX_NOW` fixed and the spec's six example lanes made by commands: `COLUMNS=80 lanex` prints the spec's
  board exactly (header `LANE STATE AGE MODEL HOLDS WHAT`, the order running, waiting, idle, paused, stopped,
  lost, queued, done; `questions:`; `free:` and `reserved:`); `narrow_40` (`COLUMNS=40`: every line at most 40
  cells, one line per lane); `no_tty` (output piped, `COLUMNS` unset: 80); `--wide` holds a 200-character task
  whole; `--json | python3 -m json.tool` parses and has the keys of `commands.md`; an owner's claim with no lane
  record is a row with state `held` (as today)
- [x] **Step 2 to 4:** fail, implement (ages as `45s`, `12m`, `2h`, `1d`; column caps: lane 16, holds 24), pass,
  commit, merge

### Task 5: The session reports itself

Model: opus · Lane: lanex-design · After: Task 3 · Needs: nothing

**Files:** Create `internal/hook/{hook,pending}.go`, `tests/go/hook_test.sh`, `template/hooks-settings.json`
(the settings' lines of `hooks.md`, calling `lanex hook <event>`)

**Consumes:** `docs/lanex/hooks.md` (the events' real names and fields). **Produces:** `lanex hook
start|ask|prompt|turn-end|end` reading the event's JSON on stdin; `lanex ask "<question>"`;
`hook.Flush(b *Board)` (sends `$LANEX_HOME/pending`, called at the start of every command that writes)

- [x] **Step 1:** Tests, each feeding a JSON file shaped as `hooks.md` says, from inside a lane's worktree:
  `start` sets `state=running`, `session=`, `host=` (`LANEX_HOST`), `boot=`, `pid=`; `ask` sets `waiting`,
  `question=` the text, `asked=`; `prompt` turns `waiting` and `idle` into `running` and clears `question=`, and
  leaves `stopped` alone; `turn-end` turns `running` into `idle` and leaves `waiting` alone; `end` turns
  `running` into `stopped` with `note=session ended` and leaves `done` alone; a second `turn-end` makes no
  commit (the primary's commit count is unchanged); `hook_no_lane` (run in `/tmp`: exit 0, no output, no
  commit); `hook_offline` (primary moved away: exit 0 within 2 s, a line in `pending`; primary back, `lanex
  list` sends it); `pending_stale` (the lane set `stopped` by hand before the flush: the pending `idle` is
  dropped)
- [x] **Step 2 to 4:** fail, implement, pass. A hook's whole run is under a 2 s deadline
- [x] **Step 5:** commit; merge. Status notes: any event `hooks.md` marked missing and what stands in for it

### Task 6: Alive or not

Model: opus · Lane: lanex-design · After: Task 5 · Needs: nothing

**Files:** Create `internal/beat/beat.go`, `tests/go/beat_test.sh`, `template/lanex-beat.{service,timer}`

**Produces:** `lanex beat` (this host's check, the ref `refs/beats/<host>`, `lost` written);
`beat.Check(b *Board, host string) (alive, lost []string)` (also run by every writing command for its own
host); in `Snapshot`: each host's beat and `Silent(host) (since time.Time, ok bool)` (older than 6 minutes)

- [x] **Step 1:** Tests, with `LANEX_HOST`, `LANEX_BOOT_ID`, `LANEX_NOW` and a `sleep` as the session's process:
  after `beat` the ref exists on the primary and names the lane, and the branch has no new commit; the `sleep`
  killed (its recorded PID, never a pattern), `beat` writes `state=lost`, one commit, the claim still there;
  `LANEX_BOOT_ID` changed (a power cut): every running lane of the host is `lost` with `note=host restarted`;
  from a second home with another `LANEX_HOST`: the lane reads alive; `LANEX_NOW` 10 minutes on: the board's
  WHAT has `host-a silent since`; `beat_future` (the beat's time 3 minutes ahead of the reader's clock: alive,
  not silent, the age column not negative); a lane started 2 minutes ago with no `session=`: `lost`, `note=never
  started`
- [x] **Step 2 to 4:** fail, implement, pass, commit, merge

### Task 7: The release and the launcher

Model: sonnet · Lane: lanex-design · After: Task 2 · Needs: the owner's yes before the first tag is pushed (a
public release)

**Files:** Create `bin/lanex-launch`, `version`, `checksums`, `.github/workflows/{test,release}.yml`,
`tests/launch_test.sh`

**Produces:** `bin/lanex-launch [args...]`: runs `$LANEX_HOME/bin/lanex-$(cat version)`; missing: fetches
`${LANEX_RELEASE_URL:-<the repo's releases>}/v<version>/lanex-<os>-<arch>`, checks it against `checksums`
(`<sha256>  lanex-<os>-<arch>` per line), installs it, runs it; a wrong checksum: exit 3, nothing installed; no
network and an older binary there: runs the newest one there and says so on stderr

- [ ] **Step 1:** `tests/launch_test.sh` with `LANEX_RELEASE_URL=file://$tmp/rel` and a fake binary (a script
  that prints its arguments): the first call fetches and runs it; the second does not fetch; a changed file
  fails the checksum, exit 3; the URL gone and `version` raised: the old one runs, stderr has `not fetched`
- [ ] **Step 2:** fail; write the launcher (bash, its head as `AGENTS.md` asks); pass; `shellcheck`
- [ ] **Step 3:** `test.yml`: `./test` on every push. `release.yml`: on a tag `v*`, build `linux/amd64` and
  `linux/arm64` (static, `CGO_ENABLED=0`), attach them. `version` holds `0.1.0`; `checksums` is filled by the
  release's own numbers in the commit after the tag (the steps written into `docs/lanex/commands.md` "A release")
- [x] **Step 4:** commit; merge; ask the owner; on his yes the tag, then the checksums' commit (v0.1.0 published 2026-12-08)

### Task 8: Moving over, in code

Model: opus · Lane: lanex-design · After: Task 4, Task 6 · Needs: nothing

**Files:** Create `internal/board/{migrate,doctor,primary}.go`, `tests/go/migrate_test.sh`; Modify
`rules/lanes.md`, `rules/handover-start.md`, `template/`

- [x] **Step 1:** Tests: `migrate` from a `LANEX_HOME` made by `bin/lanex` (two lanes, one `open`, one claim):
  the board holds the same claims and lanes, `open` as `queued`, `repo=` as names with `repos` written, and a
  second `migrate` refuses (exit 1); `primary other`: the file names `other`, the commit is on `other`, a home
  that knew only the old primary and cannot reach it follows; `doctor` with the two remotes apart: different
  files merged and both pushed; the same thing claimed on both: exit 1, both holders printed, nothing changed
- [x] **Step 2 to 3:** fail, implement, pass
- [x] **Step 4:** (moved into Task 9 Step 3, see the status notes) The rules, inside their word limits: `lanes.md` names the board in git and that state comes
  from hooks; `handover-start.md`'s lane lines stay true (`lanex state`, `lanex show`). `tests/rules_test.sh`
  passes
- [x] **Step 5:** commit; merge

### Task 9: The switch

Model: opus · Lane: lanex-design · After: Task 7, Task 8 · Needs: the owner there; every lane of every repo
stopped or closed (his moment); the adopting project's own lane for its side

- [ ] **Step 1:** The adopting project's side, as a block for a session there (this repo holds no value of it):
  a private board repo and a key for every host that runs sessions; a bare repo on a second host as the second
  remote; `lanex setup` on each host; the hooks' lines of `template/hooks-settings.json` in the hosts' managed
  settings; the beat's timer; `things` by `lanex thing add`; `limits`. Expect: `lanex list` on two hosts shows
  the same things
- [ ] **Step 2:** On the main host, with no lane running: `build/lanex migrate`; compare `lanex` (old) and
  `build/lanex` side by side: every lane and claim the same
- [ ] **Step 3:** One commit: `bin/lanex` becomes the launcher (`git mv bin/lanex-launch bin/lanex`; the script
  goes, git keeps it), `tests/go/*` move to `tests/` in place of the three old files, `AGENTS.md` and the README
  say so. `./test`; merge with the **old** script's `lanex merge` one last time. The same commit: `rules/lanes.md`'s
  first bullet ends `... `lanex show <lane>` the why. The board is one git repo for every host; hooks report each
  session's state.` (the six files then hold 1625 words, the limit; counted 2026-12-08), and
  `tests/go/migrate_test.sh` writes the script's home by hand (its head says how: `things`, `claims/<thing>` with
  `lane= for= since=`, `lanes/<lane>` with `repo= worktree= branch= task= model= needs= state= note= since=`),
  since the script it calls is gone
- [ ] **Step 4:** On each host: the next session's pull brings the launcher; `lanex --version`; a throw-away
  lane opened, a session started in it by the owner, the board seen `running` then `idle` by the hooks alone,
  merged, closed. The main host's power is not cut for a test: `LANEX_BOOT_ID` stands in for it (Task 6)
- [ ] **Step 3a:** (with `PENDING`, `QUIET`, `FULL` and `--once`, plan `2026-12-09-coord-fix.md`: `PENDING` from the board's own `starting`, `QUIET` from the hooks' last report) `lanex watch [--deadline <s>]` built in (the behaviour of `bin/lanex-watch`: one line `LEFT`,
  `WAITING` or `DEADLINE`), replacing that script; its test moves into `tests/`. Why: a coordinator's poll missed a
  lane going from waiting straight to stopped (log entry of lane `watch`, 2026-12-08)
- [ ] **Step 5:** A failure that cannot be mended that hour: revert Step 3's commit (a new commit), the old
  files in `$LANEX_HOME` are untouched and current up to Step 2; say what the lanes did meanwhile

## Part 2: the queue

### Task 10: `queue`, `hold`, `unhold` and the reasons

Model: sonnet · Lane: lanex-design · After: Task 9 · Needs: nothing

**Files:** Create `internal/queue/{queue,reason}.go`, `reason_test.go`, `tests/queue_test.sh`

**Produces:** `queue.Reason(s Snapshot, lane string) Reason` (`Kind`: `held`, `after`, `needs-held`,
`needs-reserved`, `no-slot`, `budget`, `ready`, `ready-owner`; `Text` as the board prints it); `lanex queue`,
`hold`, `unhold <lane>`

- [ ] **Step 1:** Tests: a queued lane is `held` first whatever else is true; unheld with `--after one`: `after
  one` until `one` is `done` or closed; `--needs host-a` held by `two`: `needs host-a (held by two)`; `--needs
  "any pool1"` with one free: `ready`; `slots.host-a=1` and one lane running there: `no slot on host-a`;
  `--needs owner`, the owner free: `ready (the owner starts it)`. The board's WHAT shows the reason in brackets
- [ ] **Step 2 to 4:** fail, implement (the order of the spec's "States"), pass, commit, merge

### Task 11: `start` and `finish`

Model: opus · Lane: lanex-design · After: Task 10 · Needs: nothing

**Files:** Create `internal/lanes/{start,finish,message}.go`, `tests/life_test.sh`,
`template/.lanex/{first-message,prolog,epilog}`

**Produces:** `lanex start <lane> [--print] [--force]`; `lanex finish [<lane>] [--stop "<note>"]`;
`lanes.FirstMessage(l Lane) (path string, err)`; `lanes.Tidy(b *Board, host string)` (removes this host's
`done` lanes, called by every writing command)

- [ ] **Step 1:** Tests: `start` of a held lane: exit 1 with its reason; `--print` of a ready one: the worktree
  exists, the needs are claimed (`any pool1` became a name), `.lanex/prolog` ran with the worktree and the
  things, a message file is printed whose text names the lane, the worktree, the task and the claims, and no
  session is started; `race_start` (two homes with different `LANEX_HOST` start one lane: exits 0 and 1);
  `$LANEX_HOME/starter` set to a script: it gets the lane, the worktree, the model and the message's path;
  `finish`: merged, `.lanex/epilog` ran, claims released, `done`, and the next `lanex list` from outside
  removes the worktree and writes `closed/<date>-<lane>`; `finish` while `main` moved (another commit pushed
  between): succeeds by itself; with a conflict: exit 1, nothing changed, as `merge` today; `finish --stop
  "why"`: the branch is on `origin`, `pushed=` its commit, `stopped` (`state stopped` pushes the branch the same way); a `start` from a second host then makes
  the worktree from `origin/<lane>`, and the first host's next `lanex` removes its own worktree of that lane
  when it is clean and pushed, else says so and leaves it; `show` prints the session, its host, the reason,
  the question and what was spent; a lane with a second plan task: `queued` after `finish`, its worktree kept
- [ ] **Step 2 to 4:** fail, implement (the built-in first message from the one in the adopting project's
  coordinator hand-over: lane, worktree, `lanex` commands, what to read, the task, the end), pass
- [ ] **Step 5:** `rules/lanes.md` and `handover-start.md` name `start` and `finish`, inside the limits; commit;
  merge

### Task 12: The TUI

Model: opus · Lane: lanex-ui · After: Task 10 · Needs: the owner for a look at the end

**Files:** Create `internal/ui/{ui,keys}.go`, `ui_test.go`

**Consumes:** `board.Snapshot`, `view.Fit`, `queue.Reason`. **Produces:** `lanex ui`

- [ ] **Step 1:** The model's tests (no terminal): a key on a lane gives the exact command line it would run
  (`h` → `lanex hold <lane>`, `u` unhold, `s` start, `r` release on a thing, `l` lend, `t` return, `v`
  reserve, enter → `show`), nothing runs before `y`, `q` leaves; a snapshot refreshed every 5 s keeps the cursor
  on its lane
- [ ] **Step 2 to 3:** fail, implement with one TUI library, used nowhere outside `internal/ui`; it runs
  commands by executing `lanex` itself, never by calling in
- [ ] **Step 4:** pass; the owner tries it in a terminal on the main host; what he changes goes in; commit; merge

### Task 13: Lending, passing, reserving, the owner as a thing

Model: opus · Lane: lanex-design · After: Task 11 · Needs: nothing

**Files:** Create `internal/lanes/{lend,reserve}.go`, `tests/lend_test.sh`

- [ ] **Step 1:** Tests: `lend host-a --to two`: one commit; the claim has `lane=two lender=one`; `one` is
  `paused` with `lent host-a to two`; a third lane's claim is refused; `return host-a` (and `release host-a` by
  `two`): the epilog ran for the thing, one commit, the claim is `one`'s again, `one` is `queued` and `ready`;
  `--until` passed: the board says `overdue`, the claim stays; `pass`: `lane=two`, no `lender=`; `reserve
  host-b --for one --from <t1> --until <t2>`: before `t1` a claim by `two` succeeds and prints `reserved for
  one from`; between, `two` is refused and `one` succeeds; `next`'s guard is Task 15's; `thing add owner
  owner`: two lanes that need `owner`, one holds it, the other reads `needs owner (held by ...)`; a reservation
  on `owner` by `owner`: both read `needs owner (reserved ...)`
- [ ] **Step 2 to 4:** fail, implement, pass, commit, merge

### Task 14: The budget and the report

Model: sonnet · Lane: lanex-design · After: Task 11 · Needs: nothing

**Files:** Create `internal/queue/budget.go`, `internal/view/report.go`, `tests/report_test.sh`; Modify
`internal/hook/hook.go` (`turn-end`)

- [ ] **Step 1:** Tests: `spent one 3.20` sets `spent=3.20`; `turn-end` with a cost in its input (the field
  `hooks.md` names; if it named none, only `lanex spent`) updates `spent=` only when it moved by 0.50; at
  `budget=5` the lane is `waiting` with `question=budget of 5 reached: go on?` and the hook's output tells the
  session to stop and ask (the form `hooks.md` gives); `report --day <date>` with `LANEX_NOW` and two closed
  lanes: a line per lane (model, things with the time held, the time running, spent), totals per model
- [ ] **Step 2 to 4:** fail, implement, pass, commit, merge

### Task 15: `next` and the limits

Model: sonnet · Lane: lanex-design · After: Task 13 · Needs: nothing

**Files:** Create `internal/queue/{next,limits}.go`, `next_test.go`, `tests/next_test.sh`

**Produces:** `queue.Next(s Snapshot, host string) []Start` (`Lane`, `Things []string`, `Hosts []string`);
`lanex next [--json]`

- [ ] **Step 1:** Tests: the order is priority, then age; `order=cheapest` puts sonnet before opus before fable
  at equal priority; a lane that is not ready does not hold back a later ready one; a thing reserved for a
  not-ready lane inside `reserve_guard` is given to nobody else; `lanes_per_repo=1` with one running: the second
  reads `no slot`; `day_budget` reached: every lane reads `budget (day)`; a lane with `where=host-b` lists only
  `host-b`; one that needs `owner` is listed apart, never as a start
- [ ] **Step 2 to 4:** fail, implement, pass, commit, merge. Then `next` is used by hand by the coordinator for
  some days: what it gets wrong is written into Task 18's notes

## Part 3: the dispatcher

### Task 16: Plans as job specs

Model: sonnet · Lane: lanex-design · After: Task 15 · Needs: nothing

**Files:** Create `internal/queue/plan.go`, `plan_test.go`, `tests/plan_test.sh`; Modify `rules/models.md`
(the lines `After:`, `Lane:`, `Budget:`, inside the limit), `template/`

- [ ] **Step 1:** Tests on a plan file with five tasks (headings `### Task <n>: <title>`; `Model:`, `Needs:`,
  `After:`, `Lane:`, `Budget:` on lines of their own or joined by ` · ` as in this plan): a task is done when
  every step box is `[x]`; `lanex plan <file>` makes one held lane per `Lane:` name, the default the file's
  slug, with `plan=`, `task_id=` its first open task and that task's model and needs; `After: Task 1` in
  another lane is `after=<plan>#1` and clears when Task 1 is ticked on `main`; a second `plan` on the same file
  changes nothing; `finish` in a lane with a next task sets `task_id=`, the model and the needs to that task's;
  a plan with no `Model:` on an open task: exit 2, naming the task
- [ ] **Step 2 to 4:** fail, implement, pass, commit, merge. This plan itself must queue cleanly: `lanex plan
  docs/superpowers/plans/2026-12-07-lanex-tool.md` lists `lanex-design` and `lanex-ui`

### Task 17: The starter's trial

Model: fable · Lane: lanex-starter · After: Task 11 · Needs: the owner there; a free session place on the main
host

- [ ] **Step 1:** Find, from the session program's documentation and by trying with the owner, how a program
  (not a session) starts a session in a folder, on a model, with a first message, that the owner then sees among
  his sessions and can talk to. Each way tried: the command, what happened, whether the session-start hook fired
  and the lane read `running`
- [ ] **Step 2:** A way works: `template/starter` (a script taking lane, worktree, model, message file), its
  test with a fake session program, `docs/lanex/commands.md` "The starter". None works: write that down; `tick`
  (Task 18) then hands its starts to a coordinator session (`lanex next --json`), and the plan's Task 18 is
  changed to say so
- [ ] **Step 3:** Throw-away sessions archived; commit; merge; the finding in the log entry

### Task 18: `tick`

Model: opus · Lane: lanex-design · After: Task 16, Task 17 · Needs: the owner's yes to turn it on; the adopting
project's lane for the timer

**Files:** Create `internal/queue/tick.go`, `tests/tick_test.sh`, `template/lanex-tick.{service,timer}`

- [ ] **Step 1:** Tests, the starter a script that records its calls: `tick` with `tick.<host>` not `on`: starts
  nothing, exit 0; on: a released ready lane is started once, a second `tick` starts nothing more; a held lane,
  a lane that needs `owner`, a lane with `where=` another host, a lane over a limit: never; two hosts ticking at
  once: one start; the primary out of reach: nothing, exit 3; `done` lanes of the host are closed and lost ones
  marked first
- [ ] **Step 2 to 4:** fail, implement, pass, commit, merge
- [ ] **Step 5:** With the owner: `tick.<main host>=on`, one plan of small tasks released, watched for a day;
  `lanex report` and what went wrong into the status notes; the rule files say what a released plan means

### Task 19: Arrays

Model: sonnet · Lane: lanex-design · After: Task 15 · Needs: nothing

**Files:** Modify `internal/queue/queue.go`, `internal/view/board.go`; Create `tests/array_test.sh`

- [ ] **Step 1:** Tests: `queue fw --each pool1` with three things in the pool makes `fw-host-a`, `fw-host-b`,
  `fw-host-c`, each `needs=` its thing and `array=fw`; the board shows one row `fw` with `0/3 done` and the
  states counted in WHAT; `show fw` lists the parts; `unhold fw` and `hold fw` act on all; `--each a,b` takes
  names
- [ ] **Step 2 to 4:** fail, implement, pass, commit, merge

## Not in this plan

- Lanes run on a real batch scheduler; a fair share between repos or models
- The enforcing refusals at a session's end (the lanes design's piece 2); they attach to `lanex hook`
- Marking the owner's calls by a key
- The adopting project's own files (its role, its board repo, its timers): written there, from Task 9's and Task
  18's blocks

## Status notes

### Chains (2026-12-10, fable): what Tasks 11, 14, 16, 17 and 18 take over

Design `docs/superpowers/specs/2026-12-10-chains-design.md` ("Engine 4"), plan `2026-12-10-chains.md`. Until the
queue is built a chain is run by `bin/lanex-chain` (bash), its record in `$LANEX_HOME/chains/`. The contract
(`docs/lanex/`) was not changed by that plan; each task below changes it first, as its rule says:

- **Task 16 (`plan`):** reads a task's `Limit:`, `Start:`, `Expect:`, `Judge:`, `Allowed:`, `Ask:`, `Not
  before:` lines and the plan's `Chain:` line; fenced blocks are skipped
- **Task 11 (`finish`):** in a chain runs the segment's `end` first and refuses on anything but a pass;
  `start` runs `begin`. `lanex chain ...` takes over `lanex-chain`'s commands with the same words; the record
  and the history become keys and files of the board (read once from `$LANEX_HOME/chains/`)
- **Task 14 (the budget):** `Cap:` is enforced by `end` from the chain's `spent`
- **Task 17 (the starter's trial):** done for chains as the chains plan's Task 8; its finding is written here
- **Task 18 (`tick`):** a chain's approval is the release of exactly its tasks (the hold returns after its last
  one); a stopped chain's lane is `waiting` and never started

### Task 1 (2026-12-07, fable): the contract, merged

`docs/lanex/format.md`, `commands.md`, `hooks.md`. The hooks documentation was read whole (the hooks page and the
status line's), not recalled. What later tasks must know; each is this task's call unless the spec says it:

- **Where the spec disagrees with itself, the contract decides.** A reason reads `needs host-a: held by two` and
  `needs host-a: reserved for one from 18:00` (the spec's board example; its "States" text has brackets). The
  spec's example board lists a `lost` lane after the queued ones, against its own order line: the order line
  stands. Tasks 4, 10 and 13: the test strings follow `commands.md`
- **Task 5, events** (`hooks.md`): `CwdChanged` also calls `hook start` (a session started above its lane and
  told to `cd` there has no lane at `SessionStart`); the dialog's answer is `PostToolUse` / `PostToolUseFailure`
  on `AskUserQuestion`, not `UserPromptSubmit`, both call `hook prompt`; `StopFailure` calls `turn-end`;
  `SessionEnd` with reason `clear` writes nothing; `SessionEnd` has 1.5 s unless the hook's `timeout` raises it
  (the settings give 5). The lane is found by `session=` first, then by the input's `cwd`. An input with
  `agent_id` (a subagent) is ignored but for `ask`
- **Task 5, to try and write into `hooks.md`:** the session's process id is not documented (the hook's parent,
  else the nearest ancestor that is the session program, else no `pid=`); whether `agent_id` is absent in the
  main session; whether a dismissed dialog fires `PostToolUseFailure`; whether `idle_prompt` fires after an
  interrupt (no event does: the lane reads `running` until the next one)
- **Task 14, the cost:** no hook's input has it. The status line's input has `cost.total_cost_usd` at list
  price. The contract is `lanex spent`; `lanex hook status` (the status line's command, keeps the cost in
  `$LANEX_HOME/cost/<session id>`, passes its input on to the owner's own status line) is the stand-in to try.
  Not known: whether a status line runs in a session without a terminal. Task 14's test "a cost in its input"
  becomes "a cost in the session's cost file"
- **Added to the spec's list, small:** `lanex limit [<key> [<value>]]` (the spec has the file and no command;
  Tasks 10 and 15 need to set limits); `queue --where <host>` (the spec has `where=` and no way to set it);
  `close --gone` (a lane of a dead host: the record only); the key `started=` (the two minutes of "never
  started" need a time that the hooks' `start` removes); `$LANEX_HOME/lock` (two sessions of one host share the
  clone), `messages/<lane>`, `cost/`
- **`start` is one commit for the lane and its claims** (not a commit, then claims): a start that then fails
  writes `start-failed <lane>`, which releases them and holds the lane
- **Journal subjects** are `<verb> <lane|-> [<object>]`; the list in `format.md` is complete. Hooks write
  `hook-<event> <lane>`
- **Task 3:** `show` prints the record (no `worktree=`, `branch=` in it) and then works those two out, so its
  output keeps them; `repo=` there is a name. `state`'s usage line names `<state>` (the script's named four).
  `merge` and `close` on a host that is not the lane's are refused
- **Not used, the owner's to add later:** the notification `permission_prompt` (a session waiting on a
  permission prompt could read `waiting`; clearing it needs a hook on every tool's result)

### Task 2 (2026-12-08, opus): the store, merged

`go.mod` names `go 1.27.4`; the adopting project's role installs the same (pinned, checksum checked). What later
tasks must know:

- **Packages as built:** `internal/exit` (the codes, `exit.Error{Code, Msg, Stdout}`: `main` prints `Stdout` as it
  is and `Msg` after `lanex: `; any other error is exit 3); `internal/gitx` (`Run`, `RunEnv`; 5 s for a remote,
  30 s otherwise; hooks off, no prompt, ssh in batch mode); `internal/kv` (its own package, not a file of
  `board`: `kv.Load`, `kv.LoadOrEmpty`, `kv.Save`, `kv.Format`, `kv.Clean`; unknown keys written after the known
  ones, sorted); `internal/board` (`Open` takes the local lock, `Close` lets it go: hold it for the whole
  command; `Read`; `Write(subject, step)` and `WriteAs(step)` for a step that names its own subject, as
  `claim --any`; `Setup`; `Now`, `Host`, `Stamp`, `NameRE`); `internal/lanes` (`ClaimCmd`, `ListCmd`, `Things`,
  `Claim`, `Reservations`, `ResolveGiven`). `b.Author` is the commits' author: set it to the lane
- **The race is tested for real** by a seam added to the contract, `LANEX_BEFORE_PUSH` (commands.md, "The
  environment"): a command run once after the commit, before the first push. "Without fetching between", as Step
  1 had it, could never race: every write fetches first. `race_parallel` also runs two claims at once, five times
- **Found:** two pushes at the same moment to one bare repo are refused as `[remote rejected] (incorrect old value
  provided)` (the remote's ref lock), not as a non-fast-forward: the write step retries on that too (format.md
  step 8 now says so). Any other refusal (a remote's hook) is exit 3 at once
- **Built ahead, small:** `claim`'s reservations (refused inside a running one, warned before one, `--any` skips
  one that has not ended) and `list`'s `(lent by ...)` and `(reserved for ... from ...)`; a reservation with no
  `from=` prints `from -`. Task 13 tests them. Not built: pending (step 1, Task 5), housekeeping (Tasks 6, 11, 13),
  the lane from the folder (Task 3), following a primary that moved (Task 8)
- **`setup`** on an empty remote without `--primary` says `lanex: <name> holds no board; make one there with lanex
  setup --remote <name> <URL> --primary` (commands.md). Its commit's author is `$LANEX_LANE`, else `-`
- `./test` builds `build/lanex`, runs `gofmt -l`, `go vet`, `go test ./...`, `tests/go/*_test.sh` when `go` is there
- **The reviewer (on `write.go` against the write step) found three, all fixed and tested** (`store_test.sh`):
  a push cut by its timeout can still land (git killed, the receiving side goes on): the write now watches the
  primary for 15 s and says "it may still be written" when the commit has not shown (`push_timeout_landed`); a
  failed write left its commit in the clone, shown by a read with no remote: every failure now resets to
  `refs/lanex/fetched`, and such a read shows that (`leftover_not_shown`); an untracked file left by a write that
  died stopped every checkout: the reset cleans first (`untracked_cleaned`). format.md says all three
- **For Task 8 (the reviewer's fourth, plausible):** a switch commit that reached only the new primary while the
  old was down splits the board: a host still naming the old one writes there. `primary` and the following must
  close that (e.g. the old primary's `primary` file rewritten too, or a host asking every remote before a write
  when its primary changed lately)

### Task 3 (2026-12-08, opus): the old commands on the store, merged

`release`, `list`, `thing add|rm`, `open`, `state`, `show`, `log`, `merge`, `close` (with `--gone`) on the board;
`tests/go/{claims,lanes,merge}_test.sh` are the script's three tests set up on a board. What later tasks must know:

- **A lane record is a map**, not a struct (`lanes.Load(tree, lane) (map[string]string, ok, err)`, `lanes.Save`,
  `lanes.LaneKeys`, `lanes.SetState` for the keys a state drops): unknown keys survive a write without a field per
  key. `lanes.Resolve(b, given)` reads the lane from the folder in the local copy (no fetch); `lanes.Repo(name)`
- **merge and close let the board's lock go** before their long git work (a `.lanex/check` can run minutes) and
  take it again for close's one write, the claims checked again inside it
- **Messages that differ from the script's**, each in commands.md: no board is `no board in <home>; run lanex
  setup` (the script: `state folder <home> does not exist`); `open` adds `unknown repo '<x>'` and `repo name <x>
  is <path> here`; a lane whose repo is not in this host's `repos` is exit 3 naming the file (the script checked
  `worktree=`, which is no longer stored); `git worktree add failed` carries git's error in brackets; merge and
  close on another host: `lane <lane> is on <host>`
- **Dropped from the copied tests**, with why: `lane_file_points_elsewhere` (no `worktree=` is stored, so none
  can point elsewhere; `other_host` takes its place) and `replaced_while_running` (a binary is not read on while it
  runs). The board's columns are Task 4's; `odd_values`' `--json` half is Task 4's too
- **closed/<date>-<lane>:** `time=` and `held=` are worked out from the journal since the record was last made
  (`git log -p` of `lanes/<lane>`, and the subjects `claim`, `release`, `return`, `pass`, `finish`)
- **Found the hard way:** a test whose `open` failed left `$wt` empty, and `git -C "" reset --hard` ran in the
  lane's own worktree (run against the old script, to see the tests fail). The work came back from the reflog.
  Every behaviour test now runs from its temp folder with `GIT_CEILING_DIRECTORIES` set (`lib.sh`, and the script's
  two tests that use worktrees)
- Not built yet, as planned: `show`'s `alive=` (Task 6) and `reason=` (Task 10), lending's other half (Task 13)

### Task 4 (2026-12-08, opus, a sonnet task run in the opus lane): the board, merged

`lanex`, `--wide`, `--json`; `internal/view` (`Board`, `Fit`, `Cut`, `Width`, `RuneWidth`, `Rows`, `Questions`,
`JSON`, `TermWidth`), `internal/queue/reason.go`, `board.Snapshot`. What later tasks must know:

- **`board.Thing`, `board.Reservation`, `board.ReadThings`, `board.ReadReservations`** now live in `board`
  (`lanes.Thing` and `lanes.Reservation` are aliases): `Snapshot` reads everything once, and `board` cannot import
  `lanes`
- **The spec's example is 89 cells wide.** `board_test.sh` prints it exactly at `COLUMNS=100` and, at 80, with the
  `console` line cut (`serial ove…`): the rules decide, commands.md says so. The cut order when the last column
  would get under 10: `HOLDS`, `MODEL`, `STATE`, `LANE` (the name stays longest: it is what the owner looks for)
- **The six lanes are written as records** (`board_put`), not by commands: `queue`, `hold` and `reserve` come
  with Tasks 10 and 13, which can then make them by command
- **The reasons are a first version for Task 10:** `held`, `after <lane>` (a plan task `<slug>#<n>` counts as
  done until Task 16), `needs <thing>: held by <lane>`, `needs <thing>: reserved for <x> from <HH:MM>`, `needs any
  <pool>: none free` (new, in commands.md), `ready`, `ready (the owner starts it)`. Not yet: slots, budget,
  `reserve_guard`. The queued order is priority, then age, until `next` (Task 15)
- Not yet, as planned: a silent host's WHAT and `alive` (Task 6, `beats` is `[]`), arrays as one row (Task 19)
- Width without a library: a table of wide ranges (`RuneWidth`); `TermWidth` asks the terminal by `ioctl`

### Task 5 (2026-12-08, opus): the session reports itself, merged

`lanex hook start|ask|prompt|turn-end|end`, `lanex ask`, `internal/hook` (`Cmd`, `Send`, `Find`, `Apply`, `Flush`),
`template/hooks-settings.json` (hooks.md's block). What later tasks must know:

- **The deadline is the board's:** `board.OpenUntil(home, deadline)` sets `b.Deadline`, which bounds every git
  call, the lock's wait and the watch of a push. A hook that runs out of it, or meets no network or a held lock,
  appends to `pending` and exits 0 silently (tested: offline under 2 s, the lock held by another `lanex`)
- **Pending is sent by reads too** (`board.FlushPending`, set by `internal/hook`'s `init`; `main` imports it, so
  every command flushes): the plan's `hook_offline` has `lanex list` send it. A flush moves the file aside first
- **The session's process, as seen on this host:** the session is `.../claude/versions/<version> --print ...`,
  under `claude remote-control` (shared by every session of the host). The first rule ("the command is
  claude") would have skipped the session and recorded the server: a lane would have read alive while the host
  serves anyone. hooks.md has the rule now; the seam `LANEX_SESSION_PID` is in commands.md. **Task 6:** test
  liveness against a recorded pid, never the server's
- **Not tried, for Task 9's step 4** (a live session with the hooks installed): the hook's chain reaching the
  session's process, `agent_id`'s absence in the main session, a dismissed dialog, `idle_prompt` after an interrupt
- **Not built, as planned:** `turn-end`'s cost and budget (Task 14; hooks.md "At the budget"); the liveness of
  "another live session" in a lane found by folder (Task 6: today any other `session=` counts as live)
- `start` keeps the lane's note; `end` sets `stopped`, `note=session ended`, and drops `session=`, `boot=`, `pid=`

### Task 6 (2026-12-08, opus): alive or not, merged

`lanex beat`, `internal/beat` (`Check`, `Cmd`, the housekeeping), `board.Beat`, `Beats`, `PushBeat`, `Refresh`,
`Snapshot.Alive`, `template/lanex-beat.{service,timer}` (user units, every two minutes). What later tasks must know:

- **A beat is a blob pushed by force to `refs/beats/<host>`**; `Read` fetches `+refs/beats/*` from the remote that
  answered. Tried first: a bare repo takes a ref to a blob
- **Housekeeping** (`board.Housekeep`, set by `internal/beat`'s `init`): every `Write` runs it after the pending
  writes, never under a hook's deadline; it fetches first (`Refresh`), since a check on an old copy found nothing.
  That is one more fetch per write. Tasks 11 and 13 add their tidying (done lanes closed, reservations ended) there
- **Seen from another host**, a fresh beat that does not name the lane counts as lost only when the beat is newer
  than the lane's `since=`: a session started after the host's last beat is not shown lost for two minutes. A host
  with no beat at all reads `<host> silent (no beat)`: before the timers are installed every lane with a session
  reads so. format.md and commands.md say both
- `lost` drops `session=`, `boot=`, `pid=` and `started=`, keeps the claims. The notes: `session gone`, `host
  restarted`, `never started`
- **Task 9 / the adopting project:** the beat's timer is a user unit (`loginctl enable-linger`); `lanex` must be on
  its `PATH`

### Task 8 (2026-12-08, opus): moving over, in code, merged

`lanex migrate`, `lanex primary`, `lanex doctor`, the following of a moved primary; `tests/go/migrate_test.sh`.
Nothing live was switched; `bin/lanex` is still the script. What Task 9 must know:

- **Where the code is:** `migrate` in `internal/lanes/migrate.go`, not `internal/board` as the Files line had it
  (it needs the repos map and the lane records, and `board` cannot import `lanes`); `internal/board/primary.go`
  (`SetPrimary`, `follow`), `internal/board/doctor.go` (`Doctor`)
- **The rules are not changed here:** every session on every host reads `lanes.md` now, before the switch; a line
  saying the board is in git and hooks report the state would be false until Task 9, and a session might stop
  reporting. The sentence, counted to fit, is in Task 9 Step 3. `handover-start.md`'s lane lines (`lanex state`,
  `lanex show`) stay true as they are; `template/` needs nothing for this task
- **Following** (format.md write step 3, Read): a primary that does not answer sends the host to the other remotes;
  one whose `primary` names itself, set in a commit the host's copy does not hold, is followed (reads too, not
  stale). A commit the copy holds is old news: a remote that missed a switch back is not followed (tested)
- **The reviewer's fourth (Task 2's notes), closed as far as the design allows:** `primary` pushes the switch to
  every remote, the old primary too, so a host that reaches only the old one follows by step 4. Still open, as the
  design accepts: the old primary out of reach during the switch, and a host that reaches only it. Seen in the
  test: a host that followed `other` keeps writing to `other` after a switch back that `other` missed; `doctor`
  shows it (`apart`) and merges or names the conflict
- **`doctor`'s statuses** add `same` and `empty` to the contract's list; a merge is a real merge commit (`--no-ff`,
  subject `doctor -`), so the journal keeps both sides' commits; a conflict changes nothing on any remote, also
  not the behind ones. It re-reads `primary` from the primary first
- **`primary` on a new primary that is apart** from this copy: exit 1, run `doctor` first (new in commands.md)
- **For Step 2:** `migrate` keeps a lane's state but `open` (`queued`); it refuses a lane whose `worktree=` is not
  `<repo>-<lane>` or whose repo name maps elsewhere in `repos`, before writing anything. It does not refuse a
  `running` lane: the owner's "no lane running" is checked by eye (`lanex` before it)
- **Found:** `main` failed `tests/rules_test.sh` during this task (`rules/coordinator.md` 740 words, commit
  9737a22, not this lane's); the coordinator was told
