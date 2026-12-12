#!/usr/bin/env python3
"""iMessage jako wtyczka LocalMind. Odbiera z bazy aplikacji Wiadomości (~/Library/Messages/chat.db — wymaga „Pełnego dostępu do dysku”
dla LocalMind), wysyła przez aplikację Wiadomości (AppleScript — wymaga zgody na Automatyzację). Odpowiedzi „jak człowiek” robi aplikacja
(host reply: styl, zdjęcia, głosówki, pliki). Protokół JSON po linii na stdin/stdout."""
import json, os, re, sqlite3, subprocess, sys, threading, time

ALLOWED_RAW = [x.strip() for x in os.environ.get("LM_SETTING_ALLOWED", "").replace(";", ",").split(",") if x.strip()]
EVERYONE = os.environ.get("LM_SETTING_EVERYONE", "false").lower() == "true"
YIELD = os.environ.get("LM_SETTING_YIELD", "true").lower() != "false"
DB = os.path.expanduser(os.environ.get("LM_IMESSAGE_DB", "~/Library/Messages/chat.db"))
OSASCRIPT = os.environ.get("LM_IMESSAGE_OSASCRIPT", "osascript")
POLL = float(os.environ.get("LM_IMESSAGE_POLL", "2"))
BURST_WAIT = float(os.environ.get("LM_IMESSAGE_BURST", "3"))   # tyle sekund czekamy na dosłane wiadomości
APPLE_EPOCH = 978307200
HITS = {}
OUT = threading.Lock()
PENDING, PLOCK = {}, threading.Lock()
STATE = {"status": "zatrzymany"}
ACTIVITY = []


def send(o):
    with OUT:
        sys.stdout.write(json.dumps(o, ensure_ascii=False) + "\n"); sys.stdout.flush()


def event(name, data):
    send({"event": name, "data": data})


def log_activity(incoming, who, text):
    a = {"incoming": incoming, "who": who, "text": text[:600], "t": time.strftime("%H:%M")}
    ACTIVITY.append(a); del ACTIVITY[:-30]
    event("activity", a)


def set_status(s):
    STATE["status"] = s
    event("status", {"status": s})


def host_reply(key, text, timeout=280, context=None):
    hid = str(time.time_ns())
    ev = threading.Event(); box = {}
    with PLOCK:
        PENDING[hid] = (ev, box)
    send({"host": "reply", "hid": hid, "params": {"key": key, "text": text, "context": context or []}})
    if not ev.wait(timeout):
        return [{"kind": "text", "text": "Przekroczono czas odpowiedzi.", "pause": 0}]
    if box.get("error"):
        return [{"kind": "text", "text": "Błąd: " + str(box.get("error")), "pause": 0}]
    return box.get("parts") or [{"kind": "text", "text": box.get("result") or "…", "pause": 0}]


# — identyfikatory: telefony porównujemy po ostatnich 9 cyfrach, e-maile bez wielkości liter —
def norm(h):
    h = (h or "").strip().lower()
    if "@" in h:
        return h
    d = re.sub(r"\D", "", h)
    return d[-9:] if len(d) >= 7 else d


ALLOWED = {norm(x) for x in ALLOWED_RAW}


def allowed(handle):
    return EVERYONE or norm(handle) in ALLOWED


def rate_ok(handle):
    if norm(handle) in ALLOWED:
        return True
    now = time.time(); h = [t for t in HITS.get(handle, []) if now - t < 60]
    if len(h) >= 10:
        HITS[handle] = h; return False
    h.append(now); HITS[handle] = h
    return True


def decode_body(blob):
    """Tekst z kolumny attributedBody (typedstream NSAttributedString) — nowsze macOS nie wypełniają `text`."""
    if not blob:
        return ""
    i = blob.find(b"NSString")
    if i < 0:
        return ""
    b = blob[i + 8:]
    j = b.find(b"\x2b")                       # „+” = początek napisu
    if j < 0 or j > 12:
        return ""
    pos = j + 1
    n = b[pos]; pos += 1
    if n == 0x81:
        n = int.from_bytes(b[pos:pos + 2], "little"); pos += 2
    elif n == 0x82:
        n = int.from_bytes(b[pos:pos + 4], "little"); pos += 4
    return b[pos:pos + n].decode("utf-8", "replace")


def connect():
    c = sqlite3.connect("file:" + DB + "?mode=ro", uri=True, timeout=5)
    c.row_factory = sqlite3.Row
    return c


