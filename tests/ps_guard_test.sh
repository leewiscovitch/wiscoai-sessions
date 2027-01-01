#!/usr/bin/env bash
# Runs tests/ps_guard_test.py (the hook that refuses PowerShell functions named after an alias: hooks/ps-guard).
# Usage: tests/ps_guard_test.sh (or ./test). Exit codes: 0 all hold, 1 a failure, or no python3.
set -u
cd "$(dirname "$0")/.." || exit 1
python3 tests/ps_guard_test.py
