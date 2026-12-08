# Implementation plan — pl-layoffs-tracker

Each phase starts with a separate prompt in Claude Code. Claude asks for consent before
running agents and before committing. Claude never pushes — the user pushes to GitHub.

Language rule: code, comments, tests, docs and commit messages are in English. Only the
output reports (SVG infographics) use the language of the tracked region — Polish for Poland.

## Phase 0 — repository skeleton (done)
> Read CLAUDE.md and docs/PLAN.md. Prepare the repository skeleton following the structure
> in CLAUDE.md: README.md (project description, methodology, data limitations, report
> sections), .gitignore, empty directories with .gitkeep. Show the plan before writing.
> Then initialise git and propose the first commit. GitHub repo: public,
> pl-layoffs-tracker.

## Phase 1 — merge script
> Write scripts/merge_staging.py (Python, standard library only):
> reads the JSON files from data/staging/ given as arguments, assigns ids, deduplicates
> according to the rules in CLAUDE.md, fills in first_seen/last_updated, writes
> data/layoffs.csv and prints a summary (new / updated / conflicts needing a decision).
> Do not resolve conflicts automatically — list them. Add tests in tests/ (unittest).

## Phase 2 — backfill (the actual subagent exercise)
> /backfill 30

What to watch: whether the agent prompts are self-contained, how many entries each
segment returns, how many duplicates appear across segments, what the verifier finds.

## Phase 3 — infographic generator
> Write scripts/report.py: `--period week|month --value <YYYY-Www|YYYY-MM>`.
> Generates a self-contained SVG file (no external resources, readable in the GitHub
> README in both light and dark mode — its own background, not transparent), about
> 900 px wide. Content: title and period; 3 tiles (total jobs, number of events, number
> of companies); top 10 companies (horizontal bars with job counts); breakdown by sector;
> breakdown by voivodeship (list or bars — map optional later); timeline (events by
> day/week); footer: data source, generation date, share of verified entries and of
> entries with confidence=low. Entries without a headcount count as events but not in
> the total (show "+N without a reported figure"). Standard library only.
> All text in the SVG is in Polish (region language), kept in one label dictionary.
> First show an ASCII layout sketch, then the code. Add tests.

After the first infographic is generated, review it and give feedback — iterate within
this phase.

## Phase 4 — routine
- Daily: `/daily`
- Mondays: `/weekly`
- 1st of the month: `/monthly`

## Phase 5 (optional) — automation
To be reviewed together with Claude Code before rollout:
- **Windows Task Scheduler** running Claude Code non-interactively (`claude -p ...`) —
  the computer must be on; tool permissions must be set (`--allowedTools`), because nobody
  approves actions in this mode. Commit stays manual or a separate decision; push is
  always manual.
- Remember: every automated run uses the Pro plan quota.
