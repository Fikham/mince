# Mince API Spec v1 (kontrak dibekukan — ganti host = ganti apiUrl saja)

Semua JSON. Backend listen :8090. Lewat web: `/api/*` → ProxyPass ke `:8090/*`.

## POST /chat
Body:
```json
{"session_id": "uuid", "message": "teks user", "visitor_id": "uuid", "platform": "web|telegram"}
```
- `session_id` & `visitor_id` dari localStorage widget (1 visitor = 1 sesi berlanjut).
- Telegram: `visitor_id = "tg-<telegram_user_id>"` → 1 akun = 1 kuota.
Resp: `{"reply": "teks", "quota": {"used": 1, "limit": 3}}`
- **Kuota gate**: hanya pesan yang cocok `is_job_search()` makan kuota (limit 3/hari, ANGKA KERAS).
- Pesan block kuota (satu konstanta, jangan hardcode banyak tempat) + sebut channel resmi Mince.

## GET /history?visitor=<id>[&detail=1]
- Tanpa detail: `{visitor, sessions:[{session_id,name,ip,msgs,time}]}`
- `detail=1`: + `profile` (name/ip/region/education) & `session_id` per pesan (10 pesan terakhir per sesi).
- Timestamp = naive WIB TANPA `Z` — frontend dilarang menambah `Z` (jam geser +7).

## POST /delete
Body `{"visitor_id": id}` → hapus chat+sessions+profiles+kuota → `{"deleted":{chat,sessions,profiles,quota}}`
## POST /delete_sessions
Body `{"visitor_id": id, "session_ids": [...]}` → hapus per sesi.

## GET /quota?user=<visitor_id>
`{"used": n, "limit": 3}` — feed command /kuota.

## POST /report
Body `{"session_id": id, "message_id": n, "snippet": "teks"}` → tabel `chat_reports`.

## GET /ip
IP publik visitor (widget tampilkan di History).

## GET /health
`{"status":"ok","kb_count": n, ...}` — smoke test pasca deploy.

## Profil otomatis (side-effect /chat)
- Pola "Aku/Saya X" → name (name-gate: hanya direkam kalau bot sebelumnya tanya nama, ATAU perkenalan eksplisit).
- Jawaban pendek (umur/pendidikan/kota) → isi field yang masih kosong saja.
- Seed "Anonim" ditimpa saat nama asli diketahui.
- ⚠️ BUG TERBUKA: profil massal Anonim 7 Des 2026 — lihat RULES.md poin 4 sebelum rilis.
