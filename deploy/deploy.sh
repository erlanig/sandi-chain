#!/usr/bin/env bash
# Deploy SANDI-Chain di server (tanpa sudo; jalankan server-setup.sh dulu). Dari root repo:
#   bash deploy/deploy.sh            # pasang atau perbarui
#   bash deploy/deploy.sh --reset    # hapus jaringan & data lalu mulai dari nol
# Langkah: jaringan Fabric -> Postgres/S3/Vault -> .env -> enroll -> Vault terpisah (KeyGuard)
#          -> backend, KeyGuard, frontend dalam container -> seed data demo.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
DOMAIN="${DOMAIN:-sandichain.web.id}"
log() { echo -e "\n>> $*"; }
# Server kecil/bersama: pakai override (frontend hasil build-frontend.sh, batas memori)
export HOST_UID="$(id -u)" HOST_GID="$(id -g)"   # dipakai compose.server.yml
COMPOSE=(docker compose -f docker-compose.yml)
[[ -d deploy/frontend-dist ]] && COMPOSE+=(-f deploy/compose.server.yml)
# Go untuk mengemas chaincode: pakai yang ada, atau pasang di home tanpa sudo
if ! command -v go >/dev/null; then
  if [[ ! -x "$HOME/.local/go/bin/go" ]]; then
    echo ">> Memasang Go 1.22 di ~/.local/go"
    mkdir -p "$HOME/.local" && curl -fsSL https://go.dev/dl/go1.22.12.linux-amd64.tar.gz | tar -C "$HOME/.local" -xz
  fi
  export PATH="$HOME/.local/go/bin:$PATH"
fi
envset() { # file key value: set atau tambah baris KEY=VALUE
  if grep -q "^$2=" "$1"; then sed -i "s|^$2=.*|$2=$3|" "$1"; else echo "$2=$3" >> "$1"; fi
}

if [[ "${1:-}" == "--reset" ]]; then
  log "Reset: mematikan aplikasi, infrastruktur, dan jaringan Fabric"
  "${COMPOSE[@]}" --profile app down -v || true
  (cd fabric-samples/test-network 2>/dev/null && ./network.sh down) || true
  rm -rf backend/wallet backend/cards backend/config/users.json backend/keyguard.env
fi

# 1. Jaringan Fabric (dilewati bila peer sudah jalan)
if ! docker ps --format '{{.Names}}' | grep -q '^peer0.org1.example.com$'; then
  log "Menyalakan jaringan Fabric (pertama kali 5-10 menit)"
  bash ./scripts/network-up.sh
else
  log "Jaringan Fabric sudah jalan"
fi

# 2. Infrastruktur off-chain
log "PostgreSQL, S3, Vault"
"${COMPOSE[@]}" up -d postgres s3 vault
for i in $(seq 1 30); do curl -sf http://127.0.0.1:8200/v1/sys/health >/dev/null && break; sleep 1; done

# 3. backend/.env untuk produksi demo
cd backend
if [[ ! -f .env ]]; then
  log "Membuat backend/.env"
  cp .env.example .env
  envset .env JWT_SECRET "$(openssl rand -hex 32)"
fi
envset .env COOKIE_SECURE true
envset .env SIGNING_MODE server          # juri tidak perlu impor kartu identitas
envset .env FABRIC_TEST_NETWORK ../fabric-samples/test-network

# 4. Identitas personel (Fabric CA) bila belum ada
npm ci --no-audit --no-fund
if [[ ! -f config/users.json ]]; then
  log "Mendaftarkan personel ke Fabric CA"
  npm run enroll
fi

# 5. Vault dengan pemisahan wewenang. Vault dev mode in-memory: setiap Vault restart, kunci hilang
#    dan token lama tidak berlaku, jadi langkah ini dijalankan ulang tiap deploy.
log "Vault: token backend (buat DEK) dan token KeyGuard (decrypt) terpisah"
OUT="$(bash ../scripts/vault-setup.sh)"
envset .env VAULT_TOKEN "$(echo "$OUT" | sed -n 's/^VAULT_TOKEN=//p')"
envset .env KEYGUARD_SECRET "$(echo "$OUT" | sed -n '/backend\/.env/,/keyguard.env/s/^KEYGUARD_SECRET=//p' | head -1)"
envset .env KEYGUARD_URL http://keyguard:4100
{ echo "$OUT" | sed -n '/keyguard.env/,$p' | grep -E '^(KEYGUARD_VAULT_TOKEN|KEYGUARD_SECRET)='; } > keyguard.env
chmod 600 .env keyguard.env
cd "$ROOT"

# 6. Aplikasi
log "Build dan jalankan backend, KeyGuard, frontend"
"${COMPOSE[@]}" --profile app up -d --build
for i in $(seq 1 60); do curl -sf http://127.0.0.1:3000/api/health >/dev/null && break; sleep 2; done
curl -sf http://127.0.0.1:3000/api/health >/dev/null || { echo "Backend belum sehat. Lihat: docker compose logs backend keyguard frontend"; exit 1; }

# 7. Data demo untuk juri
log "Seed data demo"
(cd backend && node scripts/seed-demo.mjs http://127.0.0.1:3000) || echo "!! Seed melaporkan langkah yang perlu dicek (lihat di atas)."

log "Selesai. Portal: https://$DOMAIN (pasang nginx + certbot bila belum, lihat deploy/README.md)"
