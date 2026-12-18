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

## Uprawnienia wtyczki (`permissions`)

- `"ask"` — silnik może prosić aplikację o odpowiedź jej modelu: `{"host":"ask","hid":"1","params":{"key":"rozmowa","text":"…"}}` → `{"hid":"1","result":"…"}`.
  `{"host":"reply",…}` robi to samo, ale odpowiedź jest „jak od człowieka” i dodatkowo zawiera `parts`: listę `{kind: text|photo|voice|video|music|file, text, path, mime, pause}`
  (styl, wulgarność, multimedia i test stylu ustawia użytkownik w ustawieniach wtyczki; silnik tylko wysyła części po kolei, odczekując `pause` sekund).
  `{"host":"reset","params":{"key":"rozmowa"}}` czyści pamięć rozmowy. Wtyczki z `"ask"` dostają w ustawieniach sekcję „Styl odpowiedzi”.
- `"listen"` — strona może używać mikrofonu przez `localmind.listen(lang)` / `localmind.on('listen', fn)` (rozpoznawanie mowy na Macu).

## Wtyczki natywne (skompilowane)

Wtyczka natywna to pakiet `.bundle` ze Swiftem, ładowany do aplikacji — dzięki temu może mieć pełny interfejs SwiftUI (od LocalMind 1.12.0 tak działają prawie wszystkie funkcje aplikacji poza czatem, trybem Code i pobieraniem modeli; wspólne silniki instalują się same razem z wtyczką, która ich potrzebuje).
Pakiet jest zbudowany pod **konkretne wydanie aplikacji** (numer wydania + wariant `main`/`intel`), więc leży w `native/<wydanie>-<wariant>/<id>.zip`
(np. `native/36-main/localmusic.zip`), a `index.json` ma dla niej `"native": true` i listę `"builds"`. Aplikacja pobiera paczkę pasującą do siebie;
po aktualizacji aplikacji do nowszego wydania wtyczka pokazuje „wymaga aktualizacji”, dopóki w repozytorium nie ma paczki dla tego wydania.

Źródła wtyczek natywnych są w repozytorium aplikacji, w `PluginSources/<Nazwa>/` (`plugin.json` + pliki `.swift`, klasa wejściowa dziedziczy po `LMNativePlugin`).

Budowanie i wysyłka (w repozytorium aplikacji, po zbudowaniu aplikacji danego wydania):

```
./Scripts/build-native-plugins.sh            # Apple Silicon + Intel (uniwersalne), build/native/<wydanie>-main/
./Scripts/build-native-plugins.sh --intel    # wariant Intel (macOS 13), build/native/<wydanie>-intel/
./Scripts/publish-plugins.sh                 # kopiuje paczki do PluginsRepo/native/…, odświeża index.json, robi commit
cd PluginsRepo && git push
```

Do testów bez GitHuba: `-pluginCatalogBase http://127.0.0.1:8950` (argument uruchomienia) wskazuje własny serwer z tym samym układem plików.

## LocalMind CLI

Wtyczki działają też w [LocalMind CLI](https://github.com/evilesp/localmind-cli): `/plugin install <id>`. Wersję terminalową daje plik `cli.js` obok `plugin.json` (eksportuje `register(api)`), a narzędzia z manifestu działają przez ten sam silnik co w aplikacji.
