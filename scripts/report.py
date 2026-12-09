#!/usr/bin/env python3
"""Generate a weekly or monthly SVG infographic from data/layoffs.csv.

Usage:
    python scripts/report.py --period week  --value 2026-W47
    python scripts/report.py --period month --value 2026-11
        [--csv data/layoffs.csv] [--out FILE.svg] [--today YYYY-MM-DD]

Rows are assigned to a period by `announced_date`. Rows without a headcount
(`jobs_cut` empty, e.g. only `jobs_cut_pct` given) count as events but not in the
job total; the report shows them as "+N without a reported figure".

The SVG is self-contained (no external resources, own opaque background; all icons
are drawn inline) and 900 px wide. Company names in it link to the first source
article (works when the SVG is opened directly; GitHub shows README images without
links). Next to the SVG a Markdown page with the same name (.md) is written: the
infographic plus a table of all events with clickable source links.

All report text is in the region language (Polish) and lives in the LABELS_PL
dictionary below - nowhere else.

Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSV = ROOT / "data" / "layoffs.csv"

# --------------------------------------------------------------------------- #
# Region language: every piece of text that appears in the report.
# --------------------------------------------------------------------------- #
LABELS_PL = {
    "kicker_week": "Raport tygodniowy",
    "kicker_month": "Raport miesięczny",
    "title": "Zwolnienia w Polsce",
    "title_week": "tydzień {week}/{year}",
    "title_month": "{month} {year}",
    "subtitle": "{period} · {range} · wg daty ogłoszenia",
    "months": [
        "styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec",
        "sierpień", "wrzesień", "październik", "listopad", "grudzień",
    ],
    "weekdays": ["Pn", "Wt", "Śr", "Cz", "Pt", "Sb", "Nd"],
    "pictogram_unit": "= {unit} {jobs_word}",
    "jobs_word": {"one": "miejsce pracy", "few": "miejsca pracy", "many": "miejsc pracy"},
    "tile_jobs": "miejsc pracy do redukcji",
    "tile_events": "zgłoszonych zwolnień",
    "tile_companies": "firm",
    "no_figure": "+{n} bez podanej liczby",
    "section_top": ("Top 10 firm", "liczba miejsc pracy"),
    "section_sectors": ("Branże", "miejsca pracy (zdarzenia)"),
    "section_voivodeships": ("Województwa", "miejsca pracy (zdarzenia)"),
    "section_timeline": ("Oś czasu", "zgłoszenia dziennie"),
    "no_figure_companies": "Bez podanej liczby: {names}",
    "empty": "Brak zgłoszonych zwolnień w tym okresie.",
    "voivodeship_multiple": "kilka województw",
    "voivodeship_unknown": "nie podano",
    "sector_unknown": "nie podano",
    "footer_source": "Źródło: pl-layoffs-tracker · data/layoffs.csv · licencja CC BY 4.0 · "
                     "tylko przypadki opisane publicznie; liczby to zapowiedzi",
    "footer_stats": "Wygenerowano: {today} · zweryfikowane: {verified} · niska pewność: {low}",
    "share": "{k} z {n} ({pct}%)",
    "share_none": "—",
    "desc": "{title}. Miejsca pracy: {jobs}{no_figure}. Zdarzenia: {events}. Firmy: {companies}.",
    "md_events": "Zdarzenia",
    "md_columns": ["Firma", "Data ogłoszenia", "Miejsca pracy", "Województwo", "Branża",
                   "Pewność", "Źródła"],
    "md_confidence": {"high": "wysoka", "medium": "średnia", "low": "niska"},
    "md_note": "Liczby to zapowiedzi zwolnień, nie zwolnienia już przeprowadzone. "
               "Dane: [data/layoffs.csv](../../data/layoffs.csv), licencja CC BY 4.0.",
    "md_source": "[{i}]({url})",
    "sectors": {
        "manufacturing": "Przemysł",
        "automotive": "Motoryzacja",
        "energy-mining": "Energetyka i górnictwo",
        "it": "IT",
        "ssc-bpo": "Usługi biznesowe (SSC/BPO)",
        "finance": "Finanse",
        "telecom-media": "Telekomunikacja i media",
        "retail": "Handel",
        "logistics-transport": "Logistyka i transport",
        "public-sector": "Sektor publiczny",
        "other": "Inne",
    },
}
LABELS = LABELS_PL

# --------------------------------------------------------------------------- #
# Visual constants
# --------------------------------------------------------------------------- #
WIDTH = 900
MARGIN = 32
INNER = WIDTH - 2 * MARGIN
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
COLORS = {
    "bg": "#ffffff",
    "border": "#d0d7de",
    "tile": "#f6f8fa",
    "text": "#191919",
    "muted": "#5f6670",
    "grid": "#e1e4e8",
    "accent": "#e5484d",       # bars, pictogram, markers
    "accent_soft": "#fde8e8",  # tile icon discs
    "banner": "#3a4250",
    "banner_text": "#ffffff",
    "banner_muted": "#c5ccd6",
    "banner_accent": "#ff9799",
    "chip": "#eaeef4",
    "chip_icon": "#2a3550",
}
TOP_N = 10
MAX_ICONS = 24
PICTO_UNITS = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000]
NBSP = " "

# Icons: SVG fragments drawn in a 24x24 box; "{c}" is the ink, "{b}" the background.
ICONS = {
    "person": '<circle cx="12" cy="5" r="3.4" fill="{c}"/>'
              '<path d="M6.5 23V14a5.5 5.5 0 0 1 11 0v9Z" fill="{c}"/>',
    "people": '<circle cx="8" cy="7" r="3" fill="{c}"/><circle cx="16.5" cy="7" r="3" fill="{c}"/>'
              '<path d="M3 21v-6a5 5 0 0 1 10 0v6ZM11.5 21v-6a5 5 0 0 1 10 0v6Z" fill="{c}"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2" fill="{c}"/>'
                '<rect x="5" y="10" width="14" height="9" rx="1" fill="{b}"/>'
                '<rect x="7" y="2.5" width="2.4" height="5" rx="1" fill="{c}"/>'
                '<rect x="14.6" y="2.5" width="2.4" height="5" rx="1" fill="{c}"/>'
                '<rect x="7" y="12" width="3" height="3" fill="{c}"/>',
    "building": '<path d="M5 22V4l9-2v20Z" fill="{c}"/><path d="M15 22V9h5v13Z" fill="{c}"/>'
                '<path d="M7.5 7h2v2h-2Zm3 0h1.5v2H10.5Zm-3 4h2v2h-2Zm3 0h1.5v2H10.5Zm-3 4h2v2h-2Zm3 '
                '0h1.5v2H10.5Z" fill="{b}"/>',
    "manufacturing": '<path d="M2 22V11l6 3.5V11l6 3.5V4h3V2h3v20Z" fill="{c}"/>'
                     '<path d="M5 17h2v2H5Zm5 0h2v2h-2Zm5 0h2v2h-2Z" fill="{b}"/>',
    "automotive": '<path d="M2.5 17v-4.5L6 7h12l3.5 5.5V17Z" fill="{c}"/>'
                  '<path d="M7 9h10l2 3H5Z" fill="{b}"/>'
                  '<circle cx="7" cy="17.5" r="2.6" fill="{c}" stroke="{b}" stroke-width="1.2"/>'
                  '<circle cx="17" cy="17.5" r="2.6" fill="{c}" stroke="{b}" stroke-width="1.2"/>',
    "energy-mining": '<path d="M13.5 1.5 4 13.5h7L9.5 22.5 20 9.5h-7Z" fill="{c}"/>',
    "it": '<rect x="4" y="4" width="16" height="12" rx="1.5" fill="{c}"/>'
          '<rect x="6" y="6" width="12" height="8" fill="{b}"/>'
          '<path d="M1.5 18h21l-1.5 3H3Z" fill="{c}"/>',
    "ssc-bpo": '<path d="M4 13a8 8 0 0 1 16 0" fill="none" stroke="{c}" stroke-width="2.2"/>'
               '<rect x="2.5" y="12" width="5" height="7" rx="2" fill="{c}"/>'
               '<rect x="16.5" y="12" width="5" height="7" rx="2" fill="{c}"/>'
               '<path d="M19 19c0 2-2 3-6 3" fill="none" stroke="{c}" stroke-width="1.8"/>',
    "finance": '<path d="M2 9 12 3l10 6Z" fill="{c}"/>'
               '<path d="M4 10.5h3v8H4Zm6.5 0h3v8h-3Zm6.5 0h3v8h-3ZM2 19.5h20V22H2Z" fill="{c}"/>',
    "telecom-media": '<circle cx="12" cy="12" r="2.6" fill="{c}"/>'
                     '<path d="M7.8 7.8a6 6 0 0 0 0 8.4M16.2 7.8a6 6 0 0 1 0 8.4M4.6 4.6a10.5 10.5 0 0 0 0 '
                     '14.8M19.4 4.6a10.5 10.5 0 0 1 0 14.8" fill="none" stroke="{c}" stroke-width="2"/>',
    "retail": '<path d="M4 8h16l-1.2 14H5.2Z" fill="{c}"/>'
              '<path d="M8.5 10V6.5a3.5 3.5 0 0 1 7 0V10" fill="none" stroke="{c}" stroke-width="2"/>'
              '<circle cx="8.5" cy="11" r="1" fill="{b}"/><circle cx="15.5" cy="11" r="1" fill="{b}"/>',
    "logistics-transport": '<rect x="1.5" y="6" width="13" height="10" rx="1" fill="{c}"/>'
                           '<path d="M15.5 9H19l3 4v3h-6.5Z" fill="{c}"/>'
                           '<circle cx="6" cy="18" r="2.4" fill="{c}" stroke="{b}" stroke-width="1.2"/>'
                           '<circle cx="18" cy="18" r="2.4" fill="{c}" stroke="{b}" stroke-width="1.2"/>',
    "public-sector": '<path d="M12 2 21 7H3Z" fill="{c}"/>'
                     '<path d="M4.5 8.5h2.5v9H4.5Zm6.25 0h2.5v9h-2.5Zm6.25 0h2.5v9H17ZM2.5 18.5h19V22h-19Z" '
                     'fill="{c}"/>',
    "other": '<rect x="2.5" y="7" width="19" height="14" rx="2" fill="{c}"/>'
             '<path d="M8.5 7V4.5h7V7" fill="none" stroke="{c}" stroke-width="2"/>'
             '<path d="M2.5 12.5h19" stroke="{b}" stroke-width="1.4"/>',
    "pin": '<path d="M12 22s-7-7.2-7-12.5a7 7 0 0 1 14 0C19 14.8 12 22 12 22Z" fill="{c}"/>'
           '<circle cx="12" cy="9.5" r="2.6" fill="{b}"/>',
}


# --------------------------------------------------------------------------- #
# Period handling
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Period:
    kind: str          # "week" | "month"
    value: str         # canonical: YYYY-Www | YYYY-MM
    start: dt.date
    end: dt.date       # inclusive

    def days(self) -> list[dt.date]:
        n = (self.end - self.start).days + 1
        return [self.start + dt.timedelta(days=i) for i in range(n)]

    def contains(self, d: dt.date) -> bool:
        return self.start <= d <= self.end


def parse_period(kind: str, value: str) -> Period:
    value = value.strip()
    if kind == "week":
        m = re.fullmatch(r"(\d{4})-[Ww](\d{1,2})", value)
        if not m:
            raise ValueError(f"week must look like YYYY-Www, got {value!r}")
        year, week = int(m.group(1)), int(m.group(2))
        try:
            start = dt.date.fromisocalendar(year, week, 1)
        except ValueError as exc:
            raise ValueError(f"no ISO week {week} in {year}") from exc
        return Period("week", f"{year}-W{week:02d}", start, start + dt.timedelta(days=6))
    if kind == "month":
        m = re.fullmatch(r"(\d{4})-(\d{1,2})", value)
        if not m or not 1 <= int(m.group(2)) <= 12:
            raise ValueError(f"month must look like YYYY-MM, got {value!r}")
        year, month = int(m.group(1)), int(m.group(2))
        start = dt.date(year, month, 1)
        nxt = dt.date(year + (month == 12), month % 12 + 1, 1)
        return Period("month", f"{year}-{month:02d}", start, nxt - dt.timedelta(days=1))
    raise ValueError(f"period must be 'week' or 'month', got {kind!r}")


def period_name(p: Period) -> str:
    if p.kind == "week":
        year, week, _ = p.start.isocalendar()
        return LABELS["title_week"].format(week=week, year=year)
    return LABELS["title_month"].format(month=LABELS["months"][p.start.month - 1],
                                        year=p.start.year)


def period_title(p: Period) -> str:
    return f"{LABELS['title']} — {period_name(p)}"


def date_range(start: dt.date, end: dt.date) -> str:
    if start.year != end.year:
        return f"{start.day}.{start:%m}.{start.year}–{end.day}.{end:%m}.{end.year}"
    if start.month != end.month:
        return f"{start.day}.{start:%m}–{end.day}.{end:%m}.{end.year}"
    return f"{start.day}–{end.day}.{end:%m}.{end.year}"


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
def load_rows(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def parse_jobs(raw: str | None) -> int | None:
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def safe_url(url: str) -> str | None:
    """Return the URL if it is a plain http(s) link, else None."""
    url = url.strip()
    return url if re.fullmatch(r"https?://[^\s<>\"']+", url) else None


def source_urls(row: dict) -> list[str]:
    raw = (row.get("source_urls") or "").split("|")
    return [u for u in (safe_url(r) for r in raw) if u]


@dataclass
class Stats:
    period: Period
    events: int = 0
    total_jobs: int = 0
    no_figure: int = 0
    companies: int = 0
    top: list[tuple[str, int]] = field(default_factory=list)
    companies_no_figure: list[str] = field(default_factory=list)
    sectors: list[tuple[str, int, int]] = field(default_factory=list)       # label, jobs, events
    voivodeships: list[tuple[str, int, int]] = field(default_factory=list)  # label, jobs, events
    timeline: list[tuple[dt.date, int]] = field(default_factory=list)
    company_sector: dict[str, str] = field(default_factory=dict)  # name -> sector key
    company_urls: dict[str, list[str]] = field(default_factory=dict)  # name -> source URLs
    rows: list[dict] = field(default_factory=list)                # rows in the period
    sector_key: dict[str, str] = field(default_factory=dict)      # sector label -> key
    verified: int = 0
    low: int = 0
    skipped: list[str] = field(default_factory=list)  # ids of rows with bad dates


def _group(acc: dict, key: str, jobs: int | None) -> None:
    j, e = acc.get(key, (0, 0))
    acc[key] = (j + (jobs or 0), e + 1)


def _sorted_groups(acc: dict) -> list[tuple[str, int, int]]:
    return sorted(((k, j, e) for k, (j, e) in acc.items()),
                  key=lambda t: (-t[1], -t[2], t[0]))


def compute_stats(rows: list[dict], period: Period) -> Stats:
    st = Stats(period)
    company_jobs: dict[str, int] = {}
    company_has_figure: dict[str, bool] = {}
    company_name: dict[str, str] = {}
    company_best: dict[str, tuple[int, str]] = {}  # key -> (jobs of largest event, sector)
    company_urls: dict[str, list[str]] = {}
    sectors: dict[str, tuple[int, int]] = {}
    voivs: dict[str, tuple[int, int]] = {}
    per_day: dict[dt.date, int] = {}

    for row in rows:
        try:
            d = dt.date.fromisoformat((row.get("announced_date") or "").strip())
        except ValueError:
            st.skipped.append(row.get("id") or row.get("company") or "?")
            continue
        if not period.contains(d):
            continue
        st.events += 1
        st.rows.append(row)
        jobs = parse_jobs(row.get("jobs_cut"))
        if jobs is None:
            st.no_figure += 1
        else:
            st.total_jobs += jobs

        sector = (row.get("sector") or "").strip()
        name = (row.get("company") or "").strip()
        key = name.casefold()
        company_name.setdefault(key, name)
        company_jobs[key] = company_jobs.get(key, 0) + (jobs or 0)
        company_has_figure[key] = company_has_figure.get(key, False) or jobs is not None
        if key not in company_best or (jobs or 0) > company_best[key][0]:
            company_best[key] = (jobs or 0, sector)
        urls = company_urls.setdefault(key, [])
        urls += [u for u in source_urls(row) if u not in urls]

        label = LABELS["sectors"].get(sector, sector or LABELS["sector_unknown"])
        st.sector_key[label] = sector
        _group(sectors, label, jobs)

        voiv = (row.get("voivodeship") or "").strip()
        if voiv == "multiple":
            voiv = LABELS["voivodeship_multiple"]
        elif not voiv:
            voiv = LABELS["voivodeship_unknown"]
        _group(voivs, voiv, jobs)

        per_day[d] = per_day.get(d, 0) + 1
        st.verified += (row.get("verified") or "").strip() == "yes"
        st.low += (row.get("confidence") or "").strip() == "low"

    st.companies = len(company_name)
    st.company_sector = {company_name[k]: s for k, (_, s) in company_best.items()}
    st.company_urls = {company_name[k]: v for k, v in company_urls.items()}
    with_fig = [(company_name[k], v) for k, v in company_jobs.items() if company_has_figure[k]]
    st.top = sorted(with_fig, key=lambda t: (-t[1], t[0].casefold()))[:TOP_N]
    st.companies_no_figure = sorted((company_name[k] for k, has in company_has_figure.items()
                                     if not has), key=str.casefold)
    st.sectors = _sorted_groups(sectors)
    st.voivodeships = _sorted_groups(voivs)
    st.timeline = [(d, per_day.get(d, 0)) for d in period.days()]
    return st


def pictogram_unit(total: int, max_icons: int = MAX_ICONS) -> int:
    """Smallest 'nice' number of jobs per figure that keeps the row within max_icons."""
    for unit in PICTO_UNITS:
        if math.ceil(total / unit) <= max_icons:
            return unit
    return math.ceil(total / max_icons)


# --------------------------------------------------------------------------- #
# Formatting helpers
# --------------------------------------------------------------------------- #
def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", NBSP)


def jobs_word(n: int) -> str:
    """Polish plural form of 'job' for n."""
    forms = LABELS["jobs_word"]
    if n == 1:
        return forms["one"]
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return forms["few"]
    return forms["many"]


def share(k: int, n: int) -> str:
    if n == 0:
        return LABELS["share_none"]
    return LABELS["share"].format(k=k, n=n, pct=int(100 * k / n + 0.5))  # half up


def text_width(s: str, size: float, bold: bool = False) -> float:
    """Rough width estimate for a proportional sans-serif font."""
    w = 0.0
    for ch in s:
        if ch in "iljtfrI.,:;'|!· ":
            w += 0.30
        elif ch in "mwMW":
            w += 0.85
        elif ch.isupper() or ch.isdigit():
            w += 0.64
        else:
            w += 0.53
    return w * size * (1.06 if bold else 1.0)


def fit(s: str, size: float, max_w: float, bold: bool = False) -> str:
    if text_width(s, size, bold) <= max_w:
        return s
    while s and text_width(s + "…", size, bold) > max_w:
        s = s[:-1]
    return s.rstrip() + "…"


def wrap(s: str, size: float, max_w: float, max_lines: int = 2) -> list[str]:
    words, lines, cur = s.split(" "), [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if text_width(cand, size) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = fit(lines[-1] + " …", size, max_w)
    return lines


def x(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


# --------------------------------------------------------------------------- #
# SVG primitives
# --------------------------------------------------------------------------- #
def svg_text(tx: float, ty: float, s: str, size: float = 14, color: str = "text",
             weight: str = "normal", anchor: str = "start", extra: str = "") -> str:
    w = f' font-weight="{weight}"' if weight != "normal" else ""
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    return (f'<text x="{x(tx)}" y="{x(ty)}" font-size="{x(size)}" '
            f'fill="{COLORS[color]}"{w}{a}{extra}>{escape(s)}</text>')


def icon(name: str, ix: float, iy: float, size: float, color: str, bg: str) -> str:
    frag = ICONS.get(name, ICONS["other"]).replace("{c}", COLORS[color]).replace("{b}", COLORS[bg])
    return f'<g transform="translate({x(ix)} {x(iy)}) scale({x(size / 24)})">{frag}</g>'


def chip(name: str, cx: float, cy: float, size: float = 26) -> str:
    """Icon on a rounded square chip, centred at (cx, cy)."""
    half = size / 2
    pad = size * 0.18
    return (f'<rect x="{x(cx - half)}" y="{x(cy - half)}" width="{x(size)}" height="{x(size)}" '
            f'rx="6" fill="{COLORS["chip"]}"/>'
            + icon(name, cx - half + pad, cy - half + pad, size - 2 * pad, "chip_icon", "chip"))


def hbar(bx: float, by: float, w: float, h: float, tip: str, r: float = 4) -> str:
    """Horizontal bar anchored at the left, rounded data-end on the right."""
    r = min(r, w / 2, h / 2)
    d = (f"M{x(bx)},{x(by)} H{x(bx + w - r)} Q{x(bx + w)},{x(by)} {x(bx + w)},{x(by + r)} "
         f"V{x(by + h - r)} Q{x(bx + w)},{x(by + h)} {x(bx + w - r)},{x(by + h)} "
         f"H{x(bx)} Z")
    return f'<path d="{d}" fill="{COLORS["accent"]}"><title>{escape(tip)}</title></path>'


def vbar(bx: float, base: float, w: float, h: float, tip: str, r: float = 4) -> str:
    """Vertical bar anchored at the baseline, rounded data-end on top."""
    r = min(r, w / 2, h / 2)
    top = base - h
    d = (f"M{x(bx)},{x(base)} V{x(top + r)} Q{x(bx)},{x(top)} {x(bx + r)},{x(top)} "
         f"H{x(bx + w - r)} Q{x(bx + w)},{x(top)} {x(bx + w)},{x(top + r)} "
         f"V{x(base)} Z")
    return f'<path d="{d}" fill="{COLORS["accent"]}"><title>{escape(tip)}</title></path>'


def section_heading(out: list[str], sx: float, y: float, label: tuple[str, str]) -> float:
    title, unit = label
    out.append(f'<rect x="{x(sx)}" y="{x(y + 2)}" width="4" height="18" rx="2" '
               f'fill="{COLORS["accent"]}"/>')
    out.append(svg_text(sx + 12, y + 17, title, 17, "text", "700"))
    out.append(svg_text(sx + 12 + text_width(title, 17, True) + 10, y + 17, unit, 13, "muted"))
    return y + 34


# --------------------------------------------------------------------------- #
# Sections
# --------------------------------------------------------------------------- #
BANNER_H = 196


def draw_banner(out: list[str], st: Stats) -> float:
    p = st.period
    r = 12
    out.append(f'<path d="M0,{BANNER_H} V{r} Q0,0 {r},0 H{WIDTH - r} Q{WIDTH},0 {WIDTH},{r} '
               f'V{BANNER_H} Z" fill="{COLORS["banner"]}"/>')
    out.append(f'<rect x="0" y="{BANNER_H - 4}" width="{WIDTH}" height="4" fill="{COLORS["accent"]}"/>')
    kicker = LABELS["kicker_week" if p.kind == "week" else "kicker_month"].upper()
    out.append(svg_text(MARGIN, 42, kicker, 12, "banner_accent", "700",
                        extra=' letter-spacing="1.5"'))
    out.append(svg_text(MARGIN, 78, fit(LABELS["title"], 32, INNER, True), 32,
                        "banner_text", "800"))
    sub = LABELS["subtitle"].format(period=period_name(p), range=date_range(p.start, p.end))
    out.append(svg_text(MARGIN, 104, sub, 15, "banner_muted"))

    # Pictogram: one figure = `unit` jobs; the last one is clipped to the remainder.
    if st.total_jobs:
        unit = pictogram_unit(st.total_jobs)
        full, rest = divmod(st.total_jobs, unit)
        size, step, top = 30, 25, 126
        for i in range(full + (rest > 0)):
            ix = MARGIN + i * step - 3
            if i < full:
                out.append(icon("person", ix, top, size, "accent", "banner"))
            else:
                out.append(icon("person", ix, top, size, "banner_muted", "banner")
                           .replace(f'fill="{COLORS["banner_muted"]}"',
                                    f'fill="{COLORS["banner_muted"]}" fill-opacity="0.35"'))
                out.append(f'<clipPath id="picto-rest"><rect x="{x(ix)}" y="{top}" '
                           f'width="{x(size * rest / unit)}" height="{size}"/></clipPath>')
                out.append(f'<g clip-path="url(#picto-rest)">'
                           f'{icon("person", ix, top, size, "accent", "banner")}</g>')
        lx = MARGIN + (full + (rest > 0)) * step + 10
        legend = LABELS["pictogram_unit"].format(unit=fmt_int(unit), jobs_word=jobs_word(unit))
        out.append(icon("person", lx, top + 8, 14, "banner_muted", "banner"))
        out.append(svg_text(lx + 16, top + 20, legend, 13, "banner_muted"))
    return BANNER_H + 28


def draw_tiles(out: list[str], st: Stats, y: float) -> float:
    gap, h = 16, 92
    tw = (INNER - 2 * gap) / 3
    tiles = [
        ("people", fmt_int(st.total_jobs), LABELS["tile_jobs"],
         LABELS["no_figure"].format(n=st.no_figure) if st.no_figure else ""),
        ("calendar", fmt_int(st.events), LABELS["tile_events"], ""),
        ("building", fmt_int(st.companies), LABELS["tile_companies"], ""),
    ]
    for i, (ico, num, label, note) in enumerate(tiles):
        tx = MARGIN + i * (tw + gap)
        out.append(f'<rect x="{x(tx)}" y="{x(y)}" width="{x(tw)}" height="{h}" rx="10" '
                   f'fill="{COLORS["tile"]}" stroke="{COLORS["border"]}"/>')
        cy = y + h / 2
        out.append(f'<circle cx="{x(tx + 42)}" cy="{x(cy)}" r="24" fill="{COLORS["accent_soft"]}"/>')
        out.append(icon(ico, tx + 42 - 13, cy - 13, 26, "accent", "accent_soft"))
        out.append(svg_text(tx + 80, y + 46, num, 34, "text", "800"))
        out.append(svg_text(tx + 80, y + 68, fit(label, 14, tw - 92), 14, "muted"))
        if note:
            out.append(svg_text(tx + 80, y + 84, note, 12, "accent", "600"))
    return y + h + 34


def link(content: str, url: str | None, tip: str) -> str:
    if not url:
        return content
    return (f'<a href={quoteattr(url)} target="_blank" rel="noopener">'
            f'<title>{escape(tip)}</title>{content}</a>')


def draw_hbars(out: list[str], items: list[tuple], sx: float, y: float, width: float,
               label_w: float, value_w: float, row_h: float = 32) -> float:
    """items: (label, value for length, value text, tooltip, icon name or None[, url])."""
    bar_x = sx + label_w + 10
    bar_max = width - label_w - 10 - value_w
    vmax = max((it[1] for it in items), default=0)
    for label, v, vtext, tip, ico, *rest in items:
        url = rest[0] if rest else None
        lx, lw = sx, label_w
        if ico:
            out.append(chip(ico, sx + 13, y + 14))
            lx, lw = sx + 34, label_w - 34
        out.append(link(svg_text(lx, y + 19, fit(label, 14, lw), 14), url, url or ""))
        w = bar_max * v / vmax if vmax else 0
        if v > 0:
            w = max(w, 3)
            out.append(hbar(bar_x, y + 5, w, 18, tip))
        out.append(svg_text(bar_x + w + 8, y + 20, vtext, 14, "text", "700"))
        y += row_h
    return y


def draw_top(out: list[str], st: Stats, y: float) -> float:
    y = section_heading(out, MARGIN, y, LABELS["section_top"])
    items = [(name, jobs, fmt_int(jobs), f"{name}: {fmt_int(jobs)}",
              st.company_sector.get(name) or "other", (st.company_urls.get(name) or [None])[0])
             for name, jobs in st.top]
    y = draw_hbars(out, items, MARGIN, y, INNER, 260, 70)
    if st.companies_no_figure:
        txt = LABELS["no_figure_companies"].format(names=", ".join(st.companies_no_figure))
        for line in wrap(txt, 13, INNER):
            out.append(svg_text(MARGIN, y + 14, line, 13, "muted"))
            y += 18
    return y + 24


def draw_groups(out: list[str], st: Stats, y: float) -> float:
    gap = 32
    cw = (INNER - gap) / 2
    end = y
    columns = [
        (LABELS["section_sectors"], st.sectors, lambda lab: st.sector_key.get(lab) or "other"),
        (LABELS["section_voivodeships"], st.voivodeships, lambda lab: "pin"),
    ]
    for i, (title, groups, ico) in enumerate(columns):
        sx = MARGIN + i * (cw + gap)
        yy = section_heading(out, sx, y, title)
        items = [(label, jobs, f"{fmt_int(jobs) if jobs else '—'} ({events})",
                  f"{label}: {fmt_int(jobs)} ({events})", ico(label))
                 for label, jobs, events in groups]
        end = max(end, draw_hbars(out, items, sx, yy, cw, 190, 78))
    return end + 24


def draw_timeline(out: list[str], st: Stats, y: float) -> float:
    week = st.period.kind == "week"
    y = section_heading(out, MARGIN, y, LABELS["section_timeline"])
    chart_h = 90
    base = y + 20 + chart_h
    n = len(st.timeline)
    slot = INNER / n
    bw = max(2.0, min(slot * (0.5 if week else 0.6), 48))
    cmax = max((c for _, c in st.timeline), default=0)
    out.append(f'<line x1="{MARGIN}" y1="{x(base)}" x2="{MARGIN + INNER}" y2="{x(base)}" '
               f'stroke="{COLORS["grid"]}" stroke-width="1"/>')
    for i, (d, c) in enumerate(st.timeline):
        cx = MARGIN + slot * (i + 0.5)
        if c:
            h = chart_h * c / cmax
            out.append(vbar(cx - bw / 2, base, bw, h, f"{d.day}.{d:%m}.{d.year}: {c}"))
            out.append(svg_text(cx, base - h - 6, str(c), 12, "text", "700", "middle"))
        if week:
            out.append(svg_text(cx, base + 18, f"{LABELS['weekdays'][d.weekday()]} {d.day}.{d:%m}",
                                12, "muted", anchor="middle"))
        elif d.day in (1, 5, 10, 15, 20, 25) or i == n - 1:
            out.append(svg_text(cx, base + 18, str(d.day), 12, "muted", anchor="middle"))
    return base + 42


def draw_footer(out: list[str], st: Stats, y: float, today: dt.date) -> float:
    out.append(f'<line x1="{MARGIN}" y1="{x(y)}" x2="{MARGIN + INNER}" y2="{x(y)}" '
               f'stroke="{COLORS["grid"]}" stroke-width="1"/>')
    out.append(svg_text(MARGIN, y + 22, fit(LABELS["footer_source"], 12, INNER), 12, "muted"))
    stats = LABELS["footer_stats"].format(today=today.isoformat(),
                                          verified=share(st.verified, st.events),
                                          low=share(st.low, st.events))
    out.append(svg_text(MARGIN, y + 40, stats, 12, "muted"))
    return y + 40 + MARGIN - 8


# --------------------------------------------------------------------------- #
# Document
# --------------------------------------------------------------------------- #
def render_svg(st: Stats, today: dt.date) -> str:
    title = period_title(st.period)
    body: list[str] = []
    y = draw_banner(body, st)
    y = draw_tiles(body, st, y)
    if st.events:
        y = draw_top(body, st, y)
        y = draw_groups(body, st, y)
        y = draw_timeline(body, st, y)
    else:
        body.append(svg_text(MARGIN, y + 16, LABELS["empty"], 15, "muted"))
        y += 48
    height = round(draw_footer(body, st, y, today))

    desc = LABELS["desc"].format(
        title=title, jobs=fmt_int(st.total_jobs),
        no_figure=f" ({LABELS['no_figure'].format(n=st.no_figure)})" if st.no_figure else "",
        events=st.events, companies=st.companies)
    head = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
        f'viewBox="0 0 {WIDTH} {height}" role="img" aria-labelledby="title desc" '
        f'lang="pl" font-family="{FONT}">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(desc)}</desc>',
        f'<rect x="0" y="0" width="{WIDTH}" height="{height}" rx="12" fill="{COLORS["bg"]}"/>',
    ]
    border = (f'<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="12" '
              f'fill="none" stroke="{COLORS["border"]}"/>')
    return "\n".join(head + body + [border, "</svg>"]) + "\n"


def md_cell(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ").strip()


def render_markdown(st: Stats, svg_name: str) -> str:
    """Companion page: the infographic plus every event with clickable sources."""
    title = period_title(st.period)
    lines = [f"# {title}", "", f"![{title}]({svg_name})", ""]
    if not st.rows:
        return "\n".join(lines + [LABELS["empty"], ""])
    cols = LABELS["md_columns"]
    lines += [f"## {LABELS['md_events']}", "",
              "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    order = sorted(st.rows, key=lambda r: (parse_jobs(r.get("jobs_cut")) is None,
                                           -(parse_jobs(r.get("jobs_cut")) or 0),
                                           r.get("announced_date", ""), r.get("company", "")))
    for r in order:
        jobs = parse_jobs(r.get("jobs_cut"))
        pct = (r.get("jobs_cut_pct") or "").strip()
        jobs_txt = fmt_int(jobs) if jobs is not None else (f"{pct}%" if pct else "—")
        voiv = (r.get("voivodeship") or "").strip()
        voiv = (LABELS["voivodeship_multiple"] if voiv == "multiple"
                else voiv or LABELS["voivodeship_unknown"])
        sector = (r.get("sector") or "").strip()
        conf = (r.get("confidence") or "").strip()
        srcs = " ".join(LABELS["md_source"].format(i=i, url=u)
                        for i, u in enumerate(source_urls(r), 1))
        cells = [r.get("company", ""), r.get("announced_date", ""), jobs_txt, voiv,
                 LABELS["sectors"].get(sector, sector or LABELS["sector_unknown"]),
                 LABELS["md_confidence"].get(conf, conf), srcs or "—"]
        lines.append("| " + " | ".join(md_cell(c) for c in cells) + " |")
    return "\n".join(lines + ["", LABELS["md_note"], ""])


def default_out(p: Period) -> Path:
    sub = "weekly" if p.kind == "week" else "monthly"
    return ROOT / "reports" / sub / f"{p.value}.svg"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--period", required=True, choices=["week", "month"])
    parser.add_argument("--value", required=True, help="YYYY-Www or YYYY-MM")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--out", type=Path, help="output file (default: reports/...)")
    parser.add_argument("--today", help="generation date YYYY-MM-DD (default: today)")
    args = parser.parse_args(argv)

    try:
        period = parse_period(args.period, args.value)
        today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
        rows = load_rows(args.csv)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    st = compute_stats(rows, period)
    for rid in st.skipped:
        print(f"warning: skipped row with invalid announced_date: {rid}", file=sys.stderr)
    out = args.out or default_out(period)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_svg(st, today))
    md = out.with_suffix(".md")
    with open(md, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_markdown(st, out.name))

    print(f"{out} (+ {md.name}): {st.events} events, {st.total_jobs} jobs"
          f" (+{st.no_figure} without a figure), {st.companies} companies")
    return 0


if __name__ == "__main__":
    sys.exit(main())
