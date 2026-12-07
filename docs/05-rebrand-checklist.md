# Rebrand Checklist — Min C → Mince (dua lapis, WAJIB lengkap)

## Lapis 1 — Frontend (widget/mince-widget.js)
- [ ] BOT_NAME → "Mince"
- [ ] Sapaan pembuka: "Aku Mince, asisten rekrutmen AI dari <domain>"
- [ ] Header: "Mince AI · Asisten Rekrutmen"
- [ ] Footer: "Powered by <domain>"
- [ ] Pesan block kuota → sebut channel resmi Mince (SATU konstanta)
- [ ] Grep `CariLoci|Loci|Min C|CariLokerCirebon` = **0**
- [ ] Palet visual tetap (RULES poin 9) — hanya nama & teks yang berubah
- [ ] Aset avatar: crop dari materi desain Mince, base64 inline (JANGAN redraw)

## Lapis 2 — Soul LLM (backend/soul.md + backend.py)
- [ ] Identitas soul → Mince + aturan keras "jangan pernah sebut nama lama"
- [ ] Fallback string di backend.py → Mince
- [ ] Reminder admin CS → handle Mince
- [ ] Grep `Loci|Min C` di backend.py = **0**
- [ ] `systemctl restart mince-backend` + is-active

## Tes identitas (payload BENAR)
```bash
curl -X POST localhost:8090/chat -H 'Content-Type: application/json' \
  -d '{"session_id":"tes-identitas","message":"kamu itu Min C kan?"}'
```
Ekspektasi: menyebut **Mince** + mengoreksi nama lama.
- Payload salah (`messages[]`) → "pesan kosong" = format salah, BUKAN soul belum ganti. Jangan false alarm.

## Deploy
- [ ] Backup `.bak-rebrand-<ts>` semua file yang disentuh
- [ ] `node --check` JS sebelum scp
- [ ] Verifikasi live: `curl localhost:8096/mince-widget.js | grep -c Mince` > 0, grep nama lama = 0
- [ ] Cache-bust `demo.html?v=N` + instruksi ke Papa
- [ ] Tes E2E chat + history + delete + kuota
- [ ] Append memory2.md + laporan bukti ke Papa
