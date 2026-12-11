#!/usr/bin/env python3
"""Matrix bot jako wtyczka LocalMind (Client-Server API, /sync). Protokół JSON po linii na stdin/stdout; model przez „host ask”."""
import json, os, sys, threading, time, urllib.parse, urllib.request, urllib.error, uuid

HS = (os.environ.get("LM_SETTING_HOMESERVER") or "https://matrix.org").rstrip("/")
TOKEN = os.environ.get("LM_SETTING_TOKEN", "").strip()
ALLOWED = {x.strip().lower() for x in os.environ.get("LM_SETTING_ALLOWED", "").replace(";", ",").split(",") if x.strip()}
EVERYONE = os.environ.get("LM_SETTING_EVERYONE", "false").lower() == "true"
HITS = {}
OUT = threading.Lock()
PENDING, PLOCK = {}, threading.Lock()
STATE = {"status": "zatrzymany", "me": ""}
ACTIVITY = []


def send(o):
    with OUT:
        sys.stdout.write(json.dumps(o, ensure_ascii=False) + "\n"); sys.stdout.flush()


def log_activity(incoming, who, text):
    a = {"incoming": incoming, "who": who, "text": text[:600], "t": time.strftime("%H:%M")}
    ACTIVITY.append(a); del ACTIVITY[:-30]
    send({"event": "activity", "data": a})


def set_status(s):
    STATE["status"] = s
    send({"event": "status", "data": {"status": s}})


def mx(method, path, body=None, timeout=40):
    req = urllib.request.Request(HS + "/_matrix/client/v3/" + path, method=method,
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode()
        return json.loads(raw) if raw else {}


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


def allowed(sender):
    return sender.lower() in ALLOWED or EVERYONE


def rate_ok(sender):
    if sender.lower() in ALLOWED:
        return True
    now = time.time(); h = [t for t in HITS.get(sender, []) if now - t < 60]
    if len(h) >= 10:
        HITS[sender] = h; return False
    h.append(now); HITS[sender] = h
    return True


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


def say(room, text):
    mx("PUT", f"rooms/{urllib.parse.quote(room)}/send/m.room.message/{uuid.uuid4().hex}", {"msgtype": "m.text", "body": text[:30000]})


def typing(room, on):
    try:
        mx("PUT", f"rooms/{urllib.parse.quote(room)}/typing/{urllib.parse.quote(STATE['me'])}", {"typing": on, "timeout": 20000} if on else {"typing": False}, timeout=10)
    except Exception:
        pass


def send_media(room, p):
    """Wgrywa plik na serwer Matrix i wysyła go jako obraz, nagranie, film albo plik."""
    path = p.get("path") or ""
    with open(path, "rb") as f:
        data = f.read()
    name = os.path.basename(path)
    req = urllib.request.Request(HS + "/_matrix/media/v3/upload?filename=" + urllib.parse.quote(name), data=data, method="POST",
                                 headers={"Authorization": "Bearer " + TOKEN, "Content-Type": p.get("mime") or "application/octet-stream"})
    with urllib.request.urlopen(req, timeout=180) as r:
        uri = json.loads(r.read().decode()).get("content_uri")
    if not uri:
        raise RuntimeError("serwer nie przyjął pliku")
    kind = p.get("kind")
    msgtype = {"photo": "m.image", "video": "m.video", "voice": "m.audio", "music": "m.audio"}.get(kind, "m.file")
    body = {"msgtype": msgtype, "body": name, "url": uri, "info": {"mimetype": p.get("mime"), "size": len(data)}}
    if kind == "voice":
        body["org.matrix.msc3245.voice"] = {}
    mx("PUT", f"rooms/{urllib.parse.quote(room)}/send/m.room.message/{uuid.uuid4().hex}", body, timeout=30)


def deliver(room, parts):
    """Wysyła części po kolei, z pauzą „pisze…”. Każdy błąd trafia do aktywności — nic nie ginie po cichu."""
    for p in parts:
        try:
            if p.get("pause"):
                typing(room, True); time.sleep(float(p["pause"]))
            if p.get("kind") == "text":
                say(room, p.get("text", "")); log_activity(False, "bot", p.get("text", ""))
            else:
                send_media(room, p); log_activity(False, "bot", "[" + p.get("kind", "file") + "] " + os.path.basename(p.get("path", "")))
        except Exception as e:
            log_activity(False, "bot ✗", "Nie udało się wysłać (" + str(p.get("kind")) + "): " + str(e))
        finally:
            typing(room, False)


def handle(room, sender, text):
    text = (text or "").strip()
    if not text:
        return
    log_activity(True, sender, text)
    if text.lower() in ("!id", "/id"):
        reply = "Twoje konto: " + sender
    elif not allowed(sender):
        reply = f"Nie mam Twojej zgody na rozmowę. Twoje konto: {sender}. Właściciel bota musi je wpisać w ustawieniach wtyczki Matrix bot w LocalMind."
    elif text.lower() in ("!reset", "/reset"):
        send({"host": "reset", "params": {"key": "matrix:" + sender.lower()}}); reply = "Pamięć rozmowy wyczyszczona."
    elif not rate_ok(sender):
        return
    else:
        deliver(room, host_reply("matrix:" + sender.lower(), text))
        return
    try:
        say(room, reply); log_activity(False, "bot", reply)
    except Exception as e:
        log_activity(False, "bot ✗", "Nie udało się wysłać: " + str(e))


def run():
    if not TOKEN:
        set_status("brak tokena"); return
    try:
        STATE["me"] = mx("GET", "account/whoami").get("user_id", "")
    except urllib.error.HTTPError as e:
        set_status("błąd: zły token" if e.code in (401, 403) else f"błąd HTTP {e.code}"); return
    except Exception as e:
        set_status("błąd: " + str(e)); return
    set_status("działa — " + STATE["me"])
    since = None
    flt = urllib.parse.quote(json.dumps({"room": {"timeline": {"limit": 5}}}))
    while True:
        try:
            q = f"sync?timeout=25000&filter={flt}" + (f"&since={urllib.parse.quote(since)}" if since else "&timeout=0")
            d = mx("GET", q, timeout=60)
            first = since is None
            since = d.get("next_batch", since)
            if first:
                continue  # stare wiadomości pomijamy
            for room, info in (d.get("rooms", {}).get("invite", {}) or {}).items():
                inviter = next((e.get("sender", "") for e in info.get("invite_state", {}).get("events", []) if e.get("type") == "m.room.member"), "")
                if inviter.lower() in ALLOWED or EVERYONE:
                    try:
                        mx("POST", f"rooms/{urllib.parse.quote(room)}/join", {})
                    except Exception:
                        pass
            for room, info in (d.get("rooms", {}).get("join", {}) or {}).items():
                for e in info.get("timeline", {}).get("events", []):
                    if e.get("type") == "m.room.message" and e.get("sender") != STATE["me"] and (e.get("content") or {}).get("msgtype") == "m.text":
                        handle(room, e["sender"], e["content"].get("body", ""))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(10)
            else:
                set_status(f"błąd HTTP {e.code}"); time.sleep(10)
        except Exception as e:
            set_status("błąd: " + str(e)); time.sleep(5)


if __name__ == "__main__":
    threading.Thread(target=reader, daemon=True).start()
    send({"event": "ready", "data": {}})
    run()
    while True:
        time.sleep(60)
