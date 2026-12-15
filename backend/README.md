# Backend Min C — snapshot live 2026-12-07
- Source: /home/memory/cariloci/cariloci_backend.py (Tree, prod)
- Snapshot 2026-12-15: KB sumber RSS feed (FEED_URL, `_feed_items`, `_from_feed`), tulis KB atomik, thread `kb_refresher` dihapus (refresh pindah ke systemd timer `cariloci-kb-feed.timer` → `kb_feed_poll.py`)
- `kb_feed_poll.py` = cron feed 5 menit (lihat docs/06-kb-rss-feed.md)
- Termasuk patch name-gate 2026-12-07 (fix bug profil Anonim)
- Redact: password DB via env WAJIB (default hardcoded dihapus), LLM_API_KEY via env
-Kontrak API: lihat docs/02-api-spec.md
