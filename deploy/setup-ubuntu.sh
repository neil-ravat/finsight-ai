#!/usr/bin/env bash
# Run only on the approved Ubuntu EC2 host, never on the developer workstation.
set -euo pipefail
if [[ ${EUID} -ne 0 ]]; then
  echo 'Run with sudo on the approved host.' >&2
  exit 1
fi
. /etc/os-release
[[ ${ID} == ubuntu && ${VERSION_ID} == 24.04 ]] || { echo 'Ubuntu 24.04 required.' >&2; exit 1; }
[[ $(dpkg --print-architecture) == arm64 ]] || { echo 'Selected target is ARM64.' >&2; exit 1; }

# apt verifies signed repository metadata; curl downloads Docker's repository key.
apt-get update
apt-get install -y ca-certificates curl awscli
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
cat > /etc/apt/sources.list.d/docker.sources <<'EOF'
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: noble
Components: stable
Architectures: arm64
Signed-By: /etc/apt/keyrings/docker.asc
EOF
apt-get update
# Exact versions confirmed in Docker's official noble/arm64 package index.
# Refresh/review these pins before cloud authorization; do not silently substitute.
apt-get install -y \
  docker-ce=5:29.2.0-1~ubuntu.24.04~noble \
  docker-ce-cli=5:29.2.0-1~ubuntu.24.04~noble \
  containerd.io=2.4.2-4~ubuntu.24.04~noble \
  docker-buildx-plugin=0.39.1-1~ubuntu.24.04~noble \
  docker-compose-plugin=5.0.2-1~ubuntu.24.04~noble
systemctl enable --now docker
install -d -m 0755 /opt/finsight/releases
install -d -m 0700 /etc/finsight /var/lib/finsight-staging
install -d -m 0700 -o 10001 -g 10001 /var/backups/finsight
# Do not grant ordinary users docker-group/root-equivalent access.
docker version
docker compose version
docker info --format 'Architecture={{.Architecture}} Memory={{.MemTotal}} CPUs={{.NCPU}}'
aws --version
df -h /
free -h
echo 'Host packages installed. No application secrets, data, or containers were created.'
