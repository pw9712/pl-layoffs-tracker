# pl-layoffs-tracker

Tracker zwolnień w **Polsce** — wszystkie branże. Baza aktualizowana codziennie,
raporty tygodniowe i miesięczne w formie infografik SVG.

## Najnowszy raport tygodniowy

<!-- WEEKLY:START -->
_Pierwszy raport wkrótce._
<!-- WEEKLY:END -->

## Najnowszy raport miesięczny

<!-- MONTHLY:START -->
_Pierwszy raport wkrótce._
<!-- MONTHLY:END -->

## Archiwum

- Raporty tygodniowe: [`reports/weekly/`](reports/weekly/) (`RRRR-Www.svg`)
- Raporty miesięczne: [`reports/monthly/`](reports/monthly/) (`RRRR-MM.svg`)

## Metodologia

- **Zakres:** zwolnienia dotyczące pracowników zatrudnionych w Polsce, we wszystkich
  branżach — także globalne redukcje, jeśli podano liczbę etatów lub lokalizację w Polsce.
- **Próg:** zwolnienia od ok. **20 etatów**; mniejsze tylko w przypadku znanych firm lub zakładów.
- **Źródła:** media ogólnopolskie i regionalne (m.in. PAP Biznes, Bankier, Business Insider
  Polska, Puls Biznesu, Rzeczpospolita, money.pl), raporty bieżące ESPI/EBI spółek
  giełdowych, komunikaty firm.
- **Rytm:** codzienny przegląd informacji z ostatnich 48 godzin; w poniedziałek raport
  tygodniowy, 1. dnia miesiąca raport miesięczny.
- **Potwierdzanie:** każdą liczbę etatów staramy się potwierdzić w dwóch niezależnych
  źródłach. Poziom pewności każdej pozycji:
  - `high` — co najmniej dwa zgodne źródła,
  - `medium` — jedno solidne źródło,
  - `low` — informacja niepotwierdzona lub dane sprzeczne (pozycja zostaje, ale jest oznaczona).
- **Weryfikacja:** przed każdym raportem tygodniowym losowa próbka nowych pozycji jest
  niezależnie sprawdzana u źródła (kolumna `verified`).
- **Deduplikacja:** ta sama firma, ogłoszenie w odstępie do 30 dni i ta sama lokalizacja
  to jedno zdarzenie — kolejne informacje aktualizują istniejący wiersz.
- **Liczenie w raportach:** pozycje bez podanej liczby etatów są liczone jako zdarzenia,
  ale nie wchodzą do sumy etatów.

## Ograniczenia danych

- To **nie jest pełny rejestr** zwolnień w Polsce — obejmuje tylko przypadki opisane
  publicznie (media, komunikaty spółek).
- Liczby to najczęściej **zapowiedzi** (np. „do 300 osób”, „do 2027 r.”), a nie
  zrealizowane zwolnienia. Ostateczna skala bywa mniejsza.
- Nie korzystamy z danych urzędowych/GUS o zwolnieniach grupowych (publikowane zbyt rzadko).
- Zbieranie i wstępna weryfikacja danych są wspierane przez AI (Claude Code). Mimo
  zasad jakości mogą zdarzyć się błędy — poprawki i brakujące przypadki zgłaszaj
  w [Issues](https://github.com/pw9712/pl-layoffs-tracker/issues), najlepiej z linkiem do źródła.

## Dane

Główna baza: [`data/layoffs.csv`](data/layoffs.csv) (UTF-8, separator `,`).
Jeden wiersz = jedno zdarzenie zwolnień.

| kolumna | opis |
|---|---|
| `id` | `slug-firmy-RRRR-MM` (miesiąc ogłoszenia) |
| `company` | nazwa firmy |
| `announced_date` | data ogłoszenia / pierwszej informacji (`RRRR-MM-DD`) |
| `jobs_cut` | liczba etatów lub puste |
| `jobs_cut_pct` | % załogi, jeśli podano zamiast liczby |
| `jobs_note` | uwagi do liczby, np. „do 2027”, „maks.” |
| `locations` | miasta/województwa w Polsce, rozdzielone `;` |
| `voivodeship` | województwo główne lub `wiele` |
| `sector` | `przemysł`, `automotive`, `energetyka-górnictwo`, `IT`, `SSC-BPO`, `finanse`, `telekom-media`, `handel`, `logistyka-transport`, `sektor-publiczny`, `inne` |
| `stated_reason` | podany powód (krótko, własnymi słowami) |
| `source_urls` | źródła, rozdzielone ` \| ` |
| `confidence` | `high` / `medium` / `low` |
| `verified` | `yes` / `no` / `failed` |
| `first_seen` | data dodania do bazy |
| `last_updated` | data ostatniej zmiany |
| `notes` | sprzeczności, uwagi |

Surowe wyniki researchu (JSON) trafiają do [`data/staging/`](data/staging/) i są
przechowywane, żeby dało się prześledzić pochodzenie każdego wiersza.

## Struktura repo

```
README.md
data/layoffs.csv           # główna baza
data/staging/              # surowe wyniki researchu (JSON)
reports/weekly/            # infografiki tygodniowe (SVG)
reports/monthly/           # infografiki miesięczne (SVG)
scripts/                   # generator infografik, łączenie danych
tests/                     # testy skryptów
docs/PLAN.md               # plan realizacji projektu
```

## Jak powstaje

Projekt prowadzony z użyciem [Claude Code](https://claude.com/claude-code):
research przy wypełnianiu bazy wykonują subagenci (osobno dla przemysłu, usług biurowych
oraz handlu/logistyki i reszty), a niezależny agent weryfikuje próbki. Infografiki
generuje skrypt Pythona (biblioteka standardowa), nie model.

## Licencja

- Kod (`scripts/`, `tests/`): [MIT](LICENSE).
- Dane (`data/`) i raporty (`reports/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.pl) —
  można je wykorzystywać z podaniem źródła („pl-layoffs-tracker”, link do repozytorium).
  Prawa do treści artykułów źródłowych należą do ich wydawców; baza zawiera tylko fakty i linki.
