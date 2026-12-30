#!/usr/bin/env bash
# Runs tests/whatsup_test.py (the /whatsup command: skills/whatsup/look on a throwaway board, the skill's own text).
# Usage: tests/whatsup_test.sh (or ./test). Exit codes: 0 all hold, 1 a failure, or no python3.
set -u
cd "$(dirname "$0")/.." || exit 1
python3 tests/whatsup_test.py
