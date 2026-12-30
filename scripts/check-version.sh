#!/usr/bin/env bash
# Every copy of the version must match package.blood, the single source of truth.
set -uo pipefail
want="$(sed -n 's/^ *version: "\([^"]*\)".*/\1/p' package.blood | head -1)"
const="$(sed -n 's/^pub const VERSION: str = "\([^"]*\)".*/\1/p' args.blood)"
pkgbuild="$(sed -n 's/^pkgver=//p' packaging/arch/PKGBUILD)"
status=0
if [ -z "$want" ]; then echo "no version in package.blood"; exit 1; fi
if [ "$const" != "$want" ]; then echo "args.blood VERSION is '$const', package.blood has '$want'"; status=1; fi
if [ "$pkgbuild" != "$want" ]; then echo "packaging/arch/PKGBUILD pkgver is '$pkgbuild', package.blood has '$want'"; status=1; fi
if ! grep -q "pub const HELP: str = \"agdns $want - " args.blood; then echo "the HELP text in args.blood does not start with 'agdns $want'"; status=1; fi
blood="$(sed -n 's/^ *toolchain: "\([^"]*\)".*/\1/p' package.blood)"
if [ -z "$blood" ] || ! grep -Fxq "_blood=$blood" packaging/arch/PKGBUILD ||
   ! grep -Fxq "    default: \"$blood\"" .github/actions/setup-toolchain/action.yml; then
  echo "Blood toolchain mismatch between package.blood, CI and PKGBUILD"; status=1
fi
if [ "$status" -eq 0 ]; then echo "version $want is consistent"; fi
exit "$status"
