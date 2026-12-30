#!/usr/bin/env bash
# Run `blood test` and fail unless tests actually ran and all of them passed.
# `blood test` can exit 0 when it refuses to run (for example, a missing lock file), so the summary is checked.
set -uo pipefail
out="$(mktemp)"
blood test 2>&1 | tee "$out"
rc=${PIPESTATUS[0]}
summary="$(grep -E 'executed=[0-9]+' "$out" | tail -1)"
if [ "$rc" -ne 0 ]; then echo "blood test exited $rc"; exit "$rc"; fi
if [ -z "$summary" ]; then echo "no test summary found"; exit 1; fi
if ! echo "$summary" | grep -qE 'executed=[1-9][0-9]* passed=[1-9][0-9]* failed=0 skipped=[0-9]+ refused=0'; then
  echo "test summary failed: $summary"; exit 1
fi
echo "tests ok: $summary"
