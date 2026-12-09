---
description: Weekly report - verification of new entries + SVG infographic
argument-hint: [ISO week, e.g. 2026-W50; default: previous full week]
---

Weekly report for week $ARGUMENTS (if empty: the previous full ISO week, Mon–Sun).

1. Select rows with `announced_date` or `first_seen` in that week that have `verified=no`.
   If there are more than 5 — pick 5 (priority: the largest number of jobs).
2. Ask for consent and run `layoffs-verifier` on those rows. Show the results; apply
   fixes after my consent.
3. Run `python scripts/report.py --period week --value <week>` →
   `reports/weekly/<week>.svg` (report text in Polish, the region language).
   The script also writes `reports/weekly/<week>.md` (the infographic + all events with
   clickable source links).
4. Update the "Latest weekly report" section in the README: embedded SVG, a link
   "Szczegóły i źródła →" to `reports/weekly/<week>.md` right below it, and an archive link.
5. Show a numeric summary and ask about a commit. Never push — I push myself.
