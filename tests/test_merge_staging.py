"""Tests for scripts/merge_staging.py (run: python -m unittest discover tests)."""

import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import merge_staging as ms  # noqa: E402

TODAY = "2026-12-09"


def record(**overrides):
    rec = {
        "company": "Fabryka Testowa S.A.",
        "announced_date": "2026-11-20",
        "jobs_cut": 150,
        "jobs_cut_pct": None,
        "jobs_note": "by Q1 2027",
        "locations": "Gliwice",
        "voivodeship": "śląskie",
        "sector": "manufacturing",
        "stated_reason": "falling orders",
        "source_urls": ["https://example.com/a"],
        "confidence": "medium",
        "notes": "",
    }
    rec.update(overrides)
    return rec


class MergeTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.csv = self.dir / "layoffs.csv"
        self.n = 0

    def tearDown(self):
        self._tmp.cleanup()

    def staging(self, *records):
        self.n += 1
        path = self.dir / f"staging-{self.n}.json"
        path.write_text(json.dumps(list(records), ensure_ascii=False), encoding="utf-8")
        return path

    def run_merge(self, *paths, today=TODAY, extra=()):
        out = io.StringIO()
        with redirect_stdout(out):
            code = ms.main([*map(str, paths), "--csv", str(self.csv), "--today", today,
                            *extra])
        return code, out.getvalue()

    def rows(self):
        with self.csv.open(encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))


class HelperTests(unittest.TestCase):
    def test_slugify_polish(self):
        self.assertEqual(ms.slugify("Huta Łaziska S.A."), "huta-laziska-s-a")
        self.assertEqual(ms.slugify("Żabka Polska sp. z o.o."), "zabka-polska-sp-z-o-o")

    def test_company_key_strips_legal_form(self):
        self.assertEqual(ms.company_key("Fabryka Testowa S.A."), "fabryka-testowa")
        self.assertEqual(ms.company_key("Fabryka Testowa SA"), "fabryka-testowa")
        self.assertEqual(ms.company_key("Żabka Polska sp. z o.o."), "zabka-polska")
        self.assertEqual(ms.company_key("Siemens AG"), "siemens")


class NewRowTests(MergeTestCase):
    def test_new_row_gets_managed_fields(self):
        code, out = self.run_merge(self.staging(record()))
        self.assertEqual(code, 0)
        [row] = self.rows()
        self.assertEqual(row["id"], "fabryka-testowa-s-a-2026-11")
        self.assertEqual(row["verified"], "no")
        self.assertEqual(row["first_seen"], TODAY)
        self.assertEqual(row["last_updated"], TODAY)
        self.assertEqual(row["jobs_cut"], "150")
        self.assertEqual(row["source_urls"], "https://example.com/a")
        self.assertIn("New:       1", out)

    def test_header_and_utf8(self):
        self.run_merge(self.staging(record(locations=["Łódź", "Zgierz"], voivodeship="łódzkie")))
        text = self.csv.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(",".join(ms.COLUMNS) + "\n"))
        self.assertEqual(self.rows()[0]["locations"], "Łódź;Zgierz")

    def test_id_collision_gets_suffix(self):
        # e.g. two distinct events of one company in the same month, kept apart by
        # the user after a location conflict
        taken = {"fabryka-testowa-s-a-2026-11"}
        rec = ms.normalize_record(record(), "t", ms.Report())
        self.assertEqual(ms.make_id(rec, taken), "fabryka-testowa-s-a-2026-11-2")
        taken.add("fabryka-testowa-s-a-2026-11-2")
        self.assertEqual(ms.make_id(rec, taken), "fabryka-testowa-s-a-2026-11-3")

    def test_more_than_30_days_apart_is_new_event(self):
        self.run_merge(self.staging(record(announced_date="2026-09-01")))
        self.run_merge(self.staging(record(announced_date="2026-11-20")))
        self.assertEqual(len(self.rows()), 2)

    def test_managed_fields_in_staging_are_ignored(self):
        code, out = self.run_merge(self.staging(record(id="x", verified="yes")))
        self.assertEqual(code, 0)
        row = self.rows()[0]
        self.assertEqual(row["verified"], "no")
        self.assertNotEqual(row["id"], "x")
        self.assertIn("ignored managed field", out)


