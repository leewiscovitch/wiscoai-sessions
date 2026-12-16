#!/usr/bin/env bash
# Runs bin/lanex-msg's tests (tests/lanex_msg_test.py: a throwaway PostgreSQL cluster made by initdb in a folder
# under /tmp, on a socket there and on no port; a stand-in lanex on the PATH, so no test asks the real board).
# Why: ./test runs tests/*_test.sh only, and lanex-msg's tests are Python.
# A host without PostgreSQL's server programs, or a run as root (initdb refuses it), prints a skip line and passes:
# the box is the adopting project's, and its tests cannot run without a server.
# Usage: tests/lanex_msg_test.sh [<name>...] (or ./test). Each name is passed on to python3 tests/lanex_msg_test.py:
# a class (TestBox) or one test (TestBox.test_help); with none, all of them.
# Exit codes: 0 all pass (or skipped), 1 a failure, 2 no python3.
set -u
cd "$(dirname "$0")/.." || exit 2
command -v python3 > /dev/null || { echo "lanex_msg_test: no python3 on the PATH"; exit 2; }
out=$(python3 tests/lanex_msg_test.py "$@" 2>&1)
rc=$?
if [ "$rc" -ne 0 ]; then
  printf '%s\n' "$out"
  exit 1
fi
printf '%s\n' "$out" | grep -E '^skip: ' || printf '%s\n' "$out" | tail -n 3 | grep -E '^(Ran|OK)'
