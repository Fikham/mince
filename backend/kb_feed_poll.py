#!/usr/bin/env python3
"""Cek RSS feed tiap 5 menit (cron systemd timer): full refresh hanya kalau ada link baru / ada yang expired."""
import datetime
import json
import os
import pathlib
import ssl
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cariloci_backend as b

SEEN_PATH = b.BASE / "kb_feed_seen.json"


def feed_links():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(b.FEED_URL, headers={"User-Agent": "Mozilla/5.0"})
    root = ET.fromstring(urllib.request.urlopen(req, timeout=25, context=ctx).read())
    return [(it.findtext("link") or "").strip() for it in root.findall(".//item") if (it.findtext("link") or "").strip()]


def main():
    try:
        kb = json.loads(b.KB_PATH.read_text())
    except Exception:
        kb = []
    try:
        seen = set(json.loads(SEEN_PATH.read_text()))
    except Exception:
        seen = set()
    known = {j.get("url") for j in kb}
    try:
        links = feed_links()
    except Exception as e:
        print("[poll] feed gagal:", e)
        return 1
    baru = [l for l in links if l not in known and l not in seen]
    hari = datetime.date.today().isoformat()
    expired = [j for j in kb if j.get("closing") and j["closing"] < hari]
    if not baru and not expired:
        print("[poll] tetap %d lowongan, tidak ada link baru @ %s" % (len(kb), time.strftime("%H:%M")))
        return 0
    print("[poll] link baru %d, expired %d -> full refresh" % (len(baru), len(expired)))
    jobs = b.fetch_lowongan()
    tmp = b.KB_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(jobs, ensure_ascii=False, indent=1))
    os.replace(tmp, b.KB_PATH)
    seen.update(links)
    SEEN_PATH.write_text(json.dumps(sorted(seen)))
    print("[poll] KB diupdate: %d lowongan @ %s" % (len(jobs), time.strftime("%H:%M")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
