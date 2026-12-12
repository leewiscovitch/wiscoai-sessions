#!/usr/bin/env bash
# Runs bin/docsx's offline tests (tests/docsx_test.py, unittest; the fixture repo tests/fixtures/docsx/repo/, and
# files that are not clean text made in a temporary folder). Why: ./test runs tests/*_test.sh only, and docsx's
# tests are Python.
# Usage: tests/docsx_test.sh (or ./test). Exit codes: 0 all pass, 1 a failure, 2 no python3.
set -u
cd "$(dirname "$0")/.." || exit 2
command -v python3 > /dev/null || { echo "docsx_test: no python3 on the PATH"; exit 2; }
out=$(python3 tests/docsx_test.py 2>&1)
rc=$?
if [ "$rc" -ne 0 ]; then
  printf '%s\n' "$out"
  exit 1
fi
printf '%s\n' "$out" | tail -n 3 | grep -E '^(Ran|OK)'
