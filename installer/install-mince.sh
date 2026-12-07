#!/usr/bin/env bash
# install-mince.sh — Installer Mince untuk VPS baru (Ubuntu 22.04/24.04)
# Ikuti RULES.md. Jalankan sebagai root. Idempotent: aman dijalankan ulang.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALL_DIR="/opt/mince"
echo "🌙 Mince installer — repo: $REPO_DIR"

# ---------- 0. Preflight ----------
[ "$(id -u)" -eq 0 ] || { echo "ERROR: jalankan sebagai root"; exit 1; }
for cmd in docker ss python3 openssl; do
  command -v "$cmd" >/dev/null || { echo "ERROR: $cmd tidak ada — install dulu (docker: apt install docker.io docker-compose-plugin)"; exit 1; }
done
# cek port bentrok (aturan AGENTS.md: ss -tln dulu)
for p in 3306 8055 8080 8090; do
  if ss -tln | grep -q ":$p "; then echo "WARNING: port $p sudah terpakai — pastikan bukan konflik, atau ubah compose"; fi
done

# ---------- 1. Salin installer ke /opt/mince ----------
mkdir -p "$INSTALL_DIR"
cp -r "$REPO_DIR/installer/." "$INSTALL_DIR/"
cd "$INSTALL_DIR"

# ---------- 2. .env ----------
if [ ! -f .env ]; then
  rnd() { openssl rand -base64 24 | tr -d '/+=' | head -c 28; }
  sed \
    -e "s/MARIADB_ROOT_PASSWORD=GENERATE_RANDOM/MARIADB_ROOT_PASSWORD=$(rnd)/" \
    -e "s/MINCE_DB_PASSWORD=GENERATE_RANDOM/MINCE_DB_PASSWORD=$(rnd)/" \
    -e "s/DIRECTUS_ADMIN_PASSWORD=GENERATE_RANDOM/DIRECTUS_ADMIN_PASSWORD=$(rnd)/" \
    -e "s/MINCE_LLM_API_KEY=GENERATE_FROM_VAULT/MINCE_LLM_API_KEY=ISI_MANUAL/" \
    mince.env.example > .env
  chmod 600 .env
  echo "✅ .env dibuat (password random) — MINCE_LLM_API_KEY diisi manual"
else
  echo "ℹ️  .env sudah ada — dipakai"
fi
set -a; source .env; set +a

# ---------- 3. Docker stack (mariadb + adminer + directus) ----------
docker compose up -d
echo "Menunggu MariaDB healthy..."
for i in $(seq 1 30); do
  docker exec mince_db healthcheck.sh --connect --innodb_initialized >/dev/null 2>&1 && break
  sleep 2
done

# ---------- 4. Grants backend (user compose sudah ada; tambah grants backend host) ----------
docker exec mince_db mariadb -uroot -p"$MARIADB_ROOT_PASSWORD" mince_db <<SQL
CREATE USER IF NOT EXISTS '${MINCE_DB_USER}'@'172.%' IDENTIFIED BY '${MINCE_DB_PASSWORD}';
GRANT ALL PRIVILEGES ON mince_db.* TO '${MINCE_DB_USER}'@'172.%';
FLUSH PRIVILEGES;
SQL
echo "✅ DB + grants"

# ---------- 5. Backend + systemd ----------
if [ -d "$REPO_DIR/backend" ]; then
  cp -r "$REPO_DIR/backend" /opt/mince-backend
  cd /opt/mince-backend
  python3 -m venv venv 2>/dev/null || true
  ./venv/bin/pip install -q -r requirements.txt 2>/dev/null || echo "ℹ️  requirements kosong — pip install manual"
  cat > /etc/systemd/system/mince-backend.service <<UNIT
[Unit]
Description=Mince Backend
After=network-online.target docker.service
[Service]
EnvironmentFile=$INSTALL_DIR/.env
Environment=MINCE_DB_HOST=127.0.0.1
WorkingDirectory=/opt/mince-backend
ExecStart=/opt/mince-backend/venv/bin/python backend.py
Restart=always
[Install]
WantedBy=multi-user.target
UNIT
  systemctl daemon-reload
  systemctl enable --now mince-backend
  echo "✅ systemd mince-backend enabled (tahan reboot — lapis 5)"
else
  echo "⚠️  backend/ belum ada di repo — skip (deploy docker compose saja)"
fi

# ---------- 6. Apache vhost (kalau apache terpasang) ----------
if command -v apache2 >/dev/null; then
  cat > /etc/apache2/sites-available/mince.conf <<VHOST
<VirtualHost *:80>
  ServerName ${MINCE_PUBLIC_DOMAIN}
  DocumentRoot /var/www/mince
  <Directory /var/www/mince> Require all granted </Directory>
  ProxyPass /api/chat  http://127.0.0.1:${MINCE_PORT}/chat
  ProxyPassReverse /api/chat http://127.0.0.1:${MINCE_PORT}/chat
  ProxyPass /api/history http://127.0.0.1:${MINCE_PORT}/history
  ProxyPass /api/delete http://127.0.0.1:${MINCE_PORT}/delete
  ProxyPass /api/delete_sessions http://127.0.0.1:${MINCE_PORT}/delete_sessions
  ProxyPass /api/quota http://127.0.0.1:${MINCE_PORT}/quota
  ProxyPass /api/report http://127.0.0.1:${MINCE_PORT}/report
  ProxyPass /api/ip http://127.0.0.1:${MINCE_PORT}/ip
</VirtualHost>
VHOST
  a2enmod proxy proxy_http >/dev/null 2>&1 || true
  a2ensite mince && systemctl reload apache2
  echo "✅ Apache vhost + ProxyPass /api/* (endpoint privasi ikut — RULES poin 3)"
fi

# ---------- 7. Smoke test ----------
echo "== SMOKE TEST =="
docker exec mince_db mariadb -uroot -p"$MARIADB_ROOT_PASSWORD" mince_db -e "SHOW TABLES;" | sed 's/^/  DB: /'
curl -fsS "http://127.0.0.1:8055/server/info" >/dev/null 2>&1 && echo "  Directus: OK" || echo "  Directus: CEK MANUAL (login via /)"
if systemctl is-active --quiet mince-backend; then
  curl -fsS -X POST "http://127.0.0.1:${MINCE_PORT}/chat" -H 'Content-Type: application/json' \
    -d '{"session_id":"install-smoke","message":"kamu siapa?"}' | head -c 200; echo "  ← balasan harus menyebut 'Mince' (tes identitas soul)"
fi

echo "🌙 SELESAI. Ringkasan:"
echo "   DB admin    : Adminer http://127.0.0.1:8080 (via SSH tunnel)"
echo "   Panel       : Directus http://127.0.0.1:8055 (cred di .env)"
echo "   Secret      : $INSTALL_DIR/.env (chmod 600 — JANGAN di-commit)"
echo "   Next        : HTTPS via certbot/funnel + deploy widget ke /var/www/mince"
