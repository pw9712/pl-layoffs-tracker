---
description: Raport miesięczny - infografika SVG (bez AI researchu)
argument-hint: [miesiąc RRRR-MM; domyślnie poprzedni pełny miesiąc]
---

Raport miesięczny dla $ARGUMENTS (jeśli puste: poprzedni pełny miesiąc).

1. Sprawdź jakość danych za ten miesiąc: wiersze z `confidence=low`, `verified=failed`,
   puste `jobs_cut` i `jobs_cut_pct`. Pokaż listę — nie poprawiaj bez zgody.
2. Uruchom `python scripts/report.py --period month --value <RRRR-MM>` →
   `reports/monthly/<RRRR-MM>.svg`.
3. Zaktualizuj README (sekcja miesięczna + archiwum).
4. Pokaż podsumowanie i zapytaj o commit.
