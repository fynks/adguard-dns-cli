#!/usr/bin/env bash
# Prepare the machine for the mock-API benchmark: a throwaway CA and a leaf certificate for
# agdns-mock.test, the CA installed in the system trust store (Blood reads that store), and the
# name pointed at loopback. Needs sudo. Writes the leaf to DIR/leaf.crt and DIR/leaf.key.
#
# Usage: scripts/bench-api-setup.sh DIR
set -euo pipefail
dir="${1:?usage: bench-api-setup.sh DIR}"
host="agdns-mock.test"
mkdir -p "$dir"
cd "$dir"

# CA: a v3 CA certificate that can sign certificates.
openssl ecparam -name prime256v1 -genkey -noout -out ca.key
openssl req -x509 -new -key ca.key -sha256 -days 3 -subj "/CN=agdns benchmark CA" \
  -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" -out ca.crt

# Leaf: a server certificate for the mock host, issued by that CA.
openssl ecparam -name prime256v1 -genkey -noout -out leaf.key
openssl req -new -key leaf.key -subj "/CN=$host" -out leaf.csr
printf 'basicConstraints=CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:%s\n' "$host" > leaf.ext
openssl x509 -req -in leaf.csr -CA ca.crt -CAkey ca.key -CAcreateserial -sha256 -days 3 -extfile leaf.ext -out leaf.crt

openssl verify -CAfile ca.crt leaf.crt

sudo install -m 0644 ca.crt /usr/local/share/ca-certificates/agdns-benchmark-ca.crt
sudo update-ca-certificates
echo "127.0.0.1 $host" | sudo tee -a /etc/hosts >/dev/null
getent hosts "$host"
