# pl-layoffs-tracker

A tracker of layoffs in **Poland** across all industries. The dataset is updated daily;
weekly and monthly reports are published as SVG infographics.

> Reports are published in Polish, the language of the tracked region.
> Code, data schema and documentation are in English.

## Latest weekly report

<!-- WEEKLY:START -->
_First report coming soon._
<!-- WEEKLY:END -->

## Latest monthly report

<!-- MONTHLY:START -->
[![Zwolnienia w Polsce — listopad 2026](reports/monthly/2026-11.svg)](reports/monthly/2026-11.md)

[Szczegóły i źródła →](reports/monthly/2026-11.md)
<!-- MONTHLY:END -->

## Archive

- Weekly reports: [`reports/weekly/`](reports/weekly/) (`YYYY-Www.svg`)
- Monthly reports: [`reports/monthly/`](reports/monthly/) (`YYYY-MM.svg`)

Each infographic has a companion page with the same name (`.md`) listing every event
with links to its sources.

## Usage

### With Claude Code

Open the repository folder in Claude Code and type a command in the chat:

| Command | When | What it does |
|---|---|---|
| `/daily` | every day | Searches news from the last 48 hours, merges new events into `data/layoffs.csv`, asks before committing. |
| `/weekly [YYYY-Www]` | Mondays | Verifies up to 5 new rows (asks first), builds the weekly SVG and its source page, updates this README, asks before committing. |
| `/monthly [YYYY-MM]` | 1st of the month | Builds the monthly SVG and its source page, updates this README, asks before committing. No web research. |
| `/backfill [days]` | once | Fills the dataset for the last N days (default 30) using research subagents and a verifier. |

Without an argument, `/weekly` and `/monthly` use the last full week or month.
Nothing is committed without confirmation, and nothing is ever pushed automatically.

### Scripts only (no Claude needed)

Python 3, standard library only:

```
python scripts/report.py --period week  --value 2026-W50   # -> reports/weekly/2026-W50.svg + .md
python scripts/report.py --period month --value 2026-12    # -> reports/monthly/2026-12.svg + .md
python scripts/merge_staging.py data/staging/FILE.json --dry-run   # preview a merge
python scripts/merge_staging.py data/staging/FILE.json             # merge into the CSV
python -m unittest discover -s tests                       # run the tests
```

### Applying changes from a cloud session

If a Claude Code cloud session cannot push, it can hand over a commit as a patch file.
Apply it in your local clone, check it and push:

```
git am 0001-<name>.patch
git log -1
git push
```

## Methodology

- **Scope:** layoffs affecting employees working in Poland, in all industries — including
  global job cuts when a headcount or a location in Poland is given.
- **Threshold:** layoffs of roughly **20 jobs** or more; smaller ones only for well-known
  companies or plants.
- **Sources:** national and regional media (e.g. PAP Biznes, Bankier, Business Insider
  Polska, Puls Biznesu, Rzeczpospolita, money.pl), ESPI/EBI current reports of listed
  companies, company announcements.
- **Cadence:** a daily review of news from the last 48 hours; a weekly report on Mondays
  and a monthly report on the 1st of each month.
- **Corroboration:** every headcount is checked against two independent sources where
  possible. Each entry carries a confidence level:
  - `high` — at least two consistent sources,
  - `medium` — one solid source,
  - `low` — unconfirmed or conflicting information (kept in the dataset, but flagged).
- **Verification:** before each weekly report a sample of new entries is independently
  checked against the original sources (column `verified`).
- **Deduplication:** the same company, announcements no more than 30 days apart and the
  same location count as one event — later news updates the existing row.
- **Counting in reports:** entries without a headcount are counted as events but are not
  included in the total number of jobs.

## Data limitations

- This is **not a complete register** of layoffs in Poland — it only covers cases reported
  publicly (media, company disclosures).
- Figures are usually **announcements** (e.g. "up to 300 people", "by 2027"), not completed
  layoffs. The final scale is often smaller.
- Official / Statistics Poland (GUS) data on collective redundancies is not used (it is
  published too infrequently).
- Data collection and initial verification are AI-assisted (Claude Code). Despite the
  quality rules, errors are possible — please report corrections and missing cases in
  [Issues](https://github.com/pw9712/pl-layoffs-tracker/issues), ideally with a source link.

## Data

Main dataset: [`data/layoffs.csv`](data/layoffs.csv) (UTF-8, comma-separated).
One row = one layoff event.

| column | description |
|---|---|
| `id` | `company-slug-YYYY-MM` (month of announcement) |
| `company` | company name |
| `announced_date` | date of announcement / first report (`YYYY-MM-DD`) |
| `jobs_cut` | number of jobs, or empty |
| `jobs_cut_pct` | % of workforce, if given instead of a number |
| `jobs_note` | remarks on the figure, e.g. "by 2027", "max." |
| `locations` | cities/regions in Poland, separated by `;` |
| `voivodeship` | main voivodeship (Polish name, lowercase) or `multiple` |
| `sector` | `manufacturing`, `automotive`, `energy-mining`, `it`, `ssc-bpo`, `finance`, `telecom-media`, `retail`, `logistics-transport`, `public-sector`, `other` |
| `stated_reason` | stated reason (short, paraphrased) |
| `source_urls` | sources, separated by ` \| ` |
| `confidence` | `high` / `medium` / `low` |
| `verified` | `yes` / `no` / `failed` |
| `first_seen` | date the row was added |
| `last_updated` | date of the last change |
| `notes` | conflicts, remarks |

Raw research output (JSON) is stored in [`data/staging/`](data/staging/) so the origin of
every row can be traced.

## Repository structure

```
README.md
data/layoffs.csv           # main dataset
data/staging/              # raw research output (JSON)
reports/weekly/            # weekly infographics (SVG)
reports/monthly/           # monthly infographics (SVG)
scripts/                   # report generator, data merging
tests/                     # script tests
docs/PLAN.md               # project implementation plan
docs/AGENTS.md             # agents, workflows and permissions (diagrams)
```

## How it is built

The project is run with [Claude Code](https://claude.com/claude-code). When backfilling
the dataset, research is done by subagents (one each for industry, office services, and
retail/logistics/other), and an independent agent verifies samples. Infographics are
generated by a Python script (standard library only), not by the model.

## License

- Code (`scripts/`, `tests/`): [MIT](LICENSE).
- Data (`data/`) and reports (`reports/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) —
  free to reuse with attribution ("pl-layoffs-tracker", with a link to this repository).
  Rights to the source articles belong to their publishers; the dataset contains only
  facts and links.
