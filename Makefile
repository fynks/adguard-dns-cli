# Run the build and checks from a repository checkout. The Blood toolchain must be on PATH.
.PHONY: check test build smoke

check:
	scripts/check-version.sh
	blood check
	blood lint

test:
	scripts/check-tests.sh

build:
	blood build --release --lto thin --opt 3 -o bin/agdns

smoke: build
	scripts/smoke.sh bin/agdns