class DedupTests(MergeTestCase):
    def test_duplicate_adds_sources_and_updates_last_updated(self):
        self.run_merge(self.staging(record()), today="2026-11-21")
        code, out = self.run_merge(self.staging(record(
            company="Fabryka Testowa SA", announced_date="2026-11-25",
            source_urls="https://example.com/b", confidence="high",
            jobs_note="", notes="union confirms figure")))
        self.assertEqual(code, 0)
        [row] = self.rows()
        self.assertEqual(row["source_urls"], "https://example.com/a | https://example.com/b")
        self.assertEqual(row["confidence"], "high")
        self.assertEqual(row["announced_date"], "2026-11-20")  # earliest kept
        self.assertEqual(row["jobs_note"], "by Q1 2027")       # not overwritten
        self.assertEqual(row["notes"], "union confirms figure")
        self.assertEqual(row["first_seen"], "2026-11-21")
        self.assertEqual(row["last_updated"], TODAY)
        self.assertIn("Updated:   1", out)

    def test_earlier_report_moves_announced_date_back(self):
        self.run_merge(self.staging(record(announced_date="2026-11-20")))
        self.run_merge(self.staging(record(announced_date="2026-11-10",
                                           source_urls="https://example.com/b")))
        self.assertEqual(self.rows()[0]["announced_date"], "2026-11-10")

    def test_fills_empty_figure(self):
        self.run_merge(self.staging(record(jobs_cut=None)))
        self.run_merge(self.staging(record(jobs_cut=200, source_urls="https://example.com/b")))
        self.assertEqual(self.rows()[0]["jobs_cut"], "200")

    def test_rerun_is_idempotent(self):
        path = self.staging(record())
        self.run_merge(path, today="2026-12-01")
        before = self.csv.read_bytes()
        code, out = self.run_merge(path)
        self.assertEqual(code, 0)
        self.assertEqual(self.csv.read_bytes(), before)
        self.assertIn("Unchanged: 1", out)
        self.assertIn("Nothing to write", out)

    def test_duplicates_across_files_in_one_run(self):
        a = self.staging(record())
        b = self.staging(record(source_urls=["https://example.com/b"]))
        code, out = self.run_merge(a, b)
        self.assertEqual(code, 0)
        [row] = self.rows()
        self.assertEqual(row["source_urls"], "https://example.com/a | https://example.com/b")

    def test_missing_location_on_one_side_counts_as_same(self):
        self.run_merge(self.staging(record()))
        self.run_merge(self.staging(record(locations="", source_urls="https://example.com/b")))
        self.assertEqual(len(self.rows()), 1)

    def test_url_trailing_slash_is_not_duplicated(self):
        self.run_merge(self.staging(record()))
        self.run_merge(self.staging(record(source_urls="https://example.com/a/")))
        self.assertEqual(self.rows()[0]["source_urls"], "https://example.com/a")


class ConflictTests(MergeTestCase):
    def test_different_figure_is_conflict_and_not_applied(self):
        self.run_merge(self.staging(record()))
        before = self.csv.read_bytes()
        code, out = self.run_merge(self.staging(record(
            jobs_cut=300, source_urls="https://example.com/b")))
        self.assertEqual(code, 2)
        self.assertEqual(self.csv.read_bytes(), before)
        self.assertIn("Conflicts: 1", out)
        self.assertIn("jobs_cut: CSV='150' vs staging='300'", out)

    def test_different_location_within_window_is_conflict(self):
        self.run_merge(self.staging(record()))
        code, out = self.run_merge(self.staging(record(
            locations="Poznań", voivodeship="wielkopolskie",
            source_urls="https://example.com/b")))
        self.assertEqual(code, 2)
        self.assertEqual(len(self.rows()), 1)
        self.assertIn("different location", out)

    def test_several_matching_rows_is_conflict(self):
        # two rows 40 days apart, then a record in between matches both
        self.run_merge(self.staging(record(announced_date="2026-10-01"),
                                    record(announced_date="2026-11-10",
                                           source_urls="https://example.com/c")))
        self.assertEqual(len(self.rows()), 2)
        code, out = self.run_merge(self.staging(record(
            announced_date="2026-10-20", source_urls="https://example.com/d")))
        self.assertEqual(code, 2)
        self.assertIn("matches several rows", out)


class ValidationTests(MergeTestCase):
    def test_invalid_records_are_skipped(self):
        bad = [
            record(company=""),
            record(announced_date="20.11.2026"),
            record(jobs_cut="około 100"),
            record(sector="mining"),
            record(voivodeship="Silesia"),
            record(confidence="sure"),
            record(source_urls=[]),
            record(source_urls="example.com/x"),
            record(jobs_cut_pct=150),
        ]
        code, out = self.run_merge(self.staging(*bad))
        self.assertEqual(code, 2)
        self.assertIn(f"Invalid:   {len(bad)}", out)
        self.assertFalse(self.csv.exists())

    def test_percentage_normalised(self):
        self.run_merge(self.staging(record(jobs_cut=None, jobs_cut_pct="10%")))
        self.assertEqual(self.rows()[0]["jobs_cut_pct"], "10")

    def test_dry_run_writes_nothing(self):
        code, out = self.run_merge(self.staging(record()), extra=["--dry-run"])
        self.assertEqual(code, 0)
        self.assertFalse(self.csv.exists())
        self.assertIn("Dry run", out)

    def test_non_array_file_is_fatal(self):
        path = self.dir / "bad.json"
        path.write_text('{"company": "x"}', encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.run_merge(path)


if __name__ == "__main__":
    unittest.main()
