# Deploy ke sandichain.web.id

Satu server Linux (Ubuntu 22.04/24.04 atau Debian 12) menjalankan semuanya: jaringan Fabric, PostgreSQL, S3, Vault, backend, KeyGuard, dan frontend, dengan nginx + HTTPS di depan. Minimal 4 vCPU, 8 GB RAM, 40 GB disk.

```
internet ──443──> nginx ──> frontend :3000 (container) ──/api──> backend :4000 ──> Fabric, Postgres, S3, KeyGuard ──> Vault
```

Hanya port 22, 80, dan 443 yang terbuka. Port Fabric, Postgres, S3, dan Vault ditutup dari luar oleh `server-setup.sh`.

## Langkah

1. **DNS:** record A `@` dan `www` mengarah ke IP server. Mode *DNS only* (tanpa proxy) sampai HTTPS jalan.
2. **Persiapan server (sekali, perlu sudo):**
   ```bash
   sudo bash deploy/server-setup.sh $USER
   ```
   Lalu logout dan login lagi agar grup `docker` berlaku.
3. **Deploy aplikasi (tanpa sudo):**
   ```bash
   bash deploy/deploy.sh
   ```
   Menyalakan semuanya, menjalankan `vault-setup`, lalu mengisi data demo (`seed-demo.mjs`).
4. **nginx + HTTPS (sekali, perlu sudo):**
   ```bash
   sudo cp deploy/nginx-sandichain.conf /etc/nginx/sites-available/sandichain
   sudo ln -sf /etc/nginx/sites-available/sandichain /etc/nginx/sites-enabled/sandichain
   sudo rm -f /etc/nginx/sites-enabled/default && sudo nginx -t && sudo systemctl reload nginx
   sudo certbot --nginx -d sandichain.web.id -d www.sandichain.web.id --redirect -m <email> --agree-tos
   ```

## Perawatan

- **Perbarui kode:** salin kode terbaru ke server, lalu `bash deploy/deploy.sh` lagi. Dokumen dan ledger tetap.
- **Jangan restart container `vault`.** Vault berjalan dalam dev mode (in-memory): restart menghapus kunci, dan dokumen lama tidak bisa dibuka lagi. Jika terjadi, `bash deploy/deploy.sh --reset` untuk mulai dari nol (data demo diisi ulang).
- **Sebelum demo:** `cd backend && npm run seed -- http://127.0.0.1:3000 --aktivitas` sekitar 30 menit sebelumnya, agar panel risiko dan alert terlihat ramai.
- **Log:** `docker compose logs -f backend keyguard frontend`.
