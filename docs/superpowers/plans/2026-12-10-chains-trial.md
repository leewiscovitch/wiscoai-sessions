# The first chain: a trial on throw-away files

> The worked example of a chain (`rules/chains.md`), run in Task 6 of `2026-12-10-chains.md`. Three segments write,
> grow and remove a file in `trial/` of the lane's worktree; nothing outside it is touched. `trial/` is never
> committed (`.gitignore`), so a check that names `trial/data.txt` reads the work, not a fingerprinted file.

**What each segment shows:** Task 1 a plain pass, a named value (`lines`). Task 2 a judged value: its size lands
outside the range on purpose and inside the bound, so `end` says exit 6 and the session gives its reason; and a
check filled from Task 1's value (`{1.lines}`). Task 3 an irreversible step by its exact command (`Allowed:`), a
`Start:` check, and an `Ask:` that holds the chain for the owner.

Chain: trial · Tasks 1-3 · Cap: 5

### Task 1: write 100 lines

Model: opus · Needs: nothing · Limit: 10m
Expect lines: `wc -l < trial/data.txt` = 100

- [ ] **Step 1:** `mkdir -p trial && seq -w 1 100 | sed 's/^/line /' > trial/data.txt` (100 lines of 9 bytes)

### Task 2: append 50 lines

Model: opus · Needs: nothing · Limit: 10m
Judge size: `wc -c < trial/data.txt` in 900..1300, up to 1500
Expect: `wc -l < trial/data.txt` = 150
Expect: `head -n 100 trial/data.txt | wc -l` = {1.lines}

- [ ] **Step 1:** `seq 101 150 | sed 's/^/line /' >> trial/data.txt` (1350 bytes in all: outside the range,
  inside the bound, on purpose; the reason given is "the 50 lines the task appends, 9 bytes each")

### Task 3: remove the folder

Model: opus · Needs: nothing · Limit: 10m
Ask: remove trial/ now?
Start: `test -d trial` exit 0
Allowed: `rm -r trial`
Expect: `test -e trial` exit 1

- [ ] **Step 1:** `rm -r trial`

## Not in this plan

Anything outside `trial/`.
