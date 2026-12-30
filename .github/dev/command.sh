set -e
mkdir -p /tmp/rel && cd /tmp/rel
B=https://github.com/anomalyco/blood/releases/download/v0.0.27
curl -fsSL --retry 3 -O "$B/SHA256SUMS.txt"
curl -fsSL --retry 3 -O "$B/blood-0.0.27-linux-x86_64.tar.gz"
curl -fsSL --retry 3 -o install.sh "https://raw.githubusercontent.com/anomalyco/blood/v0.0.27/tools/install/install.sh"
echo "== SHA256SUMS.txt"; cat SHA256SUMS.txt
echo "== sha256"; sha256sum SHA256SUMS.txt install.sh blood-0.0.27-linux-x86_64.tar.gz
echo "== tar layout"; tar -tzf blood-0.0.27-linux-x86_64.tar.gz | head -12
echo "== cache size"; du -sh "$HOME/.cache/blood" 2>/dev/null || true
