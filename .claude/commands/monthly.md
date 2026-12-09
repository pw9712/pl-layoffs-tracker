---
description: Monthly report - SVG infographic (no AI research)
argument-hint: [month YYYY-MM; default: previous full month]
---

Monthly report for $ARGUMENTS (if empty: the previous full month).

1. Check data quality for the month: rows with `confidence=low`, `verified=failed`,
   empty `jobs_cut` and `jobs_cut_pct`. Show the list — do not fix anything without consent.
2. Run `python scripts/report.py --period month --value <YYYY-MM>` →
   `reports/monthly/<YYYY-MM>.svg` (report text in Polish, the region language).
   The script also writes `reports/monthly/<YYYY-MM>.md` (the infographic + all events
   with clickable source links).
3. Update the README: monthly section with the embedded SVG, a link "Szczegóły i źródła →"
   to `reports/monthly/<YYYY-MM>.md` right below it, + archive.
4. Show a summary and ask about a commit. Never push — I push myself.
