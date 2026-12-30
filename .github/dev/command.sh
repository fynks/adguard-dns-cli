bash scripts/check-tests.sh 2>&1 | tail -3
mkdir -p bin && blood build --release -o bin/agdns >/dev/null 2>&1; echo "build rc=$?"
printf "dummy-key-for-diagnostics\n" | AGDNS_CONFIG_DIR=/tmp/dd bin/agdns login; echo "login rc=$?"
AGDNS_CONFIG_DIR=/tmp/dd bin/agdns devices; echo "devices rc=$?"
