#!/usr/bin/env bash
# Smoke-test the built binary without network access. Expected failures are checked explicitly.
set -euo pipefail
bin="${1:-bin/agdns}"
export AGDNS_CONFIG_DIR="${RUNNER_TEMP:-/tmp}/agdns-smoke-$$"
unset AGDNS_API_KEY

"$bin" config show >/dev/null
"$bin" config show --format json | grep -q '"api_key_set": false'
"$bin" config set-url https://example.invalid/
"$bin" config show | grep -q 'https://example.invalid$'
"$bin" config clear-key
set +e
"$bin" devices 2>/tmp/agdns-smoke.err
rc=$?
set -e
test "$rc" -eq 1
grep -q 'error: No API key found' /tmp/agdns-smoke.err
set +e
"$bin" blocked phone --status NOT_A_STATUS 2>/dev/null
rc=$?
set -e
test "$rc" -eq 1
echo "smoke tests passed"
