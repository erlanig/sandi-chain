#!/usr/bin/env bash
# Persiapan server sekali jalan (Ubuntu 22.04/24.04 atau Debian 12). Jalankan dengan sudo:
#   sudo bash deploy/server-setup.sh <user-deploy>
# Memasang Docker, Node.js 22, Go, nginx, certbot, jq, git; memasukkan user ke grup docker;
# dan membuka firewall hanya untuk SSH, HTTP, HTTPS. Aman dijalankan ulang.
set -euo pipefail
DEPLOY_USER="${1:-${SUDO_USER:-}}"
[[ $EUID -eq 0 ]] || { echo "Jalankan dengan sudo."; exit 1; }
[[ -n "$DEPLOY_USER" ]] || { echo "Pakai: sudo bash deploy/server-setup.sh <user>"; exit 1; }
. /etc/os-release
echo ">> $PRETTY_NAME, user deploy: $DEPLOY_USER"

export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y ca-certificates curl gnupg git jq openssl nginx certbot python3-certbot-nginx ufw golang-go

# Docker Engine + compose plugin dari repositori resmi Docker
if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/$ID $VERSION_CODENAME stable" > /etc/apt/sources.list.d/docker.list
  apt-get update -y
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
usermod -aG docker "$DEPLOY_USER"
systemctl enable --now docker

# Node.js 22 (backend scripts: enroll, seed) dari repositori resmi NodeSource
if ! node -v 2>/dev/null | grep -q '^v22'; then
  curl -fsSL https://deb.nodesource.com/setup_22.x | bash -
  apt-get install -y nodejs
fi

# Go dipakai network.sh untuk mengemas chaincode; versi apt lama? pasang 1.22 resmi
GOV=$(go version 2>/dev/null | grep -oE 'go1\.[0-9]+' | cut -d. -f2 || echo 0)
if (( ${GOV:-0} < 22 )); then
  ARCH=$(dpkg --print-architecture)
  curl -fsSL "https://go.dev/dl/go1.22.12.linux-$ARCH.tar.gz" -o /tmp/go.tgz
  rm -rf /usr/local/go && tar -C /usr/local -xzf /tmp/go.tgz && rm /tmp/go.tgz
  ln -sf /usr/local/go/bin/go /usr/local/bin/go
fi

# Firewall: hanya SSH, HTTP, HTTPS. Port Fabric, Postgres, S3, Vault tidak boleh terbuka ke internet.
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw --force enable

# Docker menulis aturan iptables sendiri dan melewati ufw untuk port yang dipublikasikan.
# Tutup port test-network Fabric (dipublikasikan ke 0.0.0.0) dari luar lewat chain DOCKER-USER.
EXT_IF=$(ip route show default | awk '{print $5; exit}')
for p in 7050 7051 7053 7054 8054 9051 9054 9443 9444 9445 17054 18054 19054; do
  iptables -C DOCKER-USER -i "$EXT_IF" -p tcp --dport "$p" -j DROP 2>/dev/null || iptables -I DOCKER-USER -i "$EXT_IF" -p tcp --dport "$p" -j DROP
done
apt-get install -y iptables-persistent >/dev/null 2>&1 || true
netfilter-persistent save >/dev/null 2>&1 || true

echo
echo ">> Selesai. Versi:"
docker --version; docker compose version; node -v; go version; nginx -v 2>&1
echo ">> Logout lalu login ulang sebagai $DEPLOY_USER agar grup docker berlaku."
