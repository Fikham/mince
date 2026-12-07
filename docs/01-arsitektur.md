# Arsitektur Mince

## Diagram
Lihat README.md. Ringkas:
- **Web tier**: Apache (HTTPS) — static widget + ProxyPass /api/* → backend :8090
- **App tier**: backend Python (Flask stdlib) — chat, kuota, privasi, soul LLM
- **Data tier**: MariaDB mince_db — satu sumber data
- **Panel**: Directus :8055 (baca DB sama), Adminer :8080 (admin DB), keduanya bind 127.0.0.1 + proxy auth
- **Agent AI**: backend memanggil LLM provider dengan soul; opsi lanjutan: agent Hermes "Mince" sebagai service terpisah, kontrak tetap HTTP JSON /chat

## Perbedaan dgn setup Min C di Tree
| Aspek | Min C (Tree, legacy) | Mince (VPS baru) |
|---|---|---|
| Nama | Min C / CariLokerCirebon | Mince |
| Widget | carailoci-widget.js :8096 | mince-widget.js :80 |
| DB | cariloci_db | mince_db |
| Deploy | manual evolusi | installer-mince.sh idempotent |
| LLM | LightVela (soul di file) | LightVela via .env |
| Tailscale | funnel Tree | certbot/funnel VPS |

## Prinsip perubahan
- Setiap patch eksklusif: satu niat = satu area (UI ≠ logic ≠ branding). Detail di RULES.md.
- Aturan 6 lapis + kuota 3x + privasi user + name-gate = lock, lihat RULES.md.
