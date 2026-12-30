echo "== os"; grep PRETTY /etc/os-release
echo "== clang"; which clang clang-21 ld.lld 2>&1; ls /usr/bin | grep -E '^(clang|lld|ld\.lld)' | tr '\n' ' '; echo
echo "== blood home"; ls -la "$HOME/.blood" 2>&1 | head -20; du -sh "$HOME/.blood" 2>/dev/null
echo "== fetch"; cd "$GITHUB_WORKSPACE" 2>/dev/null || cd /home/runner/work/adguard-dns-cli/adguard-dns-cli 2>/dev/null || true; pwd
blood pkg fetch 2>&1 | tail -3
echo "== after fetch"; du -sh "$HOME/.blood" 2>/dev/null; find "$HOME" -maxdepth 4 \( -name 'html' -o -name 'package.lock' \) -not -path '*/proc/*' 2>/dev/null | head -10
echo "== blood env"; blood env 2>&1 | head -30 || true
echo "== cache dirs"; ls -la "$HOME/.cache" 2>/dev/null | head
