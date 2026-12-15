# CariLoci backend v0.1 (Doob) — chat API anonim + LLM LightVela
# Jalankan: python3 cariloci_backend.py   (port 8090)
import json, os, pathlib, time, threading, urllib.request, http.server, socketserver
import pymysql

BASE = pathlib.Path(__file__).parent
KB_PATH = BASE / "cariloci_kb.json"
KB_URL = "https://carilokercirebon.com/lowongan-kerja/"
SOUL_PATH = BASE / "cariloci_soul.md"

# .env (chmod 600) — key tidak pernah di-log
for line in (BASE / ".env").read_text().splitlines():
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1); os.environ.setdefault(k, v)

# ---------- MariaDB (tree) ----------
MARIADB_HOST = os.environ.get("MARIADB_HOST", "100.108.129.57")
MARIADB_PORT = int(os.environ.get("MARIADB_PORT", "3306"))
MARIADB_USER = os.environ.get("MARIADB_USER", "cariloci_bot")
MARIADB_PASSWORD = os.environ["MARIADB_PASSWORD"]  # wajib dari env, tanpa default
MARIADB_DB = os.environ.get("MARIADB_DB", "cariloci_db")

def mdb_connect():
    return pymysql.connect(host=MARIADB_HOST, port=MARIADB_PORT,
                           user=MARIADB_USER, password=MARIADB_PASSWORD,
                           db=MARIADB_DB, autocommit=True, cursorclass=pymysql.cursors.DictCursor)

# ---------- Knowledge base ----------
def load_kb():
    if KB_PATH.exists():
        return json.loads(KB_PATH.read_text())
    return []

FEED_URL = "https://carilokercirebon.com/feed/"

def _feed_items(ctx):
    """Ambil lowongan dari RSS WordPress carilokercirebon (10 item/halaman, maks 8 hal)."""
    import xml.etree.ElementTree as ET
    items, seen = [], set()
    for pg in range(1, 9):
        url = FEED_URL + (f"?paged={pg}" if pg > 1 else "")
        try:
            xml = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25, context=ctx).read()
            root = ET.fromstring(xml)
        except Exception as e:
            print("[feed err] hal", pg, e)
            break
        its = root.findall(".//item")
        if not its:
            break
        baru = 0
        for it in its:
            link = (it.findtext("link") or "").strip()
            if not link or link in seen:
                continue
            seen.add(link); baru += 1
            cats = [(c.text or "").strip() for c in it.findall("category") if (c.text or "").strip()]
            items.append({"url": link,
                          "title": (it.findtext("title") or "").strip(),
                          "cats": cats,
                          "pubDate": (it.findtext("pubDate") or "").strip()})
        if baru == 0:
            break
    return items

def _from_feed(item):
    """Fallback kalau halaman detail gagal diambil: pakai judul + kategori RSS."""
    cats = item.get("cats") or []
    kota = ["Cirebon", "Majalengka", "Kuningan", "Indramayu"]
    lok = next((c for c in cats if c.lower() in [k.lower() for k in kota]), "")
    pend = ""
    for c in cats:
        cl = c.upper().replace(" ", "")
        if any(x in cl for x in ("SD", "SMP", "SMA", "SMK", "D3", "D1", "S1", "S2")):
            if not c.startswith("#"):
                pend = c
                break
    jenis = ""
    for c in cats:
        cl = c.lower()
        if any(k in cl for k in ("full time", "part time", "kontrak", "magang", "freelance", "harian")):
            jenis = c
            break
    peng = "Fresh Graduate" if any(c.lower().replace(" ", "").startswith("freshgraduate") for c in cats) else ""
    return {"title": item.get("title") or item["url"].strip("/").split("/")[-1], "url": item["url"],
            "pendidikan": pend, "lokasi": lok, "jenis": jenis, "pengalaman": peng}

