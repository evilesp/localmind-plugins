---
name: code-review
description: Przegląd kodu pod kątem błędów, bezpieczeństwa i czytelności. Zwraca uporządkowaną listę uwag z ważnością i propozycją poprawki.
---
# Przegląd kodu

Użyj, gdy użytkownik prosi o review, „sprawdź ten kod” albo wkleja diff. Jeśli kod jest w plikach, najpierw go przeczytaj (nie recenzuj z pamięci).

## Co sprawdzać (w tej kolejności)
1. **Poprawność** — błędy logiczne, przypadki brzegowe, null/nil, off-by-one, wyścigi, błędne typy.
2. **Bezpieczeństwo** — wstrzyknięcia (SQL/shell), niezaufane dane, sekrety w kodzie, ścieżki plików.
3. **Obsługa błędów** — połknięte wyjątki, brak limitów czasu, brak sprzątania zasobów.
4. **Wydajność** — tylko gdy realny problem (pętla w pętli, N+1, zbędne kopie).
5. **Czytelność** — nazwy, długie funkcje, duplikacja. Najniższy priorytet.

## Format
Dla każdej uwagi: `[krytyczna | ważna | drobna] plik:linia — problem → proponowana poprawka` (z krótkim fragmentem kodu, jeśli pomaga).
Na końcu: 1–2 zdania ogólnej oceny i co poprawić najpierw.

Nie zgłaszaj rzeczy, w których nie masz pewności — napisz wtedy „do sprawdzenia”.
