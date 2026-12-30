blood pkg lock 2>&1
echo "lock bytes: $(wc -c < package.lock)"
base64 -w0 package.lock
echo
echo END
