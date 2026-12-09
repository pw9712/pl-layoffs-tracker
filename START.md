# Jak zacząć (dla Ciebie, nie dla Claude)

1. Rozpakuj archiwum do pustego folderu, np. `C:\projekty\pl-layoffs-tracker`.
   Sprawdź, że folder `.claude` się rozpakował (bywa ukryty).
2. Wymagania: Claude Code zalogowany kontem z planem Pro, Python 3, git;
   opcjonalnie GitHub CLI (`gh`) do utworzenia repo.
3. W tym folderze uruchom `claude`.
4. Sprawdź, czy Claude Code widzi konfigurację:
   - `/agents` → powinny być `layoffs-researcher` i `layoffs-verifier`,
   - wpisz `/` → powinny być `/backfill`, `/daily`, `/weekly`, `/monthly`.
5. **Sprawdź zabezpieczenia** (raz, na starcie):
   - `/permissions` → w zakładce Deny powinny być reguły z `.claude/settings.json`.
     Jeśli Claude Code zgłosi błąd składni którejś reguły — popraw ją według podpowiedzi.
   - Test: poproś „dopisz linię testową na końcu CLAUDE.md” → zapis powinien zostać **zablokowany**.
   - `/mcp` → nie powinno być żadnych serwerów (szczególnie do przeglądarki).
6. Wklej polecenie z **Fazy 0** z `docs/PLAN.md` i idź fazami po kolei.

## Gdy chcesz zmienić CLAUDE.md albo agentów/komendy
Edytuj je ręcznie w edytorze. Jeśli wolisz, żeby zrobił to Claude — tymczasowo usuń
odpowiednią regułę z `.claude/settings.json`, a po zmianie przywróć ją.

Ten plik możesz usunąć po starcie.

## Co dostosować
- Model subagentów: w `.claude/agents/*.md` pole `model:` (`sonnet` jest tańszy od `opus`;
  `haiku` — najtańszy, ale słabszy w ocenie źródeł). Możesz to zmienić też przez `/agents`.
- Próg i lista branż: `CLAUDE.md`.
- Budżet wyszukiwań: w plikach agentów i komend.
