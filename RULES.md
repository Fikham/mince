# 🔒 RULES — Aturan Keras Mince (TIDAK BOLEH DILANGGAR)

> File ini adalah pagar. **Setiap update UI/logic WAJIB membaca file ini dulu.**
> Jika sebuah patch mengubah salah satu poin di bawah tanpa approval eksplisit Papa → patch DITOLAK.
> Prinsip: **perubahan bersifat eksklusif** — patch spacing tidak boleh menyentuh logic, patch logic tidak boleh menyentuh branding, dst.

## 1. Branding dua lapis (jangan ubah sebagian)
- Nama bot ada di DUA tempat dan HARUS sinkron:
  1. Frontend `widget/mince-widget.js` (sapaan, header, footer)
  2. Soul LLM `backend/soul.md` + fallback string di `backend/backend.py`
- Mengubah nama hanya di frontend = LLM tetap menyebut nama lama. WAJIB dua-duanya + restart backend + tes identitas (`payload {"session_id":"tes","message":"kamu siapa?"}` harus menyebut nama baru).

## 2. Fundamental 6 lapis — TIDAK boleh diubah
1. Rules file (file ini)
2. Testing — smoke test tiap perubahan (syntax check + curl endpoint + E2E chat)
3. Database — MariaDB terpisah dari UI; schema di `installer/init.sql`
4. Env variables — secret di `.env` chmod 600, DILARANG hardcode di kode/log/chat
5. Deploy — systemd/docker service enabled + tahan reboot
6. Monitoring — log error + notif (pola alert-once/recover-once)

## 3. Data & privasi user
- Kuota loker **3x/hari/user** di `POST /chat` — hanya pesan yang cocok `is_job_search()` yang makan kuota. Angka & gerbang intent TIDAK BOLEH diubah tanpa approval Papa.
- Endpoint privasi WAJIB ada: `GET /history?visitor=`, `POST /delete`, `POST /delete_sessions`. User harus bisa hapus datanya sendiri.
- OPSEC UI: teks yang tampil ke user JANGAN menyebut istilah teknis (nama DB, panel, API, field). Istilah teknis hanya di kode internal.
- Timestamp backend = naive WIB (UTC+7) TANPA suffix `Z`. Frontend dilarang menambah `Z` saat parse — jam akan geser +7.

## 4. Profil otomatis (upsert)
- Nama direkam HANYA saat: (a) pola perkenalan eksplisit ("Aku/Saya X"), atau (b) pesan bot sebelumnya sedang bertanya nama (name-gate via `prev_bot_msg`).
- Jawaban onboarding pendek (umur/pendidikan/kota) diisi ke field yang MASIH KOSONG — jangan menimpa field terisi.
- Seed "Anonim"/"-" WAJIB ditimpa saat nama asli diketahui (`COALESCE` pattern).
- ⚠️ Regressi tercatat 7 Des 2026: profil massal jadi "Anonim" padahal alur tanya-umur jalan. Root cause belum difix — WAJIB diinvestigasi SEBELUM rilis Mince v1. Tes E2E wajib: chat "Aku X" → "20" → "Cirebon" → "SMK" → SELECT profiles terisi semua, lalu `/delete` visitor uji.

## 5. Sesi & kuota lintas platform
- `session_id` widget disimpan di **localStorage** (bukan sessionStorage) — 1 visitor = 1 sesi berlanjut.
- Kuota lintas platform: bot Telegram kirim `visitor_id="tg-<telegram_user_id>"` → 1 akun = 1 kuota.

## 6. Quick reply & flow guided
- Quick reply apa pun HARUS lewat `doSend()` → API biasa (terrecord di chat history). DILARANG flow guided dengan intercept lokal — itu penyebab data tidak terecord + bot mengulang pertanyaan.
- Teks tombol quick reply harus netral (hindari kata "kerja/loker" — lolos `is_job_search()` dan makan kuota).

## 7. Frontend bulletproof (aturan AGENTS.md)
- SVG+SMIL+JS klasik, library LOKAL. DILARANG importmap/CDN ES module, DILARANG three.js r150+.
- UI tetap tampil walau JS gagal (progressive enhancement).
- Widget = 1 file self-contained (aset base64 inline). Dilarang redraw aset; aset baru hanya dari crop materi desain resmi.

## 8. SOP deploy (tidak boleh dilewati)
- Backup `.bak-<alasan>` SEBELUM overwrite file mana pun.
- Edit file besar: scp ke lokal → patch dengan `assert old in s` → syntax check (`node --check`) → scp balik via /tmp → sudo cp.
- Endpoint backend baru yang dipakai widget WAJIB dapat ProxyPass di vhost Apache; verifikasi curl, 404 = proxy belum ada.
- Verifikasi akhir SELALU dari luar (funnel ON) atau lokal (funnel OFF) + cache-bust `?v=N`.
- Setelah deploy: log progress di memory2.md (append-only) + laporan bukti real ke Papa. GAK BOLEH klaim selesai tanpa output command.

## 9. Palet & aset Min C (acuan visual Mince)
- Header `linear-gradient(135deg,#0C183E,#213A8C)`, bubble user `#424DE3→#305CE1`, chip `#EDEEFF`/teks `#3D3A8C`, chat bg `#EEF2FA`, aksen `#424DE3`.
- Badge "AI" = class `.aitag` (putih/navy) — jangan restyle `.badge` (milik chip "Asisten Rekrutmen").

## 10. Perubahan aturan
- Aturan di file ini hanya boleh diubah oleh Papa (Fikham). AI dilarang edit file ini diam-diam.
- Setiap PR/commit yang menyentuh logic WAJIB menyebut poin mana di file ini yang terdampak.