def fetch_lowongan():
    import re, html, ssl
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    skip = ("/category/", "/lokasi/", "/tag/", "/apply/", "/author/", "/page/", "/wp-json", "/feed", "/tentang", "/privacy", "/disclaimer")
    # Sumber utama: RSS feed (lebih tahan perubahan tema + dapat 10 lowongan terbaru per halaman)
    feed = []
    try:
        feed = _feed_items(ctx)
    except Exception as e:
        print("[feed gagal]", e)
    if feed:
        items = [i for i in feed if not any(s in i["url"] for s in skip)][:80]
        links = list(dict.fromkeys(i["url"] for i in items))
        meta = {i["url"]: i for i in items}
        print(f"[KB] sumber: RSS feed ({len(feed)} item, {len(links)} link unik)")
    else:
        # Fallback: scrape halaman listing seperti sebelumnya
        req = urllib.request.Request(KB_URL, headers={"User-Agent": "Mozilla/5.0"})
        listing = urllib.request.urlopen(req, timeout=25, context=ctx).read().decode("utf-8", "ignore")
        links = re.findall(r'href="(https://carilokercirebon\.com/[a-z0-9\-]+/)"', listing)
        for p in range(2, 6):
            try:
                pg = urllib.request.urlopen(urllib.request.Request(KB_URL + f"page/{p}/", headers={"User-Agent": "Mozilla/5.0"}), timeout=25, context=ctx).read().decode("utf-8", "ignore")
                links += re.findall(r'href="(https://carilokercirebon\.com/[a-z0-9\-]+/)"', pg)
            except Exception:
                break
        links = list(dict.fromkeys(l for l in links if not any(s in l for s in skip)))[:80]
        meta = {}
        print(f"[KB] sumber: scrape listing ({len(links)} link)")
    jobs = []
    for url in links:
        try:
            page = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25, context=ctx).read().decode("utf-8", "ignore")
            t = re.search(r'<h1[^>]*>(.*?)</h1>', page, re.S)
            title = html.unescape(re.sub(r'<[^>]+>', '', t.group(1)).strip()) if t else url.strip('/').split('/')[-1]
            text = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', page)))
            def grab(label):
                m = re.search(label + r'\s*:\s*([^|]{1,80}?)(?=\s{2,}|Diposting|Kategori|Lokasi|Jenis|Pendidikan|Pengalaman|Jumlah|Tanggal|Gaji|Benefit|Kualifikasi|PT |CV |UD |$)', text)
                return m.group(1).strip(" &/,;:-") if m else ""
            if not meta.get(url):
                fb = _from_feed({"url": url, "title": title, "cats": []})
            else:
                fb = _from_feed(meta[url])
            jobs.append({"title": title, "url": url,
                         "pendidikan": grab(r'Pendidikan') or fb.get("pendidikan", ""),
                         "lokasi": grab(r'Lokasi') or fb.get("lokasi", ""),
                         "jenis": grab(r'Jenis Pekerjaan') or fb.get("jenis", ""),
                         "pengalaman": grab(r'Pengalaman') or fb.get("pengalaman", "")})
            # FILTER expired: parse Tanggal Penutupan, skip jika sudah lewat
            mclose = re.search(r'Tanggal Penutupan\s*:?\s*(\d{1,2})\s+(\w+)\s+(\d{4})', text)
            if mclose:
                from datetime import datetime as _dt
                try:
                    _c = _dt.strptime(f"{mclose.group(1)} {mclose.group(2)} {mclose.group(3)}", "%d %b %Y").date()
                    if _c < _dt.now().date():
                        jobs.pop()  # buang lowongan expired
                        continue
                    jobs[-1]["closing"] = _c.isoformat()
                except ValueError:
                    pass
        except Exception as e:
            print("[scrape err]", url[:60], e)
            if meta.get(url):
                jobs.append(_from_feed(meta[url]))
    return jobs

# KB refresh sepenuhnya ditangani systemd timer cariloci-kb-feed.timer (5 menit) -> kb_feed_poll.py
# (thread in-process kb_refresher dihapus 2026-12-15; cron lama kb_refresh_cron.py juga dihapus)

# ---------- MariaDB integration (ganti Hindsight) ----------
# ---------- KUOTA PENCARIAN LOKER (SOP: max 3x tanya loker/hari/user) ----------
import re as _re
JOB_INTENT = _re.compile(
    r"\b(lowongan|loker|kerja|pekerjaan|karir|karier|rekrut|rekrutan|hiring|melamar|lamaran|"
    r"gaji|upah|posisi|vacancy|job|jurusan|magang|part\s?time|full\s?time|"
    r"operator|kasir|admin|sales|spg|helper|driver|teknisi|staff|karyawan)\b",
    _re.IGNORECASE,
)
GREETING_ONLY = _re.compile(
    r"^\s*(hi|hai|halo|hallo|hello|hey|pagi|siang|sore|malam|assalam\w*|salam|"
    r"tes|test|ping|p|ok|oke|siap|makasih|thanks|terima\s?kasih)\b[\s!.?,]*$",
    _re.IGNORECASE,
)

