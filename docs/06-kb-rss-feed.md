# KB Lowongan — RSS Feed + Cron Feed (5 menit)

Sumber daftar lowongan Min C/Mince sekarang **RSS feed WordPress** `https://carilokercirebon.com/feed/`
(10 item/halaman, paginasi `?paged=N`, feed hanya memuat title/link/pubDate/category — field
Lokasi/Pendidikan/Jenis/Pengalaman/Tanggal Penutupan tetap di-scrape dari halaman detail artikel).

## Alur

```
cariloci-kb-feed.timer (*:0/5, Persistent=true, enabled)
  → kb_feed_poll.py
      GET halaman 1 feed (1 request ringan)
      bandingkan link vs kb.json + kb_feed_seen.json
      ├─ tidak ada perubahan → log "[poll] tetap N lowongan" (selesai)
      └─ ada link baru ATAU entri closing < hari ini
            → fetch_lowongan()  (RSS 8 hal → 80 link → scrape detail → filter)
            → tulis atomik cariloci_kb.json (tmp + os.replace)
            → kb_feed_seen.json diperbarui (termasuk link expired, agar tidak loop refresh)
```

- **Satu-satunya mekanisme refresh** adalah timer di atas. Tidak ada lagi thread in-process
  (`kb_refresher`) maupun crontab lama (`kb_refresh_cron.py`) — keduanya sudah dihapus.
- `fetch_lowongan()` : RSS primary → fallback scrape listing lama kalau feed error.
- `_from_feed()` : fallback metadata dari kategori RSS (kota / SMA-SMK-D3-S1 / Full-Part Time /
  Fresh Graduate) bila halaman detail gagal diambil.

## Aturan expired & closing (aturan Papa)

- Lowongan **tanpa `Tanggal Penutupan` tetap masuk** daftar available loker (`closing` kosong = valid).
- Lowongan **expired** (`closing` ada dan < hari ini) dibuang (`jobs.pop()`) saat `fetch_lowongan()`
  jalan — artinya auto-prune terjadi pada siklus cron feed (timer 5 menit mendeteksi lalu full refresh).
- Lowongan yang closing-nya = hari ini masih valid; baru ter-prune di siklus berikutnya (besok).
- KB masuk ke prompt lewat `build_system()` (format ringkas `- title | pend: … | lok: … | url`).

## File & unit (Tree)

| Path | Isi |
|---|---|
| `/home/memory/cariloci/kb_feed_poll.py` | script poll (systemd oneshot, User=memory) |
| `/home/memory/cariloci/cariloci_kb.json` | KB lowongan (tulis atomik) |
| `/home/memory/cariloci/kb_feed_seen.json` | state link yang sudah pernah dilihat |
| `/etc/systemd/system/cariloci-kb-feed.service` | oneshot → `python3 /home/memory/cariloci/kb_feed_poll.py` |
| `/etc/systemd/system/cariloci-kb-feed.timer` | `OnCalendar=*:0/5`, `Persistent=true` |

## Cek cepat

```bash
systemctl list-timers cariloci-kb-feed.timer --no-pager
journalctl -u cariloci-kb-feed.service -n 5 --no-pager
systemctl start cariloci-kb-feed.service && sleep 5 && journalctl -u cariloci-kb-feed.service -n 4 --no-pager
curl -s http://127.0.0.1:8090/health   # {"status":"ok","kb_count":52,...}
```

## Pitfall

- `kb_feed_seen.json` WAJIB mencatat link expired; kalau tidak, poll menganggapnya "link baru"
  tiap 5 menit dan full-refresh 80 request terus-menerus.
- `grab()` di parser halaman butuh lookahead pemisah (`Tanggal|Gaji|Benefit|Kualifikasi|PT |CV |UD`)
  — tanpa itu nilai `Pengalaman : 3 Tahun PT Sunson …` gagal match dan field jadi kosong.
- `https://carilokercirebon.com/feed` tanpa trailing slash → 301 dan body kosong; pakai `/feed/` atau curl `-L`.