def max_rowid(c):
    return c.execute("SELECT COALESCE(MAX(ROWID), 0) FROM message").fetchone()[0]


QUERY = """
SELECT m.ROWID AS rid, m.text AS text, m.attributedBody AS body, m.date AS date, m.cache_has_attachments AS att,
       h.id AS handle, c.guid AS guid, c.style AS style, c.ROWID AS chat
FROM message m
LEFT JOIN handle h ON h.ROWID = m.handle_id
LEFT JOIN chat_message_join j ON j.message_id = m.ROWID
LEFT JOIN chat c ON c.ROWID = j.chat_id
WHERE m.ROWID > ? AND m.is_from_me = 0 AND m.item_type = 0
ORDER BY m.ROWID
"""


SKIP = set()   # wiadomości już zebrane do wcześniejszej odpowiedzi (seria wiadomości pod rząd)


def msg_text(r):
    t = (r["text"] or decode_body(r["body"]) or "").replace("￼", "").strip()
    if not t and r["att"]:
        t = "[załącznik]"
    return t


def history(c, chat, before, limit=24):
    """Ostatnie wiadomości tej rozmowy (przed bieżącą) — z nich model widzi prawdziwy przebieg i Twój styl pisania."""
    rows = c.execute("SELECT m.ROWID AS rid, m.text AS text, m.attributedBody AS body, m.is_from_me AS me, m.cache_has_attachments AS att "
                     "FROM message m JOIN chat_message_join j ON j.message_id = m.ROWID "
                     "WHERE j.chat_id = ? AND m.ROWID < ? AND m.item_type = 0 ORDER BY m.ROWID DESC LIMIT ?", (chat, before, limit)).fetchall()
    out = []
    for x in reversed(rows):
        t = msg_text(x)
        if t:
            out.append({"me": bool(x["me"]), "text": t[:1200]})
    return out


def burst(c, chat, rid):
    """Wiadomości, które rozmówca dosłał tuż po tej (w ciągu kilku sekund) — odpowiadamy na całość naraz."""
    time.sleep(BURST_WAIT)
    rows = c.execute("SELECT m.ROWID AS rid, m.text AS text, m.attributedBody AS body, m.cache_has_attachments AS att "
                     "FROM message m JOIN chat_message_join j ON j.message_id = m.ROWID "
                     "WHERE j.chat_id = ? AND m.ROWID > ? AND m.is_from_me = 0 AND m.item_type = 0 ORDER BY m.ROWID", (chat, rid)).fetchall()
    extra = []
    for x in rows:
        t = msg_text(x)
        SKIP.add(x["rid"])
        if t:
            extra.append(t)
    return extra


def i_wrote_recently(c, chat):
    """Czy w tej rozmowie sam coś napisałeś w ostatnich 5 minutach (wtedy bot się nie wtrąca)."""
    since = int((time.time() - 300 - APPLE_EPOCH) * 1e9)
    r = c.execute("SELECT 1 FROM message m JOIN chat_message_join j ON j.message_id = m.ROWID "
                  "WHERE j.chat_id = ? AND m.is_from_me = 1 AND m.date > ? LIMIT 1", (chat, since)).fetchone()
    return r is not None


# — wysyłanie przez aplikację Wiadomości —
SEND_TEXT = '''on run argv
  set theGuid to item 1 of argv
  set theHandle to item 2 of argv
  set theText to item 3 of argv
  tell application "Messages"
    try
      send theText to chat id theGuid
    on error
      set svc to 1st account whose service type = iMessage
      send theText to participant theHandle of svc
    end try
  end tell
end run'''
SEND_FILE = '''on run argv
  set theGuid to item 1 of argv
  set theHandle to item 2 of argv
  set thePath to item 3 of argv
  tell application "Messages"
    try
      send (POSIX file thePath) to chat id theGuid
    on error
      set svc to 1st account whose service type = iMessage
      send (POSIX file thePath) to participant theHandle of svc
    end try
  end tell
end run'''


