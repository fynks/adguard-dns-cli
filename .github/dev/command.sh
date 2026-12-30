docker pull -q archlinux:latest >/dev/null 2>&1 || docker pull archlinux:latest
echo "DIGEST: $(docker inspect --format '{{index .RepoDigests 0}}' archlinux:latest)"
