---
description: Daily dataset update (no subagents, quota-friendly)
---

Daily update of the tracker of layoffs in Poland. **Do not run subagents.**

1. Search for news about layoffs in Poland from the last **48 hours** (overlap in case of
   delays), all industries. Budget: at most ~8 searches and 8 opened pages.
2. For each item check in `data/layoffs.csv` whether it is a new event or an update of an
   existing one (deduplication rules in CLAUDE.md).
3. Save the result to `data/staging/daily-<date>.json` and merge it with
   `scripts/merge_staging.py`.
4. Show briefly: new entries, updated entries, rejected ones (below threshold / outside Poland).
5. Ask about a commit (`data: daily <date>`). If nothing is new — say so and do not commit.
   Never push — I push myself.
