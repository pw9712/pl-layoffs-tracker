---
description: Jednorazowe wypełnienie bazy za ostatnie N dni przy użyciu 3 researcherów + weryfikatora
argument-hint: [liczba dni, domyślnie 30]
---

Backfill trackera zwolnień za ostatnie $ARGUMENTS dni (jeśli puste: 30). Zakres dat licz od dzisiejszej daty.

1. **Plan i zgoda:** pokaż mi zakres dat, 3 segmenty (A, B, C z CLAUDE.md), nazwy plików
   staging i treść polecenia dla researchera. Czekaj na moje „tak”.
2. **Fan-out:** uruchom równolegle 3 subagentów `layoffs-researcher` (po jednym na segment),
   każdy zapisuje do `data/staging/backfill-<segment>-<data>.json`.
3. **Nadzór:** gdy agenci kończą, krótko raportuj (liczba pozycji, NOTES). Jeśli któryś wynik
   jest wyraźnie słaby — zaproponuj korektę lub ponowne uruchomienie, nie rób tego bez zgody.
4. **Scalenie:** połącz staging w `data/layoffs.csv` (użyj `scripts/merge_staging.py`,
   a jeśli jeszcze nie istnieje — najpierw zaproponuj jego napisanie). Pokaż: ile nowych,
   ile zduplikowanych, sprzeczności.
5. **Weryfikacja:** wylosuj 5 wierszy i uruchom `layoffs-verifier`. Pokaż wyniki
   i proponowane poprawki; zastosuj je dopiero po mojej zgodzie, ustaw `verified`.
6. Podsumuj (tabela top 10 wg liczby etatów) i zapytaj o commit.
