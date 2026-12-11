#!/usr/bin/env python3
"""Silnik wtyczki Home Assistant (REST API). Protokół: JSON po linii na stdin/stdout. Ustawienia w LM_SETTING_*."""
import json, os, re, sys, urllib.error, urllib.request

URL = (os.environ.get("LM_SETTING_URL") or "").rstrip("/")
TOKEN = os.environ.get("LM_SETTING_TOKEN") or ""
SAFE = re.compile(r"^[a-z0-9_]+$")


def api(method, path, body=None):
    if not URL or not TOKEN:
        raise RuntimeError("Uzupełnij adres i token w ustawieniach wtyczki Home Assistant.")
    req = urllib.request.Request(URL + "/api/" + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read().decode()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Home Assistant: HTTP {e.code}" + (" (zły token)" if e.code == 401 else ""))
    except urllib.error.URLError as e:
        raise RuntimeError("Nie mogę połączyć się z Home Assistant: " + str(e.reason))


def ha_list(p):
    dom = (p.get("domain") or "").strip().lower()
    out = []
    for s in api("GET", "states"):
        eid = s["entity_id"]
        if dom and not eid.startswith(dom + "."):
            continue
        name = (s.get("attributes") or {}).get("friendly_name", "")
        out.append(f"{eid} = {s['state']}" + (f"  ({name})" if name else ""))
        if len(out) >= 120:
            out.append("… (lista skrócona, podaj domenę)")
            break
    return "\n".join(out) or "Brak encji."


def ha_state(p):
    eid = (p.get("entity_id") or "").strip()
    if not re.match(r"^[a-z0-9_]+\.[a-z0-9_]+$", eid):
        raise ValueError("Zły entity_id.")
    s = api("GET", "states/" + eid)
    return json.dumps({"state": s["state"], "attributes": s.get("attributes", {})}, ensure_ascii=False)


def ha_call(p):
    dom, svc = (p.get("domain") or "").strip(), (p.get("service") or "").strip()
    if not SAFE.match(dom) or not SAFE.match(svc):
        raise ValueError("Zła domena lub usługa.")
    data = {}
    if p.get("data"):
        data = json.loads(p["data"]) if isinstance(p["data"], str) else dict(p["data"])
    if p.get("entity_id"):
        data["entity_id"] = p["entity_id"]
    api("POST", f"services/{dom}/{svc}", data)
    return f"OK: {dom}.{svc}" + (f" → {p['entity_id']}" if p.get("entity_id") else "")


METHODS = {"ha_list": ha_list, "ha_state": ha_state, "ha_call": ha_call}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        mid = None
        try:
            m = json.loads(line)
            mid = m.get("id")
            fn = METHODS.get(m.get("method"))
            if not fn:
                raise ValueError("Nieznana metoda.")
            res = {"id": mid, "result": fn(m.get("params") or {})}
        except Exception as e:
            res = {"id": mid, "error": str(e)}
        sys.stdout.write(json.dumps(res, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