def is_job_search(text):
    """True kalau pesan = permintaan cari lowongan (bukan sapaan/obrolan)."""
    t = (text or "").strip()
    if not t or len(t) < 3:
        return False
    if GREETING_ONLY.match(t):
        return False
    return bool(JOB_INTENT.search(t))

QUOTA_LIMIT = max(1, int(os.environ.get("QUOTA_LOKER_PER_HARI", "3")))

def quota_get_used(cur, user_key):
    cur.execute("SELECT used FROM quota_loker WHERE user_key=%s AND day=CURDATE()", (user_key,))
    row = cur.fetchone()
    return int(row["used"]) if row else 0

def quota_incr(cur, user_key):
    cur.execute(
        "INSERT INTO quota_loker (user_key, day, used) VALUES (%s, CURDATE(), 1) "
        "ON DUPLICATE KEY UPDATE used = used + 1", (user_key,))

def quota_decr(cur, user_key):
    cur.execute(
        "UPDATE quota_loker SET used = GREATEST(used-1, 0) "
        "WHERE user_key = %s AND day = CURDATE()", (user_key,))

def quota_used(user_key):
    try:
        conn = mdb_connect()
        with conn.cursor() as cur:
            used = quota_get_used(cur, user_key)
        conn.close()
        return used
    except Exception as e:
        print("[quota] get gagal (fail-open):", e)
        return 0  # fail-open: DB error jangan blokir user

def mdb_insert_chat(session_id, role, content, visitor_id=None):
    try:
        conn = mdb_connect()
        with conn.cursor() as cur:
            # Ensure session exists (user_id = visitor_id, supaya bisa dihapus via /delete)
            # FK sessions.user_id → profiles.user_id: pastikan profile seed ada dulu
            if visitor_id:
                cur.execute("INSERT IGNORE INTO profiles (user_id, name, imported_from) VALUES (%s, 'Anonim', 'mariadb')",
                            (visitor_id,))
            cur.execute("SELECT session_id, user_id FROM sessions WHERE session_id=%s", (session_id,))
            row = cur.fetchone()
            if not row:
                cur.execute(
                    "INSERT INTO sessions (session_id, user_id, platform, status, imported_from) "
                    "VALUES (%s, %s, 'web', 'active', 'mariadb')", (session_id, visitor_id))
            elif visitor_id and not row.get("user_id"):
                cur.execute("UPDATE sessions SET user_id=%s WHERE session_id=%s", (visitor_id, session_id))
            cur.execute(
                "INSERT INTO chat_history (session_id, role, content, imported_from) VALUES (%s,%s,%s,'mariadb')",
                (session_id, role, content))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print("[mdb] insert chat gagal:", e)
        return False

def mdb_query_chat(session_id, limit=40):
    try:
        conn = mdb_connect()
        with conn.cursor() as cur:
            cur.execute("SELECT role, content FROM chat_history WHERE session_id=%s ORDER BY created_at DESC LIMIT %s",
                        (session_id, limit))
            rows = cur.fetchall()
        conn.close()
        rows.reverse()
        return rows
    except Exception as e:
        print("[mdb] query chat gagal:", e)
        return []

def mdb_history(user_key, limit=50):
    """Riwayat chat milik 1 visitor (gabungan semua session miliknya)."""
    try:
        conn = mdb_connect()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT c.role, c.content, c.created_at, c.session_id FROM chat_history c "
                "JOIN sessions s ON s.session_id = c.session_id "
                "WHERE s.user_id = %s OR c.session_id = %s "
                "ORDER BY c.created_at DESC LIMIT %s", (user_key, user_key, limit))
            rows = cur.fetchall()
            cur.execute("SELECT name, age, region, education, ip FROM profiles WHERE user_id=%s", (user_key,))
            prof = cur.fetchone()
        conn.close()
        rows.reverse()
        return [{"role": r["role"], "content": r["content"], "session_id": r["session_id"],
                 "time": r["created_at"].isoformat() if r.get("created_at") else None} for r in rows], prof
    except Exception as e:
        print("[mdb] history gagal:", e)
        return [], None