def osa(script, *args):
    r = subprocess.run([OSASCRIPT, "-e", script, *args], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        err = (r.stderr or "").strip()
        if "-1743" in err or "not authorized" in err.lower():
            err = "brak zgody na sterowanie aplikacją Wiadomości (Ustawienia systemowe → Prywatność i ochrona → Automatyzacja → LocalMind → Wiadomości)"
        raise RuntimeError(err or "osascript zwrócił błąd")


def deliver(chat, handle, parts):
    """Części po kolei, z pauzą. Błędy trafiają do aktywności — nic nie ginie po cichu."""
    for p in parts:
        try:
            if p.get("pause"):
                time.sleep(float(p["pause"]))
            if p.get("kind") == "text":
                osa(SEND_TEXT, chat, handle, (p.get("text") or "")[:3900])
                log_activity(False, "bot", p.get("text", ""))
            else:
                osa(SEND_FILE, chat, handle, p.get("path") or "")
                log_activity(False, "bot", "[" + p.get("kind", "file") + "] " + os.path.basename(p.get("path", "")))
        except Exception as e:
            log_activity(False, "bot ✗", "Nie udało się wysłać (" + str(p.get("kind")) + "): " + str(e))


def say(chat, handle, text):
    try:
        osa(SEND_TEXT, chat, handle, text[:3900]); log_activity(False, "bot", text)
    except Exception as e:
        log_activity(False, "bot ✗", "Nie udało się wysłać: " + str(e))


def reader():
    for line in sys.stdin:
        try:
            m = json.loads(line)
        except Exception:
            continue
        if "hid" in m and "method" not in m:
            with PLOCK:
                p = PENDING.pop(m["hid"], None)
            if p:
                p[1].update(m); p[0].set()
        elif m.get("method") == "status":
            send({"id": m.get("id"), "result": {"status": STATE["status"], "activity": ACTIVITY}})
        elif "id" in m:
            send({"id": m["id"], "error": "Nieznana metoda."})


def handle_message(c, r):
    handle, guid, chat = r["handle"] or "", r["guid"] or "", r["chat"]
    # tylko rozmowy 1 na 1 (style 45); grupy (43) pomijamy
    if r["style"] not in (45, None) or not handle or not guid:
        return
    text = (r["text"] or decode_body(r["body"]) or "").replace("￼", "").strip()
    if not text and r["att"]:
        text = "[wysłał(a) załącznik]"
    if not text:
        return
    log_activity(True, handle, text)
    if text.lower() in ("/id", "!id"):
        say(guid, handle, "Twój identyfikator: " + handle); return
    if not allowed(handle):
        # obcym nie odpowiadamy z własnej inicjatywy (to są Twoje wiadomości) — tylko komenda /id wyżej
        return
    if text.lower() in ("/reset", "!reset"):
        send({"host": "reset", "params": {"key": "imessage:" + norm(handle)}}); say(guid, handle, "Pamięć rozmowy wyczyszczona."); return
    if not rate_ok(handle):
        return
    if YIELD and chat is not None and i_wrote_recently(c, chat):
        log_activity(False, "bot", "(pomijam — sam piszesz w tej rozmowie)"); return
    ctx = history(c, chat, r["rid"]) if chat is not None else []
    if chat is not None and BURST_WAIT > 0:
        more = burst(c, chat, r["rid"])
        if more:
            text = text + "\n" + "\n".join(more)
    deliver(guid, handle, host_reply("imessage:" + norm(handle), text, context=ctx))


def poll():
    try:
        c = connect(); last = max_rowid(c)
    except Exception as e:
        msg = str(e)
        if "unable to open" in msg or "not permitted" in msg or "authorization" in msg:
            set_status("błąd: brak dostępu do wiadomości — nadaj LocalMind „Pełny dostęp do dysku”")
        else:
            set_status("błąd: " + msg)
        return
    set_status("działa — słucham Wiadomości")
    while True:
        try:
            rows = c.execute(QUERY, (last,)).fetchall()
            seen = set()
            for r in rows:
                last = max(last, r["rid"])
                if r["rid"] in seen or r["rid"] in SKIP:
                    continue
                seen.add(r["rid"])
                try:
                    handle_message(c, r)
                except Exception as e:
                    log_activity(False, "bot ✗", "Błąd obsługi wiadomości: " + str(e))
            set_status("działa — słucham Wiadomości")
        except sqlite3.Error as e:
            set_status("błąd: " + str(e)); time.sleep(5)
            try:
                c = connect()
            except Exception:
                pass
        time.sleep(POLL)


if __name__ == "__main__":
    threading.Thread(target=reader, daemon=True).start()
    event("ready", {})
    poll()
    while True:
        time.sleep(60)
