#!/usr/bin/env bash
# Build frontend di mesin pengembang (bukan di server kecil), hasilnya ke deploy/frontend-dist.
# Next.js standalone = JavaScript murni (aplikasi tidak memakai next/image/sharp), jadi build
# dari macOS atau Linux mana pun bisa dijalankan di container Linux.
#   bash deploy/build-frontend.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/deploy/frontend-dist"
cd "$ROOT/frontend"
npm ci --no-audit --no-fund
rm -rf .next
# rewrites /api -> backend dibakukan saat build: di container, backend bernama "backend"
BACKEND_URL=http://backend:4000 NEXT_TELEMETRY_DISABLED=1 npx next build
rm -rf "$OUT" && mkdir -p "$OUT"
cp -R .next/standalone/. "$OUT/"
mkdir -p "$OUT/.next" && cp -R .next/static "$OUT/.next/static"
[[ -d public ]] && cp -R public "$OUT/public"
# biner native khusus macOS tidak dipakai saat runtime; buang supaya image kecil dan bersih
rm -rf "$OUT/node_modules/@img" "$OUT/node_modules/sharp" "$OUT/node_modules/@next/swc-"* 2>/dev/null || true
cat > "$OUT/Dockerfile" <<'EOF'
FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN addgroup -S sandi && adduser -S sandi -G sandi
COPY --chown=sandi:sandi . .
USER sandi
EXPOSE 3000
CMD ["node", "server.js"]
EOF
echo "frontend siap di $OUT ($(du -sh "$OUT" | cut -f1))"
