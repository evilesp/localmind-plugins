#!/usr/bin/env python3
"""Slack bot jako wtyczka LocalMind. Odpytuje wiadomości prywatne (bez publicznego adresu i bez websocketów).
Model woła przez „host ask” (aplikacja odpowiada ze swojego modelu). Protokół JSON po linii na stdin/stdout."""
import json, os, sys, threading, time, urllib.parse, urllib.request, urllib.error

TOKEN = os.environ.get("LM_SETTING_TOKEN", "").strip()
ALLOWED = {x.strip() for x in os.environ.get("LM_SETTING_ALLOWED", "").replace(";", ",").split(",") if x.strip()}
EVERYONE = os.environ.get("LM_SETTING_EVERYONE", "false").lower() == "true"
HITS = {}
OUT = threading.Lock()
PENDING, PLOCK = {}, threading.Lock()
STATE = {"running": False, "status": "zatrzymany", "me": ""}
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


def slack(method, params=None, post=False):
    url = os.environ.get("LM_SLACK_API", "https://slack.com/api") + "/" + method
    data = None
    headers = {"Authorization": "Bearer " + TOKEN}
    if post:
        data = json.dumps(params or {}).encode(); headers["Content-Type"] = "application/json; charset=utf-8"
    elif params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode())


def host_ask(key, text, timeout=250):
    hid = str(time.time_ns())
    ev = threading.Event(); box = {}
    with PLOCK:
        PENDING[hid] = (ev, box)
    send({"host": "ask", "hid": hid, "params": {"key": key, "text": text}})
    if not ev.wait(timeout):
        return "Przekroczono czas odpowiedzi."
    return box.get("result") or ("Błąd: " + str(box.get("error")))


def host_reply(key, text, timeout=280):
    """Odpowiedź jak od człowieka: lista części {kind, text, path, mime, pause}."""
    hid = str(time.time_ns())
    ev = threading.Event(); box = {}
    with PLOCK:
        PENDING[hid] = (ev, box)
    send({"host": "reply", "hid": hid, "params": {"key": key, "text": text}})
    if not ev.wait(timeout):
        return [{"kind": "text", "text": "Przekroczono czas odpowiedzi.", "pause": 0}]
    if box.get("error"):
        return [{"kind": "text", "text": "Błąd: " + str(box.get("error")), "pause": 0}]
    return box.get("parts") or [{"kind": "text", "text": box.get("result") or "…", "pause": 0}]


def allowed(user):
    return user in ALLOWED or EVERYONE


def rate_ok(user):
    if user in ALLOWED:
        return True
    now = time.time(); h = [t for t in HITS.get(user, []) if now - t < 60]
    if len(h) >= 10:
        HITS[user] = h; return False
    h.append(now); HITS[user] = h
    return True


def upload_file(ch, p):
    """Wgrywa plik do Slacka (files.getUploadURLExternal → wysłanie bajtów → completeUploadExternal). Wymaga uprawnienia files:write."""
    path = p.get("path") or ""
    with open(path, "rb") as f:
        data = f.read()
    name = os.path.basename(path)
    r = slack("files.getUploadURLExternal", {"filename": name, "length": len(data)})
    if not r.get("ok"):
        raise RuntimeError(str(r.get("error")) + (" — dodaj bota uprawnienie files:write" if r.get("error") == "missing_scope" else ""))
    req = urllib.request.Request(r["upload_url"], data=data, method="POST", headers={"Content-Type": p.get("mime") or "application/octet-stream"})
    urllib.request.urlopen(req, timeout=180).read()
    c = slack("files.completeUploadExternal", {"files": [{"id": r["file_id"], "title": name}], "channel_id": ch}, post=True)
    if not c.get("ok"):
        raise RuntimeError(str(c.get("error")))


def deliver(ch, parts):
    """Wysyła części po kolei, z pauzą. Błędy trafiają do aktywności — nic nie ginie po cichu."""
    for p in parts:
        try:
            if p.get("pause"):
                time.sleep(float(p["pause"]))
            if p.get("kind") == "text":
                r = slack("chat.postMessage", {"channel": ch, "text": (p.get("text") or "")[:3900]}, post=True)
                if not r.get("ok"):
                    raise RuntimeError(str(r.get("error")))
                log_activity(False, "bot", p.get("text", ""))
            else:
                upload_file(ch, p); log_activity(False, "bot", "[" + p.get("kind", "file") + "] " + os.path.basename(p.get("path", "")))
        except Exception as e:
            log_activity(False, "bot ✗", "Nie udało się wysłać (" + str(p.get("kind")) + "): " + str(e))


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


def handle(ch, user, text, ts):
    text = (text or "").strip()
    if not text:
        return
    log_activity(True, user, text)
    if text in ("/id", "id", "!id"):
        reply = "Twoje ID: " + user
    elif not allowed(user):
        reply = f"Nie mam Twojej zgody na rozmowę. Twoje ID: {user}. Właściciel bota musi je wpisać w ustawieniach wtyczki Slack bot w LocalMind."
    elif text in ("/reset", "!reset"):
        send({"host": "reset", "params": {"key": "slack:" + user}}); reply = "Pamięć rozmowy wyczyszczona."
    elif not rate_ok(user):
        return
    else:
        deliver(ch, host_reply("slack:" + user, text))
        return
    try:
        r = slack("chat.postMessage", {"channel": ch, "text": reply[:3900]}, post=True)
        if not r.get("ok"):
            raise RuntimeError(str(r.get("error")))
        log_activity(False, "bot", reply)
    except Exception as e:
        log_activity(False, "bot ✗", "Nie udało się wysłać: " + str(e))


def poll():
    if not TOKEN:
        set_status("brak tokena"); return
    try:
        a = slack("auth.test")
        if not a.get("ok"):
            set_status("błąd: " + str(a.get("error"))); return
        STATE["me"] = a.get("user_id", "")
        set_status("działa — " + a.get("user", "bot"))
    except Exception as e:
        set_status("błąd: " + str(e)); return
    last = {}
    ims, ims_t = [], 0
    started = time.time()
    while True:
        try:
            if time.time() - ims_t > 90:
                r = slack("conversations.list", {"types": "im", "limit": 200})
                ims = [c for c in r.get("channels", []) if c.get("user") in ALLOWED or EVERYONE or not ALLOWED]
                ims_t = time.time()
            for c in ims:
                cid = c["id"]
                oldest = last.get(cid, str(started))
                h = slack("conversations.history", {"channel": cid, "oldest": oldest, "limit": 10})
                if not h.get("ok"):
                    if h.get("error") == "ratelimited":
                        time.sleep(30)
                    continue
                msgs = sorted(h.get("messages", []), key=lambda m: float(m["ts"]))
                for m in msgs:
                    last[cid] = m["ts"]
                    if m.get("user") and m.get("user") != STATE["me"] and not m.get("bot_id") and not m.get("subtype"):
                        handle(cid, m["user"], m.get("text", ""), m["ts"])
            set_status("działa — " + str(len(ims)) + " rozmów")
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(int(e.headers.get("Retry-After", "30")))
            else:
                set_status("błąd HTTP " + str(e.code)); time.sleep(10)
        except Exception as e:
            set_status("błąd: " + str(e)); time.sleep(10)
        time.sleep(3)


if __name__ == "__main__":
    threading.Thread(target=reader, daemon=True).start()
    event("ready", {})
    poll()
    while True:
        time.sleep(60)
