#!/usr/bin/env python3
"""Silnik wtyczki: Kalendarz i Przypomnienia przez AppleScript. Protokół: JSON po linii na stdin/stdout."""
import json, subprocess, sys
from datetime import datetime, timedelta


def osa(script, timeout=45):
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        msg = r.stderr.strip() or "osascript failed"
        if "-1743" in msg or "not allowed" in msg.lower():
            msg = "Brak zgody: Ustawienia systemu → Prywatność i ochrona → Automatyzacja → pozwól LocalMind sterować Kalendarzem/Przypomnieniami. " + msg
        raise RuntimeError(msg)
    return r.stdout.strip()


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def parse(s):
    s = str(s).strip().replace("T", " ")
    for f in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, f)
        except ValueError:
            pass
    raise ValueError("Zły format daty (oczekiwano YYYY-MM-DD HH:MM): " + s)


def date_script(var, d):
    # niezależne od ustawień regionalnych: składamy datę z elementów
    return (f"set {var} to current date\nset day of {var} to 1\nset year of {var} to {d.year}\nset month of {var} to {d.month}\n"
            f"set day of {var} to {d.day}\nset hours of {var} to {d.hour}\nset minutes of {var} to {d.minute}\nset seconds of {var} to 0\n")


def add_reminder(p):
    title = p.get("title") or ""
    if not title:
        raise ValueError("Brak tytułu.")
    s = ""
    props = "{name:" + q(title) + "}"
    if p.get("when"):
        s += date_script("dueD", parse(p["when"]))
        props = "{name:" + q(title) + ", due date:dueD}"
    target = f"list {q(p['list'])}" if p.get("list") else "default list"
    s += f'tell application "Reminders"\nmake new reminder at end of reminders of {target} with properties {props}\nend tell\nreturn "ok"'
    osa(s)
    return "Dodano przypomnienie: " + title + (" (" + p["when"] + ")" if p.get("when") else "")


def list_reminders(p):
    sel = f"reminders of list {q(p['list'])}" if p.get("list") else "reminders"
    s = f'''tell application "Reminders"
set out to ""
repeat with r in ({sel} whose completed is false)
set dd to ""
try
set d to due date of r
set dd to ((year of d) as string) & "-" & ((month of d as integer) as string) & "-" & ((day of d) as string) & " " & ((hours of d) as string) & ":" & ((minutes of d) as string)
end try
set out to out & (name of r) & " | " & dd & linefeed
end repeat
return out
end tell'''
    out = osa(s)
    return out or "Brak otwartych przypomnień."


def add_event(p):
    title = p.get("title") or ""
    if not title or not p.get("start"):
        raise ValueError("Podaj tytuł i początek (YYYY-MM-DD HH:MM).")
    st = parse(p["start"])
    en = parse(p["end"]) if p.get("end") else st + timedelta(hours=1)
    cal = f"calendar {q(p['calendar'])}" if p.get("calendar") else "first calendar whose writable is true"
    props = "{summary:" + q(title) + ", start date:sD, end date:eD" + (", description:" + q(p["notes"]) if p.get("notes") else "") + "}"
    s = date_script("sD", st) + date_script("eD", en) + f'tell application "Calendar"\ntell ({cal})\nmake new event with properties {props}\nend tell\nend tell\nreturn "ok"'
    osa(s)
    return f"Dodano wydarzenie: {title}, {st:%Y-%m-%d %H:%M}–{en:%H:%M}"


def list_events(p):
    days = max(1, min(60, int(float(p.get("days") or 7))))
    a, b = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0), None
    b = a + timedelta(days=days)
    s = date_script("d1", a) + date_script("d2", b) + '''tell application "Calendar"
set out to ""
repeat with c in calendars
try
repeat with e in (every event of c whose start date >= d1 and start date < d2)
set d to start date of e
set out to out & ((year of d) as string) & "-" & ((month of d as integer) as string) & "-" & ((day of d) as string) & " " & ((hours of d) as string) & ":" & ((minutes of d) as string) & " | " & (summary of e) & " | " & (name of c) & linefeed
end repeat
end try
end repeat
return out
end tell'''
    out = osa(s, timeout=55)
    lines = sorted(set(l for l in out.splitlines() if l.strip()))
    return "\n".join(lines) or "Brak wydarzeń w tym okresie."


METHODS = {"add_reminder": add_reminder, "list_reminders": list_reminders, "add_event": add_event, "list_events": list_events}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            m = json.loads(line)
            fn = METHODS.get(m.get("method"))
            if not fn:
                raise ValueError("Nieznana metoda: " + str(m.get("method")))
            res = {"id": m.get("id"), "result": fn(m.get("params") or {})}
        except Exception as e:
            res = {"id": (m or {}).get("id") if isinstance(locals().get("m"), dict) else None, "error": str(e)}
        sys.stdout.write(json.dumps(res, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
