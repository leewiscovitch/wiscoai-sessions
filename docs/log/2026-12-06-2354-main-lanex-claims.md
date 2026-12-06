# 2026-12-06: `lanex`: things and claims

Lanes plan, Task 2; model sonnet.

- **Added:** `bin/lanex` with `claim`, `claim --any <pool>`, `release`, `list` as the plan's Task 2 gives them;
  `tests/lanex_claims_test.sh` (the plan's cases, plus `--any` raced 6 at once for 2 things, `LANEX_LANE`, a bad lane
  name, a missing `things` file: exit 3)
- A claim is one `noclobber` redirect to `claims/<thing>`; a listing that catches a claim mid-write shows `? ? -`
  (held, details not yet there). A held claim prints `<thing> is held by <lane> since <time> for <text>` on stdout
  and exits 1. `release` of a name not in `things` exits 2
- `./test` passes; `shellcheck` is clean

Next: the lanes plan's Task 3 (`lanex`: lanes and the board), in a fresh session on the main host, model sonnet.
