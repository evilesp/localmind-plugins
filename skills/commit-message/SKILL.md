---
name: commit-message
description: Pisze komunikat commita (Conventional Commits) na podstawie diffa lub opisu zmian: krótki tytuł i, jeśli trzeba, treść z uzasadnieniem.
---
# Komunikat commita

Użyj, gdy użytkownik prosi o commit message. Jeśli możesz, uruchom `git diff --staged` (albo `git diff`) i przeczytaj zmiany.

## Format
```
typ(zakres): krótki opis w trybie rozkazującym

Dlaczego ta zmiana była potrzebna (nie „co” — to widać w diffie).
```
- Typy: `feat`, `fix`, `refactor`, `perf`, `docs`, `test`, `chore`, `build`.
- Tytuł do 72 znaków, bez kropki. Treść zawijana do ok. 72 znaków.
- Jedna zmiana logiczna = jeden commit; jeśli diff miesza kilka tematów, zaproponuj podział.
- Pisz w języku, w którym są dotychczasowe commity w repozytorium (`git log -5 --oneline`).
