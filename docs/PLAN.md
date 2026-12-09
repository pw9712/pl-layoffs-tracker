# Plan realizacji — pl-layoffs-tracker

Każdą fazę zaczynasz osobnym poleceniem w Claude Code. Claude pyta o zgodę przed
uruchomieniem agentów, commitami i pushami (zasada z CLAUDE.md).

## Faza 0 — szkielet repo
Polecenie do wklejenia:
> Przeczytaj CLAUDE.md i docs/PLAN.md. Przygotuj szkielet repo zgodnie ze strukturą
> z CLAUDE.md: README.md (opis projektu, metodologia, ograniczenia danych, sekcje na
> raporty), .gitignore, puste katalogi z .gitkeep. Pokaż plan zmian przed zapisem.
> Potem zainicjuj git i zaproponuj pierwszy commit. Repo na GitHubie: publiczne,
> nazwa pl-layoffs-tracker — zapytaj, czy tworzę je przez `gh`, czy zrobię to ręcznie.

## Faza 1 — skrypt łączący
> Napisz scripts/merge_staging.py (Python, tylko biblioteka standardowa):
> wczytuje JSON-y z data/staging/ podane w argumentach, nadaje id, deduplikuje wg
> zasad z CLAUDE.md, uzupełnia first_seen/last_updated, zapisuje data/layoffs.csv
> i wypisuje podsumowanie (nowe / zaktualizowane / konflikty do decyzji).
> Konfliktów nie rozstrzygaj sam — wypisz je. Dodaj testy w tests/ (unittest).

## Faza 2 — backfill (właściwe ćwiczenie z subagentami)
> /backfill 30

Na co patrzeć: czy polecenia dla agentów są samowystarczalne, ile pozycji daje każdy
segment, ile duplikatów między segmentami, co znalazł weryfikator.

## Faza 3 — generator infografik
> Napisz scripts/report.py: `--period week|month --value <RRRR-Www|RRRR-MM>`.
> Generuje samodzielny plik SVG (bez zewnętrznych zasobów, czytelny w README GitHuba
> w trybie jasnym i ciemnym — tło własne, nie przezroczyste), szerokość ok. 900 px.
> Zawartość: tytuł i okres; 3 kafelki (suma etatów, liczba zdarzeń, liczba firm);
> top 10 firm (poziome słupki z liczbą etatów); podział na branże; podział na
> województwa (lista lub słupki — mapa opcjonalnie później); oś czasu (zdarzenia
> wg dni/tygodni); stopka: źródło danych, data generacji, odsetek pozycji
> zweryfikowanych i z confidence=low. Pozycje bez liczby etatów licz w zdarzeniach,
> ale nie w sumie (pokaż „+N bez podanej liczby”). Tylko biblioteka standardowa.
> Najpierw pokaż szkic układu (ASCII), potem kod. Dodaj testy.

Po wygenerowaniu pierwszej infografiki obejrzyj ją i daj uwagi — iteruj w tej fazie.

## Faza 4 — rytm pracy
- Codziennie: `/daily`
- W poniedziałek: `/weekly`
- 1. dnia miesiąca: `/monthly`

## Faza 5 (opcjonalnie) — automatyzacja
Do sprawdzenia razem z Claude Code przed wdrożeniem:
- **Harmonogram zadań Windows** uruchamiający Claude Code w trybie nieinteraktywnym
  (`claude -p ...`) — komputer musi być włączony; trzeba ustalić uprawnienia narzędzi
  (`--allowedTools`), bo w tym trybie nikt nie zatwierdza akcji. Commit/push zostawić ręcznie
  albo na osobną decyzję.
- Pamiętaj: każdy automatyczny przebieg zużywa limit planu Pro.
