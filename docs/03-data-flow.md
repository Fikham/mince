# Data Flow Mince — Backend ↔ MariaDB ↔ Directus

## Prinsip sumber tunggal
- MariaDB `mince_db` = satu-satunya sumber data. Directus = lapisan API/panel di atas DB yang sama → row baru otomatis tampak, TANPA job sync. Collection "diam" = backend tidak pernah INSERT ke situ, bukan sync rusak.
- Backend = satu-satunya penulis. Insert paths: chat_history + sessions tiap chat; profiles via upsert otomatis (pola perkenalan/onboarding).

## Alur chat
```
Widget (visitor_id + session_id dari localStorage)
  → POST /api/chat (Apache proxy)
  → backend: FK auto-seed profil "Anonim" bila user baru → INSERT session
  → kuota gate (is_job_search? → quota_incr, limit 3/hari)
  → soul LLM (backend/soul.md + provider API)
  → INSERT chat_history (user & bot)
  → balasan JSON
```

## Profil otomatis (upsert)
- Ambil `prev_profile` dulu (jangan menimpa field terisi).
- Name-gate: nama percakapan direkam hanya saat pesan bot sebelumnya bertanya nama (`prev_bot_msg` = hist[-2]); "nama saya X" eksplisit selalu jalan.
- Seed "Anonim"/"-" ditimpa via COALESCE pattern.
- PITFALL: regex/transformasi field harus di dalam guard `if x is not None` — satu crash silent = semua penyimpanan profil gagal diam-diam (symptom: chat terecord tapi profil tetap Anonim). Cek journal: `grep "[profile]"`.

## Verifikasi sinkronisasi panel (diagnosis "datanya sedikit")
1. Baca angka persis ("1-25 of N" → N items; bukan bug).
2. Count per tabel + `SELECT MAX(created_at)` — tabel mana hidup/beku.
3. `grep -n "INSERT\|def " backend.py` — buktikan jalur insert ada/tidak.
4. Baru bicara "hilang/bug" setelah bukti 2 & 3.

## KB lowongan (RSS feed + cron feed)
- Sumber: RSS `https://carilokercirebon.com/feed/` (8 hal × 10 item) → scrape detail per artikel → `cariloci_kb.json` (tulis atomik).
- Refresh: systemd timer `cariloci-kb-feed.timer` tiap 5 menit → `kb_feed_poll.py` (cek page 1 feed 1 request; full refresh hanya bila ada link baru / entri expired).
- Lowongan tanpa closing tetap masuk; expired di-prune otomatis saat siklus cron feed. Detail: `docs/06-kb-rss-feed.md`.

## Directus gotcha
- Tabel baru via DDL → `docker restart` container directus (schema cache).
- Token login: POST /auth/login → token di `data.access_token` (bukan data.token), hidup 15 menit.
- Insights chart: X-Axis pakai field timestamp (`date_created`), BUKAN ID (garis acak).

## Metrik pengunjung
- Pengunjung chat/hari = `COUNT(DISTINCT user_id)` per `DATE(created_at)` dari sessions.
- Pengunjung halaman butuh CustomLog vhost (terpisah).
- Anomali bot: 1 visitor 10–23 sesi/hari → sebut di laporan, bandingkan minggu lalu.
