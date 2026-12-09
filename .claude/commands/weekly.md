---
description: Raport tygodniowy - weryfikacja nowych wpisów + infografika SVG
argument-hint: [tydzień ISO, np. 2026-W50; domyślnie poprzedni pełny tydzień]
---

Raport tygodniowy dla tygodnia $ARGUMENTS (jeśli puste: poprzedni pełny tydzień ISO, pon–niedz).

1. Wybierz wiersze z `announced_date` lub `first_seen` w tym tygodniu, które mają `verified=no`.
   Jeśli jest ich więcej niż 5 — wylosuj 5 (priorytet: największe liczby etatów).
2. Zapytaj o zgodę i uruchom `layoffs-verifier` na tych wierszach. Pokaż wyniki,
   poprawki zastosuj po mojej zgodzie.
3. Uruchom `python scripts/report.py --period week --value <tydzień>` →
   `reports/weekly/<tydzień>.svg`.
4. Zaktualizuj sekcję „Najnowszy raport” w README (osadzony SVG + link do archiwum).
5. Pokaż podsumowanie liczbowe i zapytaj o commit.
