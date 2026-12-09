#!/usr/bin/env python3
"""Merge staging JSON files (researcher / daily output) into data/layoffs.csv.

Usage:
    python scripts/merge_staging.py data/staging/FILE.json [FILE.json ...]
        [--csv data/layoffs.csv] [--today YYYY-MM-DD] [--dry-run]

Each staging file is a JSON array of objects whose keys are the CSV columns from
CLAUDE.md, without `id`, `verified`, `first_seen` and `last_updated` (this script
fills them in). `source_urls` may be a list or a " | "-separated string.

Deduplication (CLAUDE.md): same company + announcements <= 30 days apart + same
location/plant = the same event -> the existing row is updated (sources added, empty
fields filled in, `last_updated` set). Nothing is resolved automatically:
  * a record matching the same company within 30 days but with different locations,
  * a record matching more than one existing row,
  * a record whose figures/date/sector/voivodeship disagree with the matched row,
is reported as a CONFLICT and not applied. Invalid records are reported and skipped.

Exit code: 0 = clean merge, 2 = merge done but conflicts/invalid records were
listed, 1 = fatal error (unreadable file, bad arguments).

Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import tempfile
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

COLUMNS = [
    "id", "company", "announced_date", "jobs_cut", "jobs_cut_pct", "jobs_note",
    "locations", "voivodeship", "sector", "stated_reason", "source_urls",
    "confidence", "verified", "first_seen", "last_updated", "notes",
]
MANAGED_FIELDS = {"id", "verified", "first_seen", "last_updated"}
INPUT_FIELDS = [c for c in COLUMNS if c not in MANAGED_FIELDS]

SECTORS = {
    "manufacturing", "automotive", "energy-mining", "it", "ssc-bpo", "finance",
    "telecom-media", "retail", "logistics-transport", "public-sector", "other",
}
VOIVODESHIPS = {
    "dolnośląskie", "kujawsko-pomorskie", "lubelskie", "lubuskie", "łódzkie",
    "małopolskie", "mazowieckie", "opolskie", "podkarpackie", "podlaskie",
    "pomorskie", "śląskie", "świętokrzyskie", "warmińsko-mazurskie",
    "wielkopolskie", "zachodniopomorskie", "multiple",
}
CONFIDENCE_RANK = {"low": 0, "medium": 1, "high": 2}
DEDUP_WINDOW_DAYS = 30
URL_SEP = " | "
LIST_SEP = ";"

# Fields where a disagreement between the row and the new record is a conflict.
STRICT_FIELDS = ["jobs_cut", "jobs_cut_pct", "sector", "voivodeship"]
# Fields that are only filled in when the existing value is empty.
FILL_FIELDS = ["jobs_note", "stated_reason"]

# Legal-form tokens ignored when comparing company names.
LEGAL_SUFFIXES = {
    "sa", "s-a", "spolka-akcyjna", "sp-z-o-o", "spolka-z-ograniczona-odpowiedzialnoscia",
    "sp-k", "sp-j", "ag", "gmbh", "se", "plc", "inc", "ltd", "llc", "nv", "bv", "ab", "as",
}

_TRANSLIT = str.maketrans({"ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "ß": "ss"})


# --------------------------------------------------------------------------- helpers

def slugify(text: str) -> str:
    """ASCII slug: 'Huta Łaziska S.A.' -> 'huta-laziska-s-a'."""
    text = unicodedata.normalize("NFKD", text.translate(_TRANSLIT))
    text = text.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def company_key(name: str) -> str:
    """Name used for matching: slug without trailing legal-form tokens."""
    slug = slugify(name)
    changed = True
    while changed and slug:
        changed = False
        for suffix in sorted(LEGAL_SUFFIXES, key=len, reverse=True):
            if slug == suffix:
                break
            if slug.endswith("-" + suffix):
                slug = slug[: -len(suffix) - 1]
                changed = True
                break
    return slug


def split_list(value: str, sep: str) -> list[str]:
    return [p.strip() for p in value.split(sep) if p.strip()]


def location_keys(value: str) -> set[str]:
    return {p.casefold() for p in split_list(value, LIST_SEP)}


def union_list(existing: str, new: str, sep: str, key=lambda s: s) -> str:
    items = split_list(existing, sep.strip() or sep)
    seen = {key(i) for i in items}
    for item in split_list(new, sep.strip() or sep):
        if key(item) not in seen:
            items.append(item)
            seen.add(key(item))
    return sep.join(items)


def url_key(url: str) -> str:
    return url.strip().rstrip("/")


def parse_date(value: str) -> dt.date:
    return dt.date.fromisoformat(value)


def format_number(value) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


# --------------------------------------------------------------------------- records

@dataclass
class Report:
    new: list[str] = field(default_factory=list)
    updated: list[tuple[str, list[str]]] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    invalid: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def normalize_record(raw: dict, where: str, report: Report) -> dict | None:
    """Validate one staging object and turn it into a dict of CSV strings."""
    if not isinstance(raw, dict):
        report.invalid.append(f"{where}: not a JSON object")
        return None

    ignored = sorted(k for k in raw if k in MANAGED_FIELDS)
    unknown = sorted(k for k in raw if k not in COLUMNS)
    if ignored:
        report.warnings.append(f"{where}: ignored managed field(s) {', '.join(ignored)}")
    if unknown:
        report.warnings.append(f"{where}: ignored unknown field(s) {', '.join(unknown)}")

    rec: dict[str, str] = {}
    for col in INPUT_FIELDS:
        value = raw.get(col)
        if value is None:
            rec[col] = ""
        elif col == "source_urls" and isinstance(value, list):
            rec[col] = URL_SEP.join(str(u).strip() for u in value if str(u).strip())
        elif col == "locations" and isinstance(value, list):
            rec[col] = LIST_SEP.join(str(u).strip() for u in value if str(u).strip())
        elif isinstance(value, bool):
            rec[col] = str(value)  # caught by validation below where it matters
        elif isinstance(value, (int, float)):
            rec[col] = format_number(value)
        else:
            rec[col] = " ".join(str(value).split())  # collapse whitespace/newlines
    # canonical separators
    rec["source_urls"] = URL_SEP.join(split_list(rec["source_urls"], "|"))
    rec["locations"] = LIST_SEP.join(split_list(rec["locations"], LIST_SEP))
    rec["voivodeship"] = rec["voivodeship"].lower()
    rec["sector"] = rec["sector"].lower()
    rec["confidence"] = rec["confidence"].lower()

    errors = []
    label = rec["company"] or "?"
    if not rec["company"] or not slugify(rec["company"]):
        errors.append("missing company")
    try:
        parse_date(rec["announced_date"])
    except ValueError:
        errors.append(f"bad announced_date {rec['announced_date']!r}")
    if rec["jobs_cut"] and not re.fullmatch(r"\d+", rec["jobs_cut"]):
        errors.append(f"jobs_cut is not a non-negative integer: {rec['jobs_cut']!r}")
    if rec["jobs_cut_pct"]:
        try:
            pct = float(rec["jobs_cut_pct"].rstrip("%"))
            if not 0 < pct <= 100:
                raise ValueError
            rec["jobs_cut_pct"] = format_number(pct)
        except ValueError:
            errors.append(f"bad jobs_cut_pct {rec['jobs_cut_pct']!r}")
    if rec["sector"] not in SECTORS:
        errors.append(f"unknown sector {rec['sector']!r}")
    if rec["voivodeship"] and rec["voivodeship"] not in VOIVODESHIPS:
        errors.append(f"unknown voivodeship {rec['voivodeship']!r}")
    if rec["confidence"] not in CONFIDENCE_RANK:
        errors.append(f"bad confidence {rec['confidence']!r}")
    if not rec["source_urls"]:
        errors.append("no source_urls")
    for url in split_list(rec["source_urls"], "|"):
        if not re.match(r"https?://", url):
            errors.append(f"not an http(s) URL: {url!r}")

    if errors:
        report.invalid.append(f"{where} ({label}): " + "; ".join(errors))
        return None
    return rec


def load_staging(path: Path, report: Report) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"error: cannot read {path}: {exc}")
    if not isinstance(data, list):
        raise SystemExit(f"error: {path} must contain a JSON array")
    records = []
    for i, raw in enumerate(data):
        rec = normalize_record(raw, f"{path.name}[{i}]", report)
        if rec is not None:
            records.append(rec)
    return records


# --------------------------------------------------------------------------- CSV

def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise SystemExit(f"error: unexpected header in {path}: {reader.fieldnames}")
        return [dict(row) for row in reader]


def write_csv(path: Path, rows: list[dict]) -> None:
    rows = sorted(rows, key=lambda r: (r["announced_date"], r["id"]))
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


# --------------------------------------------------------------------------- merge

def make_id(rec: dict, taken: set[str]) -> str:
    base = f"{slugify(rec['company'])}-{rec['announced_date'][:7]}"
    candidate, n = base, 2
    while candidate in taken:
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def find_candidates(rec: dict, rows: list[dict]) -> list[dict]:
    key = company_key(rec["company"])
    date = parse_date(rec["announced_date"])
    out = []
    for row in rows:
        if company_key(row["company"]) != key:
            continue
        try:
            row_date = parse_date(row["announced_date"])
        except ValueError:
            continue
        if abs((row_date - date).days) <= DEDUP_WINDOW_DAYS:
            out.append(row)
    return out


def same_location(a: dict, b: dict) -> bool:
    """Overlapping locations, or one side has no location to compare."""
    la, lb = location_keys(a["locations"]), location_keys(b["locations"])
    return not la or not lb or bool(la & lb)


def describe(rec: dict) -> str:
    jobs = rec["jobs_cut"] or (rec["jobs_cut_pct"] + "%" if rec["jobs_cut_pct"] else "?")
    return (f"{rec['company']} | {rec['announced_date']} | jobs {jobs} | "
            f"{rec['locations'] or '-'} | {rec['source_urls']}")


def merge_into(row: dict, rec: dict, today: str) -> tuple[list[str], list[str]]:
    """Return (changes, conflicts). Mutates `row` only if there are no conflicts."""
    conflicts = []
    for col in STRICT_FIELDS:
        old, new = row[col], rec[col]
        if not old or not new or old == new:
            continue
        conflicts.append(f"{col}: CSV={old!r} vs staging={new!r}")
    if conflicts:
        return [], conflicts

    updated = dict(row)
    for col in STRICT_FIELDS + FILL_FIELDS:
        if not updated[col] and rec[col]:
            updated[col] = rec[col]
    if rec["announced_date"] < updated["announced_date"]:
        updated["announced_date"] = rec["announced_date"]  # first report of the event
    updated["locations"] = union_list(updated["locations"], rec["locations"], LIST_SEP,
                                      key=str.casefold)
    updated["source_urls"] = union_list(updated["source_urls"], rec["source_urls"], URL_SEP,
                                        key=url_key)
    if CONFIDENCE_RANK[rec["confidence"]] > CONFIDENCE_RANK.get(updated["confidence"], -1):
        updated["confidence"] = rec["confidence"]
    if rec["notes"] and rec["notes"] not in updated["notes"]:
        updated["notes"] = "; ".join(p for p in (updated["notes"], rec["notes"]) if p)

    changes = [col for col in COLUMNS if updated[col] != row[col]]
    if changes:
        updated["last_updated"] = today
        row.update(updated)
    return changes, []


def merge(rows: list[dict], records: list[dict], today: str, report: Report) -> list[dict]:
    """Merge validated staging records into `rows` (in place) and return it."""
    taken = {r["id"] for r in rows}
    for rec in records:
        candidates = find_candidates(rec, rows)
        matches = [r for r in candidates if same_location(r, rec)]

        if len(matches) > 1:
            ids = ", ".join(r["id"] for r in matches)
            report.conflicts.append(f"{describe(rec)}\n    matches several rows: {ids}")
            continue
        if not matches and candidates:
            ids = ", ".join(f"{r['id']} ({r['locations'] or '-'})" for r in candidates)
            report.conflicts.append(
                f"{describe(rec)}\n    same company within {DEDUP_WINDOW_DAYS} days but "
                f"different location: {ids} -> same event or a new one?")
            continue
        if matches:
            row = matches[0]
            changes, conflicts = merge_into(row, rec, today)
            if conflicts:
                report.conflicts.append(
                    f"{describe(rec)}\n    vs row {row['id']}: " + "; ".join(conflicts))
            elif changes:
                report.updated.append((row["id"], changes))
            else:
                report.unchanged.append(row["id"])
            continue

        new_row = {col: rec.get(col, "") for col in COLUMNS}
        new_row["id"] = make_id(rec, taken)
        new_row["verified"] = "no"
        new_row["first_seen"] = today
        new_row["last_updated"] = today
        taken.add(new_row["id"])
        rows.append(new_row)
        report.new.append(new_row["id"])
    return rows


# --------------------------------------------------------------------------- CLI

def print_summary(report: Report, out=None) -> None:
    out = out or sys.stdout

    def p(text=""):
        print(text, file=out)

    p(f"New:       {len(report.new)}")
    for rid in report.new:
        p(f"  + {rid}")
    p(f"Updated:   {len(report.updated)}")
    for rid, cols in report.updated:
        p(f"  ~ {rid} ({', '.join(cols)})")
    p(f"Unchanged: {len(report.unchanged)} (already in the dataset)")
    p(f"Conflicts: {len(report.conflicts)} (not applied, need a decision)")
    for c in report.conflicts:
        p(f"  ! {c}")
    p(f"Invalid:   {len(report.invalid)} (skipped)")
    for c in report.invalid:
        p(f"  x {c}")
    if report.warnings:
        p(f"Warnings:  {len(report.warnings)}")
        for w in report.warnings:
            p(f"  - {w}")


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("files", nargs="+", type=Path, help="staging JSON files")
    parser.add_argument("--csv", type=Path, default=root / "data" / "layoffs.csv")
    parser.add_argument("--today", help="date for first_seen/last_updated (YYYY-MM-DD)")
    parser.add_argument("--dry-run", action="store_true", help="do not write the CSV")
    args = parser.parse_args(argv)

    try:
        today = (parse_date(args.today) if args.today else dt.date.today()).isoformat()
    except ValueError:
        parser.error(f"bad --today {args.today!r}")

    report = Report()
    records = []
    for path in args.files:
        records.extend(load_staging(path, report))
    rows = merge(read_csv(args.csv), records, today, report)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print_summary(report)
    if args.dry_run:
        print("Dry run: CSV not written.")
    elif report.new or report.updated:
        write_csv(args.csv, rows)
        print(f"Written: {args.csv}")
    else:
        print("Nothing to write.")
    return 2 if report.conflicts or report.invalid else 0


if __name__ == "__main__":
    sys.exit(main())
