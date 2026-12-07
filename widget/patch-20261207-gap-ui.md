# PATCH 2026-12-07: Fix gap UI chatbox ↔ tab Chat/History (CSS only)

## Perubahan (2 rule, eksklusif CSS — nol logic)
1. `.inputrow` → tambah `margin-bottom: 8px` (chatbox tidak nempel bar tab)
2. `.tabs` → `padding: 0 14px` menjadi `padding: 4px 14px 6px` (tab tidak berdempet batas atas)

## SOP penerapan (prod Tree)
1. Backup live: `sudo cp /var/www/widgetv2/carailoci-widget.js /var/www/widgetv2/carailoci-widget.js.bak-prespace2-20261207`
2. Deploy file terpatch → chown www-data
3. `node --check` → SYNTAX_OK
4. Verifikasi live: `curl -s localhost:8096/carailoci-widget.js | grep -c "margin-bottom: 8px"` = 1
5. Cache-bust di demo.html (`?v=N`) untuk hard refresh

## Catatan
- Snapshot file lengkap: `widget/carailoci-widget.snapshot-20261207.js`
- SOP backup: buat backup SEBELUM patch DAN SEBELUM rollback (jangan satu file backup dipakai bolak-balik — risiko ke-overwrite).
