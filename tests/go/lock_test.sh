#!/usr/bin/env bash
# Tests the Go lanex's merge lock, `lanex push` and the retry after a refused push, on the git board (the cases:
# tests/lock_cases.inc, shared with tests/lanex_lock_test.sh).
# Usage: tests/go/lock_test.sh (or ./test; LANEX_BIN picks the binary). Exit codes: 0 all hold, 1 a miss.
# Why: the script and the Go lanex keep one contract (docs/lanex/commands.md).
cases=$(cd "$(dirname "$0")/.." && pwd)/lock_cases.inc
# shellcheck source=tests/go/lib.sh
. "$(dirname "$0")/lib.sh"
new_board
# shellcheck source=tests/lock_cases.inc
. "$cases"
finish
