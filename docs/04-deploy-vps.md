# Deploy Mince ke VPS baru — step-by-step

> Prasyarat: VPS Ubuntu 22.04/24.04, akses root, domain mengarah ke VPS (A record).
> Ikuti RULES.md selalu. Lapis 6 AGENTS.md lolos semua di bawah.

## 1. Persiapan VPS
```bash
apt update && apt upgrade -y
apt install -y docker.io docker-compose-plugin apache2 python3-venv
# Tailscale opsional (akses admin via funnel)
curl -fsSL https://tailscale.com/install.sh | sh
```

## 2. Clone repo & jalankan installer
```bash
git clone <repo-url> /root/mince
bash /root/mince/installer/install-mince.sh
```
Installer melakukan: preflight port → .env (password random, chmod 600) → docker compose (mariadb+adminer+directus) → init.sql → grants → backend systemd enabled → Apache vhost + ProxyPass → smoke test.

## 3. Isi manual
- `MINCE_LLM_API_KEY` di `/opt/mince/.env` (dari vault, jangan via chat)
- `MINCE_PUBLIC_DOMAIN` = domain final

## 4. HTTPS
- Certbot: `apt install certbot python3-certbot-apache && certbot --apache -d domain`
- Atau Tailscale funnel jika pakai pola Tree: masukkan route ke `restore_funnel.sh` agar tahan reboot.

## 5. Deploy widget
- Salin `widget/mince-widget.js` ke `/var/www/mince/` + `demo.html` (config `apiUrl` mengarah ke domain).
- Cache-bust `?v=1`.

## 6. Verifikasi akhir (bukti real, jangan klaim dulu)
- [ ] `ss -tln` — port 8090/8055/8080/3306 sesuai rencana, tidak bentrok
- [ ] `systemctl is-active mince-backend` = active; `systemctl is-enabled` = enabled
- [ ] reboot test: semua service jalan lagi (lapis 5)
- [ ] `curl -X POST https://domain/api/chat -d '{"session_id":"t","message":"kamu siapa?"}'` → menyebut **Mince**
- [ ] Chat uji "Aku Tes" → "20" → "Cirebon" → "SMK" → `SELECT ... FROM profiles` terisi → `/delete` → COUNT=0
- [ ] Kuota: chat ke-4 dengan intent kerja → blocked
- [ ] Directus login + Insights chart pencaker/hari

## 7. Monitoring (lapis 6)
- Log backend via journald (`journalctl -u mince-backend`)
- Notif Telegram: systemd `OnFailure` → webhook (pola alert-once/recover-once, anti-spam)

## Rollback
- Semua overwrite file WAJIB `.bak-<alasan>` dulu. DB besar → backup tar.gz sebelum migrasi.