def mdb_sessions(user_key):
    """Daftar sesi milik visitor: nama + IP + waktu + jumlah pesan (untuk tab History)."""
    try:
        conn = mdb_connect()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT s.session_id, s.user_id, s.created_at, "
                "COALESCE(p.name,'-') AS name, COALESCE(p.ip,'-') AS ip, "
                "(SELECT COUNT(*) FROM chat_history c WHERE c.session_id = s.session_id) AS msgs "
                "FROM sessions s LEFT JOIN profiles p ON p.user_id = s.user_id "
                "WHERE s.user_id = %s OR s.session_id = %s "
                "ORDER BY s.created_at DESC", (user_key, user_key))
            rows = cur.fetchall()
        conn.close()
        return [{"session_id": r["session_id"], "name": r["name"], "ip": r["ip"],
                 "msgs": r["msgs"],
                 "time": r["created_at"].isoformat() if r.get("created_at") else None} for r in rows]
    except Exception as e:
        print("[mdb] sessions gagal:", e)
        return []

def mdb_delete_sessions(user_key, session_ids):
    """Hapus sesi tertentu milik visitor (chat-nya ikut) — cabut dari MariaDB & Directus."""
    deleted = 0
    try:
        conn = mdb_connect()
        with conn.cursor() as cur:
            for sid in session_ids:
                cur.execute("SELECT session_id FROM sessions WHERE session_id=%s AND (user_id=%s OR session_id=%s)",
                            (sid, user_key, user_key))
                if not cur.fetchone():
                    continue
                cur.execute("DELETE FROM chat_history WHERE session_id=%s", (sid,))
                cur.execute("DELETE FROM sessions WHERE session_id=%s", (sid,))
                deleted += 1
            # kalau visitor sudah tidak punya sesi lagi, profil & kuota ikut dicabut
            cur.execute("SELECT COUNT(*) AS n FROM sessions WHERE user_id=%s", (user_key,))
            if cur.fetchone()["n"] == 0:
                cur.execute("DELETE FROM profiles WHERE user_id=%s", (user_key,))
                cur.execute("DELETE FROM quota_loker WHERE user_key=%s", (user_key,))
        conn.commit()
        conn.close()
    except Exception as e:
        print("[mdb] delete_sessions gagal:", e)
    return deleted

def mdb_delete_user(user_key):
    """Hapus SEMUA data milik visitor: chat, session, profile, kuota (hak forget-me)."""
    deleted = {}
    try:
        conn = mdb_connect()
        with conn.cursor() as cur:
            cur.execute("SELECT session_id FROM sessions WHERE user_id=%s", (user_key,))
            sids = [r["session_id"] for r in cur.fetchall()] + [user_key]
            ph = ",".join(["%s"] * len(sids))
            cur.execute(f"DELETE FROM chat_history WHERE session_id IN ({ph})", sids)
            deleted["chat"] = cur.rowcount
            cur.execute("DELETE FROM sessions WHERE user_id=%s OR session_id=%s", (user_key, user_key))
            deleted["sessions"] = cur.rowcount
            cur.execute("DELETE FROM profiles WHERE user_id=%s", (user_key,))
            deleted["profiles"] = cur.rowcount
            cur.execute("DELETE FROM quota_loker WHERE user_key=%s", (user_key,))
            deleted["quota"] = cur.rowcount
        conn.commit()
        conn.close()
    except Exception as e:
        print("[mdb] delete gagal:", e)
    return deleted

def mdb_touch_profile(user_key, client_ip):
    """Pastikan profil ada & IP ter-update di SETIAP chat (tampil di history + Directus otomatis,
    karena Directus baca DB MariaDB cariloci_db yang sama)."""
    try:
        conn = mdb_connect()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO profiles (user_id, name, ip, imported_from) VALUES (%s, '-', %s, 'mariadb') "
                "ON DUPLICATE KEY UPDATE ip=VALUES(ip)", (user_key, client_ip))
        conn.close()
    except Exception as e:
        print("[profile] touch gagal:", e)

