#!/usr/bin/env bash
# Smoke-test the built binary without network access. Each check states its expected exit status.
# On failure, the output is written as a GitHub annotation.
set -uo pipefail
bin="${1:-bin/agdns}"
version="$(sed -n 's/^pub const VERSION: str = "\([^"]*\)".*/\1/p' args.blood)"
export AGDNS_CONFIG_DIR="${RUNNER_TEMP:-/tmp}/agdns-smoke-$$"
unset AGDNS_API_KEY
out="$(mktemp)"

# expect <status> <description> <command...>: runs the command, checks the exit status and, when GREP is set, the output.
expect() {
  local want="$1" desc="$2"; shift 2
  "$@" >"$out" 2>&1
  local rc=$?
  if [ "$rc" -ne "$want" ]; then
    local msg
    msg="$(sed -e 's/%/%25/g' -e 's/\r/%0D/g' -e 's/$/%0A/' "$out" | tr -d '\n')"
    echo "::error title=smoke: ${desc} (exit ${rc}, want ${want})::${msg}"
    exit 1
  fi
  if [ -n "${GREP:-}" ] && ! grep -q -- "$GREP" "$out"; then
    local msg
    msg="$(sed -e 's/%/%25/g' -e 's/\r/%0D/g' -e 's/$/%0A/' "$out" | tr -d '\n')"
    echo "::error title=smoke: ${desc} (missing '${GREP}')::${msg}"
    exit 1
  fi
  GREP=""
  echo "ok: $desc"
}

expect 0 "config show" "$bin" config show
expect 0 "set-url" "$bin" config set-url https://example.invalid/
GREP='example.invalid' expect 0 "show reflects the URL" "$bin" config show
expect 0 "clear-key" "$bin" config clear-key
printf 'smoke-test-key\n' | GREP='Logged in' expect 0 "login from piped input" "$bin" login --no-verify
GREP='API key set : True' expect 0 "login stored the key" "$bin" config show
expect 0 "clear-key again" "$bin" config clear-key
if command -v script >/dev/null 2>&1; then
  # Run login on a pseudo-terminal, so the key prompt, hidden input and echo restore all run for real.
  printf 'pty-smoke-key\n' | GREP='Logged in' expect 0 "login on a pseudo-terminal" \
    script -qec "$bin login --no-verify" /dev/null
  GREP='API key set : True' expect 0 "pty login stored the key" "$bin" config show
  expect 0 "clear-key after pty login" "$bin" config clear-key
fi
expect 1 "devices without a key fails" "$bin" devices
GREP='Usage:' expect 0 "no arguments show the help" "$bin"
GREP="agdns $version" expect 0 "--version prints the version" "$bin" --version
GREP="Run 'agdns --help'" expect 2 "unknown option exits 2 with a hint" "$bin" devices --bogus
GREP="does not apply" expect 2 "option for another command exits 2" "$bin" devices --days 5
expect 2 "config takes no format option" "$bin" config show --format json
expect 2 "--url-only cannot take --summary" "$bin" blocked phone --url-only --summary
GREP='Config file' expect 0 "config show prints the file" "$bin" config show
GREP='No API key found' expect 1 "missing key message" "$bin" devices
expect 2 "unknown status is refused" "$bin" blocked phone --status NOT_A_STATUS
rm -f "$out"
echo "smoke tests passed"
