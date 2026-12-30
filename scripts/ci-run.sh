#!/usr/bin/env bash
# Run a command. Its output goes to the log as usual, and on failure the output is also written as one
# GitHub annotation, so the message stays readable through the checks API.
set -uo pipefail
out="$(mktemp)"
NO_COLOR=1 "$@" >"$out" 2>&1
rc=$?
cat "$out"
if [ "$rc" -ne 0 ]; then
  msg="$(head -c 8000 "$out" | sed -e 's/%/%25/g' -e 's/\r/%0D/g' -e 's/$/%0A/' | tr -d '\n')"
  echo "::error title=$1 failed (exit $rc)::$msg"
fi
rm -f "$out"
exit "$rc"