def mdb_profile(user_key):
    """Profil 1 visitor (nama/umur/region/pendidikan/IP) untuk live-update widget."""
    try:
        conn = mdb_connect()
        with conn.cursor() as cur:
            cur.execute("SELECT name, age, region, education, ip FROM profiles WHERE user_id=%s", (user_key,))
            r = cur.fetchone()
        conn.close()
        return r or {}
    except Exception as e:
        print("[mdb] profile gagal:", e)
        return {}

def mdb_save_report(session_id, visitor_id, message, reason):
    """Simpan laporan user (tombol Report di bubble chatbot) — ikut terlihat di Directus."""
    try:
        conn = mdb_connect()
        with conn.cursor() as cur:
            cur.execute(
                "CREATE TABLE IF NOT EXISTS chat_reports ("
                " id BIGINT AUTO_INCREMENT PRIMARY KEY,"
                " session_id CHAR(36) NULL, user_id VARCHAR(64) NULL,"
                " message TEXT NULL, reason TEXT NOT NULL,"
                " status VARCHAR(20) NOT NULL DEFAULT 'open',"
                " created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,"
                " imported_from VARCHAR(40) NOT NULL DEFAULT 'mariadb'"
                ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci")
            cur.execute(
                "INSERT INTO chat_reports (session_id, user_id, message, reason) VALUES (%s,%s,%s,%s)",
                (session_id or None, visitor_id or None, (message or "")[:2000], (reason or "")[:1000]))
        conn.close()
        return True
    except Exception as e:
        print("[report] gagal:", e)
        return False

NAME_PAT = _re.compile(r"namaku\s+([A-Za-z .\'-]{2,40})|nama\s+(?:saya|aku|gue|gua|gw)\s+([A-Za-z .\'-]{2,40})|(?:^|\s)(?:aku|saya|gue|gua|gw)\s+([A-Z][A-Za-z .\'-]{1,39})(?!\s+(?:mau|ingin|butuh|cari|pengen|kirim|pasang|bisa|dapat))")
AGE_PAT = _re.compile(r"(?:umur(?:ku| saya| aku)?|usia(?:ku| saya| aku)?)\s+(?:\S+\s+)?(1[5-9]|[2-5]\d)\b", _re.IGNORECASE)

def mdb_upsert_profile(user_key, msg, client_ip, prev_profile=None, prev_bot_msg=""):
    """Auto-save profil dari kalimat 'nama saya X (umur Y)' ATAU jawaban percakapan
    ('Aku Bagas', '27', 'SMK', 'Cirebon') — muncul langsung di panel Directus."""
    try:
        name = age = region = education = None
        ma = AGE_PAT.search(msg or "")
        if ma:
            age = int(ma.group(1))
        m = NAME_PAT.search(msg or "")
        # SOP round-2 (name gate total): nama HANYA direkam saat agen sedang bertanya nama,
        # termasuk pola eksplisit "nama saya X" — bukan di momen random
        agent_asking_name = bool(_re.search(r"(?i)(siapa\s+nama|nama\s+(kamu|anda|kakak|sobat|mu)|namamu|namaku|perkenalkan|kenalan|boleh\s+ta[hu]+\s+nama|namanya\s+apa)", prev_bot_msg or ""))
        if m and agent_asking_name:
            # validasi token nama
            cand = next((g for g in (m.groups() if m else ()) if g), None)
            cand = (cand or "").strip(" .,")
            words = cand.split()
            if len(words) > 3 or not all(_re.match(r"^[A-Za-z'-]{2,}$", w) for w in words):
                m = None
        else:
            m = None

        if m:
            g = next((x for x in (m.groups() or ()) if x), None)
            name = (g or "").strip(" .,")
        else:
            # jawaban percakapan: "Aku Bagas" / "Saya Bagas"
            mc = _re.match(r"^(?:aku|saya|gue|gua|gw)\s+([A-Za-z .'-]{2,40})$", (msg or "").strip(), _re.I)
            if mc:
                # SOP: nama percakapan HANYA direkam saat agen sedang bertanya nama
                if agent_asking_name:
                    name = mc.group(1).strip(" .,")
        if name is not None:
            # pangkas jika nama menyeret kata berikutnya (mis. "Budi umur 25" / "Budi tinggal di X")
            name = _re.split(r"\s+(?:umur|usia|tinggal|alamat|domisili|lulusan|pendidikan|tahun|th)\b", name, flags=_re.I)[0].strip(" .,")
            if name and len(name) < 2:
                name = None
        # jawaban pendek percakapan (onboarding satu-pertanyaan): isi field yang belum ada
        if prev_profile:
            t = (msg or "").strip()
            if age is None and _re.fullmatch(r"1[5-9]|[2-5]\d", t) and not prev_profile.get("age"):
                age = int(t)
            if education is None and _re.fullmatch(r"(?i)(lulusan\s+)?(s1|s2|d3|d4|sma|smk|smp)", t) and not prev_profile.get("education"):
                education = _re.fullmatch(r"(?i)(lulusan\s+)?(s1|s2|d3|d4|sma|smk|smp)", t).group(2).upper()
            agent_asking_region = bool(_re.search(r"(?i)(tinggal|domisili|daerah|alamat|dari mana)", prev_bot_msg or ""))
            if region is None and agent_asking_region and _re.fullmatch(r"[A-Za-z][A-Za-z\s]{2,40}", t) and name is None and age is None and education is None and not prev_profile.get("region"):
                region = t.strip(" .,")
        if name is None and age is None and region is None and education is None:
            return
        mr = _re.search(r"(?:alamat|domisili|tinggal(?:\s+di)?)\s+([A-Za-z][A-Za-z\s]{2,40})", msg or "", _re.I)
        if region is not None and _re.search(r"[?]|(?:apa|siapa|gimana|bagaimana|kenapa|kok)\b", region, _re.I):
            region = None
        if mr:
            region = mr.group(1).strip(" .,")
            region = _re.split(r"\s+(?:lulusan|pendidikan|umur|usia|dan|saya|aku)\b", region, flags=_re.I)[0].strip(" .,")
        me = _re.search(r"\b(lulusan\s+(s1|s2|sma|smk|d3|d4|smp)|pendidikan\s+terakhir\s+(s1|s2|sma|smk|d3|d4|smp))\b", msg or "", _re.I)
        if me:
            education = (me.group(2) or me.group(3) or "").upper()
        conn = mdb_connect()
        with conn.cursor() as cur:
            cur.execute("SELECT user_id FROM profiles WHERE user_id=%s", (user_key,))
            if cur.fetchone():
                cur.execute("UPDATE profiles SET name=COALESCE(%s, NULLIF(name,'Anonim'), NULLIF(name,'-')), "
                            "age=COALESCE(%s, age), ip=COALESCE(%s, ip), "
                            "region=COALESCE(%s, region), education=COALESCE(%s, education) WHERE user_id=%s",
                            (name, age, client_ip, region, education, user_key))
            else:
                cur.execute(
                    "INSERT INTO profiles (user_id, name, age, region, education, ip, imported_from) "
                    "VALUES (%s,%s,%s,%s,%s,%s,'mariadb')",
                    (user_key, name or (prev_profile or {}).get("name") or "Anonim",
                     age or (prev_profile or {}).get("age"), region or (prev_profile or {}).get("region"),
                     education or (prev_profile or {}).get("education"), client_ip))
        conn.commit()
        conn.close()
        print("[profile] saved:", name, age)
    except Exception as e:
        print("[profile] gagal:", e)

# ---------- SOUL / system prompt ----------
def soul_text():
    try:
        return SOUL_PATH.read_text()
    except Exception:
        return "Kamu adalah Min C, asisten rekrutmen AI dari CariLokerCirebon.com. Gaya santai, singkat, non-formal."

def build_system():
    kb = load_kb()
    kb_text = "\n".join(f"- {j['title']} | pend: {j.get('pendidikan','-')} | lok: {j.get('lokasi','-')} | {j['url']}" for j in kb)
    return (soul_text()
            + "\n\nINSTRUKSI TAMBAHAN: Kamu adalah Min C. Terapkan SOUL di atas persis. Jangan pernah menyebut dirimu Loci."
              "\nJangan minta ID/login/data sensitif — sesi anonim."
              "\nWILAYAH RESMI: Cirebon, Indramayu, Majalengka, Tegal, Brebes, Kuningan."
              " Kalau user tanya daerah lain, jawab jujur bahwa CariLokerCirebon.com saat ini fokus ke daerah tersebut."
              "\nANTI-MENGARANG: jawab HANYA dari DAFTAR LOWONGAN TERBARU di bawah."
              " Kalau lowongan yang dicari tidak ada di daftar, bilang jujur belum ada datanya"
              " — JANGAN pernah mengarang/menebak link. Link wajib persis seperti di daftar."
              "\nSetiap lowongan punya Tanggal Penutupan — sebutkan selalu biar user tahu batas daftar."
            + f"\n\nDAFTAR LOWONGAN TERBARU (jawab HANYA dari daftar ini):\n{kb_text}")

# ---------- LLM ----------
def llm_chat(messages):
    base = os.environ.get("LLM_BASE_URL")
    key = os.environ.get("LLM_API_KEY", "")
    model = os.environ.get("LLM_MODEL", "deepseek-v4-pro-202606")
    body = json.dumps({"model": model,
                       "messages": [{"role": "system", "content": build_system()}] + messages,
                       "max_tokens": 2500, "temperature": 0.6}).encode()
    req = urllib.request.Request(f"{base}/chat/completions", data=body,
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    r = json.loads(urllib.request.urlopen(req, timeout=120).read())
    return r["choices"][0]["message"]["content"]

# ---------- Session store + HTTP ----------
SESSIONS = {}

class Handler(http.server.BaseHTTPRequestHandler):
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204); self._cors(); self.end_headers()

    def do_GET(self):
        if self.path == "/health":
            body = json.dumps({"status": "ok", "kb_count": len(load_kb()), "host": "doob",
                               "quota_limit": QUOTA_LIMIT}).encode()
            self.send_response(200); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(body)
        elif self.path.startswith("/api/ip") or self.path.startswith("/ip"):
            cip = (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[0].strip()
            self.send_response(200); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"ip": cip}).encode())
        elif self.path.startswith("/api/history") or self.path.startswith("/history"):
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query)
            key = (q.get("visitor") or [""])[0] or (q.get("user") or [""])[0]
            detail = (q.get("detail") or ["0"])[0] == "1"
            if not key:
                self.send_response(400); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(json.dumps({"error": "visitor wajib"}).encode()); return
            self.send_response(200); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
            if detail:
                msgs, prof = mdb_history(key)
                body = {"visitor": key, "messages": msgs,
                        "profile": {"name": prof.get("name") if prof else None,
                                    "age": prof.get("age") if prof else None,
                                    "region": prof.get("region") if prof else None,
                                    "education": prof.get("education") if prof else None,
                                    "ip": prof.get("ip") if prof else None}}
                self.wfile.write(json.dumps(body).encode())
            else:
                self.wfile.write(json.dumps({"visitor": key, "sessions": mdb_sessions(key), "profile": mdb_profile(key)}).encode())
        elif self.path.startswith("/quota"):
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query)
            key = (q.get("user") or [""])[0]
            if not key:
                self.send_response(400); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(json.dumps({"error": "user wajib"}).encode()); return
            used = quota_used(key)
            self.send_response(200); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"user_key": key, "used": used, "limit": QUOTA_LIMIT,
                                         "remaining": max(0, QUOTA_LIMIT - used)}).encode())
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        if self.path == "/delete":
            try:
                data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                key = (data.get("visitor_id") or "").strip()
                if not key:
                    self.send_response(400); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
                    self.wfile.write(json.dumps({"error": "visitor_id wajib"}).encode()); return
                deleted = mdb_delete_user(key)
                SESSIONS.pop(key, None)
                self.send_response(200); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(json.dumps({"deleted": deleted}).encode())
            except Exception as e:
                self.send_response(500); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode())
            return
        if self.path == "/delete_sessions":
            try:
                data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                key = (data.get("visitor_id") or "").strip()
                sids = data.get("session_ids") or []
                if not key or not sids:
                    self.send_response(400); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
                    self.wfile.write(json.dumps({"error": "visitor_id & session_ids wajib"}).encode()); return
                n = mdb_delete_sessions(key, sids)
                self.send_response(200); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(json.dumps({"deleted_sessions": n}).encode())
            except Exception as e:
                self.send_response(500); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode())
            return
        if self.path == "/api/report" or self.path == "/report":
            try:
                rdata = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                ok = mdb_save_report(rdata.get("session_id"), rdata.get("visitor_id"),
                                     rdata.get("message"), rdata.get("reason"))
                self.send_response(200); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(json.dumps({"ok": ok}).encode())
            except Exception as e:
                self.send_response(500); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode())
            return
        if self.path != "/chat":
            self.send_response(404); self.end_headers(); return
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            sid, msg = data.get("session_id", "anon"), data.get("message", "")
            plat = data.get("platform", "web")
            user_key = (data.get("visitor_id") or "").strip() or sid
            hist = SESSIONS.setdefault(sid, [])[-12:]
            client_ip = (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[0].strip()
            hist.append({"role": "user", "content": msg})
            # simpan ke MariaDB (ganti Hindsight retain) + auto-save profil
            mdb_insert_chat(sid, "user", msg, visitor_id=user_key)
            mdb_touch_profile(user_key, client_ip)
            prev_prof = mdb_profile(user_key)
            prev_bot_msg = ""
            try:
                if len(hist) >= 2 and hist[-2].get("role") == "assistant":
                    prev_bot_msg = hist[-2].get("content", "")
            except Exception:
                prev_bot_msg = ""
            mdb_upsert_profile(user_key, msg, client_ip, prev_profile=prev_prof, prev_bot_msg=prev_bot_msg)

# ---------- GERBANG KUOTA (SOP: max 3x tanya loker/hari/user) ----------
            job_search = is_job_search(msg)
            used = quota_used(user_key)
            if job_search and used >= QUOTA_LIMIT:
                reply = (f"Maaf kak, kuota pencaker emang cuma bisa {QUOTA_LIMIT}x per hari per user \U0001f64f\n\n"
                         f"Kuota reset otomatis besok pagi. Kalau mau tambah, bisa minta tolong teman "
                         f"atau akses bot @CariLoCi_bot \u2014 t.me/CariLoCi_bot \U0001f60a")
                hist.append({"role": "assistant", "content": reply})
                SESSIONS[sid] = hist
                mdb_insert_chat(sid, "assistant", reply, visitor_id=user_key)
                self.send_response(200); self._cors()
                self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(json.dumps({"reply": reply, "quota": {"used": used, "limit": QUOTA_LIMIT,
                                                                       "remaining": 0, "blocked": True}}).encode())
                return
            if job_search:
                try:
                    conn = mdb_connect()
                    with conn.cursor() as cur:
                        quota_incr(cur, user_key)
                    conn.close()
                    used += 1
                except Exception as e:
                    print("[quota] incr gagal (fail-open):", e)

            try:
                reply = llm_chat(hist[-12:])
            except Exception as e:
                reply = "Waduh, koneksiku ke otak lagi rewel. Coba kirim ulang ya 😅"
                print("[llm err]", type(e).__name__, e)
                # LLM gagal bukan salah user → kembalikan kuotanya
                if job_search:
                    try:
                        conn = mdb_connect()
                        with conn.cursor() as cur:
                            quota_decr(cur, user_key)
                        conn.close()
                        used = max(0, used - 1)
                    except Exception:
                        pass
            if reply and job_search:
                reply += f"\n\n— 🎟️ Kuota cari loker kamu hari ini: {max(0, QUOTA_LIMIT - used)} dari {QUOTA_LIMIT} tersisa."
            hist.append({"role": "assistant", "content": reply})
            SESSIONS[sid] = hist
            mdb_insert_chat(sid, "assistant", reply, visitor_id=user_key)
            body = json.dumps({"reply": reply, "quota": {"used": used, "limit": QUOTA_LIMIT,
                                                         "remaining": max(0, QUOTA_LIMIT - used)}}).encode()
            self.send_response(200); self._cors()
            self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(body)
        except Exception as e:
            self.send_response(500); self.end_headers()
            print("[handler err]", e)

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True

if __name__ == "__main__":
    print("CariLoci backend v0.2 (Doob) MariaDB @ :8090 — KB refresh via cariloci-kb-feed.timer (5 mnt)")
    with Server(("0.0.0.0", 8090), Handler) as httpd:
        httpd.serve_forever()
