---
description: Codzienna aktualizacja bazy (bez subagentów, oszczędnie)
---

Codzienna aktualizacja trackera zwolnień w Polsce. **Nie uruchamiaj subagentów.**

1. Wyszukaj informacje o zwolnieniach w Polsce z ostatnich **48 godzin** (zakładka na
   wypadek opóźnień), wszystkie branże. Budżet: maks. ok. 8 wyszukiwań i 8 otwartych stron.
2. Dla każdej pozycji sprawdź w `data/layoffs.csv`, czy to nowe zdarzenie, czy aktualizacja
   istniejącego (zasady deduplikacji z CLAUDE.md).
3. Zapisz wynik do `data/staging/daily-<data>.json` i scal przez `scripts/merge_staging.py`.
4. Pokaż krótko: nowe pozycje, zaktualizowane, odrzucone (poniżej progu / spoza PL).
5. Zapytaj o commit (`data: daily <data>`). Jeśli nic nowego — napisz to i nie commituj.
