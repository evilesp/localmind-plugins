# LocalMind – wtyczki i umiejętności

Katalog dla aplikacji LocalMind (Ustawienia → Wtyczki → „Z GitHuba” i Ustawienia → Umiejętności).

- `index.json` — lista tego, co aplikacja może pobrać (generowana skryptem z folderów `plugins/` i `skills/`).
- `skills/<nazwa>/SKILL.md` — umiejętność: nagłówek `name` + `description`, treść to instrukcje dla AI.
- `plugins/<id>/plugin.json` — wtyczka: wygląd (`entry`, strona HTML), silnik (`engine`: program rozmawiający JSON-em po linii), narzędzia dla AI (`tools`) i ustawienia (`settings`).

## Własna wtyczka

```json
{
  "id": "moja-wtyczka", "name": "Moja wtyczka", "version": "1.0.0", "icon": "star",
  "entry": "index.html",
  "engine": { "command": "zsh", "args": ["engine.sh"] },
  "tools": [{ "name": "hello", "description": "Says hello", "params": [{ "name": "who", "type": "string" }] }],
  "settings": [{ "key": "token", "label": "Token", "type": "secret" }]
}
```

Strona HTML dostaje `window.localmind`:
`engine(method, params)`, `ask(prompt, system)`, `get(key)`, `set(key, value)`, `open(url)`, `notify(title, body)`, `on(event, fn)`
oraz zmienne CSS `--lm-bg`, `--lm-text`, `--lm-muted`, `--lm-accent`, `--lm-card`, `--lm-line` (wygląd zgodny z motywem aplikacji).

Silnik czyta ze standardowego wejścia linie `{"id":1,"method":"nazwa","params":{…}}` i odpowiada `{"id":1,"result":…}` albo `{"id":1,"error":"…"}`;
może też sam wysłać `{"event":"nazwa","data":…}` (trafia do `localmind.on`). Ustawienia dostaje w zmiennych `LM_SETTING_<KLUCZ>`.
