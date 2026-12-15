# Mince — AI Recruitment Assistant (blueprint)

> Rebrand & replatform dari Min C (widget CariLokerCirebon.com di Tree) menjadi produk mandiri bernama **Mince**, siap deploy di VPS baru.
> **BACA DULU: [RULES.md](RULES.md) — aturan keras yang tidak boleh dilanggar tiap update.**

## Latar
Min C saat ini live di Tree (100.108.129.57): widget 1-file di Apache :8096, backend Python :8090, MariaDB `cariloci_db`, panel Directus :8055. Proyek Mince = dokumentasikan semua itu, rebrand jadi "Mince", dan siapkan installer untuk VPS baru.

## Arsitektur target (VPS baru)

```
                    ┌─────────────────────────────────────┐
  Browser user ───▶ │  Apache/Caddy (HTTPS, funnel/CF)    │
                    │   ├─ /            → static site     │
                    │   └─ /api/*       → backend :8090   │
                    └──────────────┬──────────────────────┘
                                   │
                    ┌──────────────▼──────────┐
                    │  Mince Backend (Python) │──▶ Soul LLM (provider API)
                    │  - /chat  (kuota gate)  │
                    │  - /history /delete     │
                    └──────────────┬──────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              ▼                    ▼                    ▼
      MariaDB mince_db      Adminer :8080        Directus :8055
      (chat_history,        (admin DB)           (panel real-time
       sessions, profiles,                       atas DB yang sama —
       quota, chat_reports)                      tanpa sync)
```

- **Satu sumber data**: MariaDB. Directus hanya lapisan API/panel di atas DB yang sama → row baru otomatis tampak, tanpa job sync.
- **AI Agent**: backend Mince memanggil LLM via provider API (LightVela) dengan soul di `backend/soul.md`. Nanti agent "Mince" versi Hermes bisa dijalankan sebagai service terpisah; kontrak tetap HTTP JSON `/chat`.
- **Adminer** untuk admin DB, **Directus** untuk panel non-teknis (lihat pencaker, chart Insights).

## Struktur repo

```
mince/
├─ RULES.md            ← ATURAN KERAS (baca sebelum commit apa pun)
├─ README.md
├─ docs/
│  ├─ 01-arsitektur.md
│  ├─ 02-api-spec.md        (kontrak JSON /chat, /history, /delete, /quota, /report)
│  ├─ 03-data-flow.md       (alas MariaDB→Directus, profil otomatis, kuota)
│  ├─ 04-deploy-vps.md      (step-by-step VPS baru dari nol)
│  ├─ 05-rebrand-checklist.md (Min C → Mince, dua lapis + grep 0)
│  └─ 06-kb-rss-feed.md     (KB lowongan: RSS feed + cron timer 5 mnt)
├─ widget/             (mince-widget.js — hasil rebrand, 1 file self-contained)
├─ backend/            (backend.py + soul.md + requirements.txt)
├─ installer/
│  ├─ install-mince.sh
│  ├─ cariloci-kb-feed.service / .timer  (cron feed KB 5 mnt)
│  ├─ docker-compose.yml   (mariadb + adminer + directus + apache)
│  ├─ init.sql             (schema mince_db lengkap + seed)
│  └─ mince.env.example    (template .env — TANPA secret asli)
└─ directus/           (schema collections + flows export)
```

## Installer `install-mince.sh` — rencana
1. Preflight: cek root/docker, `ss -tln` (port bentrok: 8090 backend, 8055 directus, 8080 adminer, 80 web)
2. `.env` generate (password random) → chmod 600
3. `docker compose up -d` (mariadb + adminer + directus)
4. `init.sql` → schema mince_db + grants untuk directus & backend
5. Backend: venv + systemd unit `mince-backend.service` (enabled)
6. Apache vhost + ProxyPass `/api/*` → :8090, certbot/funnel HTTPS
7. Smoke test otomatis: curl `/api/chat` (tes identitas soul), `/api/history`, `/api/quota`, Directus login
8. Cetak ringkasan URL + credential lokasi (bukan isi secret)

## Rebrand Min C → Mince — checklist dua lapis
1. Widget: ganti BOT_NAME, sapaan pembuka, header, footer, branding "Powered by" → grep `CariLoci|Loci|Min C` = 0
2. Soul: `soul.md` identitas Mince + aturan "jangan sebut nama lama" + fallback string di backend.py → grep `Loci|Min C` = 0 di .py
3. Restart backend + tes identitas via payload benar
4. Aset: avatar dari crop materi desain (base64 inline), tidak redraw
5. Kuota message tetap sebut channel resmi Mince (satu konstanta)

## Status
- [x] Rumusan & blueprint (file ini)
- [x] RULES.md (pagar aturan)
- [ ] Investigasi bug "profil Anonim" (pre-existing 7 Des) — WAJIB sebelum v1
- [ ] Export kode Min C live dari Tree → rebrand → test
- [ ] installer .sh + docker-compose + init.sql
- [ ] docs 01–05
- [ ] Push GitHub

## Referensi
- Skill ops harian Min C (Tree): `widget-minc-rebrand`, `minc-data-flow` (di Hermes Moonafic-ham)
- AGENTS.md Kitab Suci AI Keluarga
