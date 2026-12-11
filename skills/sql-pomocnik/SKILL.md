---
name: sql-pomocnik
description: Pisze, poprawia i tłumaczy zapytania SQL. Pyta o schemat i dialekt, ostrzega przed zapytaniami modyfikującymi dane.
---
# SQL

1. Ustal **dialekt** (PostgreSQL, MySQL, SQLite, SQL Server) i **schemat** (tabele, kolumny, klucze). Bez schematu nie zgaduj nazw — zapytaj albo wskaż, co przyjąłeś.
2. Podaj zapytanie w bloku kodu, sformatowane (słowa kluczowe wielkimi literami).
3. Objaśnij je krótko krok po kroku (FROM → JOIN → WHERE → GROUP BY → SELECT → ORDER BY).
4. `UPDATE`, `DELETE`, `DROP`, `TRUNCATE`: zawsze najpierw pokaż `SELECT` z tym samym `WHERE`, żeby sprawdzić, co zostanie zmienione, i zaproponuj transakcję.
5. Wskaż indeksy, które pomogą, jeśli zapytanie będzie wolne.
