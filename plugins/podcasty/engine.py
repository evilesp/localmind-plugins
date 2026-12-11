#!/usr/bin/env python3
"""Silnik wtyczki Podcasty: wyszukiwanie (iTunes Search API) i odcinki z kanałów RSS. JSON po linii na stdin/stdout."""
import html, json, re, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

UA = {"User-Agent": "LocalMind-Podcasty/1.0"}
ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"


def get(url, limit=6_000_000):
    if not re.match(r"^https?://", url):
        raise ValueError("Tylko adresy http(s).")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        return r.read(limit)


def clean(s, n=500):
    s = re.sub(r"<[^>]+>", " ", html.unescape(s or ""))
    return re.sub(r"\s+", " ", s).strip()[:n]


def search(p):
    term = (p.get("term") or "").strip()
    if not term:
        raise ValueError("Podaj frazę.")
    d = json.loads(get("https://itunes.apple.com/search?" + urllib.parse.urlencode({"media": "podcast", "limit": 20, "term": term})))
    out = [{"name": r.get("collectionName"), "artist": r.get("artistName"), "feed": r.get("feedUrl"), "art": r.get("artworkUrl100") or r.get("artworkUrl600"), "genre": r.get("primaryGenreName")}
           for r in d.get("results", []) if r.get("feedUrl")]
    return json.dumps(out, ensure_ascii=False)


def episodes(p):
    root = ET.fromstring(get(p.get("feed") or ""))
    ch = root.find("channel")
    if ch is None:
        raise ValueError("To nie jest kanał RSS podcastu.")
    art = ch.find(ITUNES + "image")
    show = {"title": clean(ch.findtext("title"), 200), "art": (art.get("href") if art is not None else "") or (ch.findtext("image/url") or "")}
    eps = []
    for it in ch.findall("item")[:60]:
        enc = it.find("enclosure")
        if enc is None or not enc.get("url"):
            continue
        eps.append({"title": clean(it.findtext("title"), 200), "date": clean(it.findtext("pubDate"), 40), "audio": enc.get("url"),
                    "duration": clean(it.findtext(ITUNES + "duration"), 20), "desc": clean(it.findtext("description") or it.findtext(ITUNES + "summary"), 900)})
    return json.dumps({"show": show, "episodes": eps}, ensure_ascii=False)


METHODS = {"search": search, "episodes": episodes}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        mid = None
        try:
            m = json.loads(line); mid = m.get("id")
            fn = METHODS.get(m.get("method"))
            if not fn:
                raise ValueError("Nieznana metoda.")
            res = {"id": mid, "result": fn(m.get("params") or {})}
        except Exception as e:
            res = {"id": mid, "error": str(e)}
        sys.stdout.write(json.dumps(res, ensure_ascii=False) + "\n"); sys.stdout.flush()


if __name__ == "__main__":
    main()
