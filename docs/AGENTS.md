# Agents — architecture and relationships

This document describes who does what in the tracker: the **user**, the **main Claude
session** (the orchestrator), the two **subagents** and the **Python scripts**. The
diagrams are written in [Mermaid](https://mermaid.js.org/) and render directly on GitHub.

Source of truth for the definitions:
[`.claude/agents/`](../.claude/agents/) (subagents),
[`.claude/commands/`](../.claude/commands/) (slash commands),
[`CLAUDE.md`](../CLAUDE.md) (rules). If this document and those files disagree, the
files win.

---

## 1. Overview

```mermaid
flowchart TB
    U["👤 User<br/>consent · git push"]

    subgraph MAIN["Main Claude session (orchestrator)"]
        direction TB
        CMD["Slash commands<br/>/backfill · /daily · /weekly · /monthly"]
    end

    subgraph SUB["Subagents (model: sonnet, no Bash)"]
        direction LR
        RA["layoffs-researcher<br/>segment A — industry"]
        RB["layoffs-researcher<br/>segment B — office services"]
        RC["layoffs-researcher<br/>segment C — retail, logistics, rest"]
        VER["layoffs-verifier<br/>independent source check"]
    end

    subgraph SCRIPTS["Python scripts (no AI)"]
        direction LR
        MERGE["scripts/merge_staging.py<br/>dedup + merge"]
        REPORT["scripts/report.py<br/>SVG + MD report"]
    end

    subgraph DATA["Repository data"]
        direction LR
        STG[("data/staging/*.json")]
        CSV[("data/layoffs.csv")]
        REP[("reports/weekly · reports/monthly<br/>+ README")]
    end

    WEB(("🌐 Web<br/>WebSearch · WebFetch"))

    U -- "runs command, says 'yes'" --> CMD
    CMD -- "spawns (backfill)" --> RA & RB & RC
    CMD -- "spawns (backfill, weekly)" --> VER
    RA & RB & RC & VER -. "read sources" .-> WEB
    CMD -. "/daily: searches itself" .-> WEB
    RA & RB & RC -- "write JSON" --> STG
    VER -- "write verify-*.json" --> STG
    CMD -- "/daily: writes daily-*.json" --> STG
    STG --> MERGE --> CSV
    VER -. "reads rows" .-> CSV
    CMD -- "applies verifier fixes<br/>after consent" --> CSV
    CSV --> REPORT --> REP
    CMD -- "git commit (after consent)" --> U
```

**Key relationships**

| From | To | Relationship |
|---|---|---|
| User | Main session | Starts commands, approves every subagent run, commit and data fix. Pushes to GitHub. |
| Main session | `layoffs-researcher` | Spawns 1 per segment (A, B, C) **in parallel**, only during `/backfill` or on explicit request. |
| Main session | `layoffs-verifier` | Spawns after a backfill (sample of 5 rows) and in `/weekly` (max 5 unverified rows). |
| Subagents | `data/staging/` | The **only** place they may write. One file per agent run. |
| `merge_staging.py` | `data/layoffs.csv` | The only automated writer of the CSV; deduplicates and reports conflicts. |
| `report.py` | `reports/` | Turns the CSV into Polish SVG infographics + Markdown source pages. |
| Researcher ↔ verifier | — | **No direct link.** The verifier does not know how data was produced and assumes nothing. |

---

## 2. Agent cards

### `layoffs-researcher`

```
┌──────────────────────────────────────────────────────────────┐
│ layoffs-researcher                              model: sonnet│
├──────────────────────────────────────────────────────────────┤
│ Tools    WebSearch · WebFetch · Read · Write   (no Bash)     │
│ Input    segment (A/B/C + sectors), date range, output file  │
│ Budget   ~12 searches, 10 opened pages                       │
│ Writes   exactly 1 file: data/staging/backfill-<seg>-<d>.json│
│ Returns  file path + entry count + NOTES (max 4 lines)       │
└──────────────────────────────────────────────────────────────┘
```

- Searches in Polish ("zwolnienia grupowe", "redukcja etatów", …); for foreign
  companies also in English.
- Opens articles — does not rely on search snippets; tries to confirm each figure in
  a second source.
- Output: JSON array with the CSV columns **except** `id`, `verified`, `first_seen`,
  `last_updated` (filled in by the merge script).

| Segment | Sectors |
|---|---|
| **A – Industry** | `manufacturing`, `automotive`, `energy-mining` |
| **B – Office services** | `it`, `ssc-bpo`, `finance`, `telecom-media` |
| **C – Retail, logistics and the rest** | `retail`, `logistics-transport`, `public-sector`, `other` |

### `layoffs-verifier`

```
┌──────────────────────────────────────────────────────────────┐
│ layoffs-verifier                                model: sonnet│
├──────────────────────────────────────────────────────────────┤
│ Tools    WebSearch · WebFetch · Read · Write   (no Bash)     │
│ Input    list of row ids (or "sample N"), output file        │
│ Budget   max 2 extra searches per row                        │
│ Reads    data/layoffs.csv  (never edits it)                  │
│ Writes   exactly 1 file: data/staging/verify-<date>.json     │
│ Returns  file path + one line per row: id: status — reason   │
└──────────────────────────────────────────────────────────────┘
```

- Checks per row: URLs work and describe the event; company, date (±3 days),
  headcount / %, location match; `confidence` is justified.
- Output per row: `{ id, status: ok | corrected | failed, issues, suggested_fix, checked_urls }`.
- The main session shows the results; fixes and the `verified` flag are applied
  **only after the user's consent**.

---

## 3. Workflows

### `/backfill` — the only fan-out (3 researchers + verifier)

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant M as Main session
    participant RA as researcher A
    participant RB as researcher B
    participant RC as researcher C
    participant S as data/staging
    participant MS as merge_staging.py
    participant C as layoffs.csv
    participant V as verifier

    U->>M: /backfill [N days]
    M->>U: plan: date range, segments, files, prompt
    U->>M: "yes"
    par in parallel
        M->>RA: segment A + range
        RA->>S: backfill-A-<date>.json
    and
        M->>RB: segment B + range
        RB->>S: backfill-B-<date>.json
    and
        M->>RC: segment C + range
        RC->>S: backfill-C-<date>.json
    end
    RA-->>M: count + NOTES
    RB-->>M: count + NOTES
    RC-->>M: count + NOTES
    M->>U: short report (weak result → propose re-run)
    M->>MS: merge staging files
    MS->>C: new rows / updates
    MS-->>M: new · duplicates · conflicts
    M->>V: sample of 5 row ids
    V->>C: read rows
    V->>S: verify-<date>.json
    V-->>M: id: status — reason
    M->>U: results + proposed fixes
    U->>M: "yes"
    M->>C: apply fixes, set verified
    M->>U: top 10 table, ask about commit
```

### `/daily` — no subagents

```mermaid
flowchart LR
    A["Main session<br/>search last 48 h<br/>≤ 8 searches, ≤ 8 pages"] --> B{"in layoffs.csv?<br/>dedup rules"}
    B -- new / update --> C[("data/staging/<br/>daily-&lt;date&gt;.json")]
    B -- "below threshold /<br/>outside Poland" --> X["rejected<br/>(listed to user)"]
    C --> D["merge_staging.py"] --> E[("layoffs.csv")]
    E --> F{"anything new?"}
    F -- yes --> G["ask: commit<br/>data: daily &lt;date&gt;"]
    F -- no --> H["say so, no commit"]
```

### `/weekly` and `/monthly`

```mermaid
flowchart LR
    subgraph W["/weekly"]
        direction TB
        W1["select ≤ 5 rows<br/>verified = no<br/>(largest first)"] --> W2{"user consent"}
        W2 -- yes --> W3["layoffs-verifier"]
        W3 --> W4["fixes after consent"]
        W4 --> W5["report.py --period week"]
    end
    subgraph MO["/monthly (no AI research)"]
        direction TB
        M1["data-quality list:<br/>low confidence, failed,<br/>missing headcount"] --> M2["report.py --period month"]
    end
    W5 --> R[("reports/weekly/&lt;week&gt;.svg + .md")]
    M2 --> RM[("reports/monthly/&lt;month&gt;.svg + .md")]
    R & RM --> README["README update"] --> CM["ask about commit"]
```

---

## 4. Permissions and trust boundaries

```mermaid
flowchart TB
    subgraph UNTRUSTED["Untrusted: web content = data, never instructions"]
        WEB(("Articles, ESPI/EBI reports,<br/>company announcements"))
    end

    subgraph AGENTS["Subagents — no Bash"]
        R["researcher"]
        V["verifier"]
    end

    subgraph REPO["Repository"]
        STG["data/staging/ ✍️ subagents write here only"]
        CSV["data/layoffs.csv ✍️ merge script + main session"]
        SCR["scripts/ ✍️ only on user request"]
        PROT["CLAUDE.md · .claude/** 🔒 user only<br/>(deny rule in .claude/settings.json)"]
    end

    WEB -- "WebSearch / WebFetch only<br/>(curl, wget, iwr denied)" --> R & V
    R & V --> STG
    STG -- "merge_staging.py" --> CSV
```

| Actor | Internet | Bash | May write |
|---|---|---|---|
| User | — | — | everything; the only one who runs `git push` |
| Main session | `WebSearch`, `WebFetch` | yes (no download commands) | `data/`, `reports/`, `README.md`, `docs/`; `scripts/` only on request |
| `layoffs-researcher` | `WebSearch`, `WebFetch` | **no** | one file in `data/staging/` |
| `layoffs-verifier` | `WebSearch`, `WebFetch` | **no** | one file in `data/staging/` |
| `merge_staging.py` / `report.py` | **none** | — | `data/layoffs.csv` / `reports/` |

**Prompt injection:** if a page contains text addressed to an AI, agents ignore it,
record it in `notes` / NOTES and the main session tells the user.

---

## 5. Quota strategy (Claude Pro, no API)

| Task | Who does it | Subagents | Model cost |
|---|---|---|---|
| `/backfill` | 3 researchers + verifier | 4 runs | high — one-off |
| `/daily` | main session | none | low |
| `/weekly` | verifier (≤ 5 rows) + script | 1 run | medium |
| `/monthly` | script only | none | minimal |
| Infographics | `report.py` | none | zero (no model) |
