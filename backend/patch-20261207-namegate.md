# PATCH 2026-12-07: Fix bug profil "Anonim" (name gate regex)

## Akar masalah
Name gate di `mdb_upsert_profile()` cuma kenal pola `boleh tahu nama` / `nama kamu`.
Bot (demo v3) bertanya **"Boleh tau namamu?"** → regex gagal match → nama dibuang → profil tersimpan "Anonim".
Age tetap tercatat (pola berbeda) — bukti DB: profil age terisi, name='Anonim'.

## Patch (1 baris)
File: cariloci_backend.py, baris agent_asking_name (334)

```python
agent_asking_name = bool(_re.search(r"(?i)(siapa\s+nama|nama\s+(kamu|anda|kakak|sobat|mu)|namamu|namaku|perkenalkan|kenalan|boleh\s+ta[hu]+\s+nama|namanya\s+apa)", prev_bot_msg or ""))
```

Perubahan: + `namamu|namaku|nama mu`, toleransi `ta[hu]+` (tau/tahu).

## SOP penerapan (prod Tree)
1. Backup: `cp cariloci_backend.py cariloci_backend.py.bak-namegate-20261207`
2. Patch 1 baris → `python3 -m py_compile` → SYNTAX_OK
3. Unit test gate (5 kasus, harus pass)
4. `sudo systemctl restart cariloci-backend` → active
5. Smoke: POST :8090/chat → 200; E2E "Boleh tau namamu?" → name tersimpan

## Catatan RULES
- Profil lama "Anonim" tidak bisa dipulihkan (nama tak pernah tersimpan).
- Patch ini EKSKLUSIF regex gate — tidak menyentuh kuota, UI, history, soul.
