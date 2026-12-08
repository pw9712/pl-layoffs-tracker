---
description: One-off backfill of the dataset for the last N days using 3 researchers + a verifier
argument-hint: [number of days, default 30]
---

Backfill the layoffs tracker for the last $ARGUMENTS days (if empty: 30). Count the date
range back from today.

1. **Plan and consent:** show me the date range, the 3 segments (A, B, C from CLAUDE.md),
   the staging file names and the researcher prompt. Wait for my "yes".
2. **Fan-out:** run 3 `layoffs-researcher` subagents in parallel (one per segment),
   each writing to `data/staging/backfill-<segment>-<date>.json`.
3. **Supervision:** as the agents finish, report briefly (number of entries, NOTES). If a
   result is clearly weak — propose a correction or a re-run; do not do it without consent.
4. **Merge:** merge staging into `data/layoffs.csv` (use `scripts/merge_staging.py`; if it
   does not exist yet — first propose writing it). Show: how many new, how many
   duplicates, conflicts.
5. **Verification:** sample 5 rows and run `layoffs-verifier`. Show the results and the
   proposed fixes; apply them only after my consent, set `verified`.
6. Summarise (table of the top 10 by number of jobs) and ask about a commit.
   Never push — I push myself.
