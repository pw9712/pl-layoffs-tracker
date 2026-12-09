"""Tests for scripts/report.py (run: python -m unittest discover tests)."""

import csv
import datetime as dt
import io
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import report as rp  # noqa: E402

TODAY = dt.date(2026, 12, 9)
SVG_NS = "{http://www.w3.org/2000/svg}"


def row(**overrides):
    r = {
        "id": "x", "company": "Fabryka A", "announced_date": "2026-11-18",
        "jobs_cut": "100", "jobs_cut_pct": "", "jobs_note": "", "locations": "Gliwice",
        "voivodeship": "śląskie", "sector": "manufacturing", "stated_reason": "",
        "source_urls": "https://example.com/a", "confidence": "medium", "verified": "no",
        "first_seen": "2026-12-09", "last_updated": "2026-12-09", "notes": "",
    }
    r.update(overrides)
    return r


SAMPLE = [
    row(company="Fabryka A", jobs_cut="100", verified="yes"),
    row(company="Bank B", jobs_cut="400", sector="finance", voivodeship="multiple",
        announced_date="2026-11-20", confidence="high", verified="yes"),
    row(company="Fabryka A", jobs_cut="50", announced_date="2026-11-19", locations="Zabrze"),
    row(company="Firma C", jobs_cut="", jobs_cut_pct="10", voivodeship="",
        sector="it", confidence="low"),
    row(company="Firma D", announced_date="2026-10-31", jobs_cut="999"),  # outside
    row(company="Firma E", announced_date="2026-12-01", jobs_cut="999"),  # outside
]


def texts(svg: str) -> list[str]:
    root = ET.fromstring(svg.encode("utf-8"))
    return ["".join(t.itertext()) for t in root.iter(f"{SVG_NS}text")]


class PeriodTest(unittest.TestCase):
    def test_week(self):
        p = rp.parse_period("week", "2026-W47")
        self.assertEqual((p.start, p.end), (dt.date(2026, 11, 16), dt.date(2026, 11, 22)))
        self.assertEqual(p.value, "2026-W47")

    def test_week_normalised_and_year_boundary(self):
        p = rp.parse_period("week", "2026-w53")
        self.assertEqual(p.value, "2026-W53")
        self.assertEqual((p.start, p.end), (dt.date(2026, 12, 28), dt.date(2027, 1, 3)))
        self.assertEqual(rp.date_range(p.start, p.end), "28.12.2026–3.01.2027")

    def test_invalid_week(self):
        with self.assertRaises(ValueError):
            rp.parse_period("week", "2027-W53")  # 2027 has 52 ISO weeks
        with self.assertRaises(ValueError):
            rp.parse_period("week", "2026-47")

    def test_month(self):
        p = rp.parse_period("month", "2026-02")
        self.assertEqual((p.start, p.end), (dt.date(2026, 2, 1), dt.date(2026, 2, 28)))
        p = rp.parse_period("month", "2026-12")
        self.assertEqual(p.end, dt.date(2026, 12, 31))
        self.assertEqual(len(p.days()), 31)

    def test_invalid_month(self):
        for bad in ("2026-13", "2026-00", "2026/11", "nov"):
            with self.assertRaises(ValueError):
                rp.parse_period("month", bad)

    def test_titles_in_polish(self):
        self.assertIn("listopad 2026", rp.period_title(rp.parse_period("month", "2026-11")))
        self.assertIn("tydzień 47/2026", rp.period_title(rp.parse_period("week", "2026-W47")))
        self.assertEqual(rp.date_range(dt.date(2026, 11, 1), dt.date(2026, 11, 30)),
                         "1–30.11.2026")
        self.assertEqual(rp.date_range(dt.date(2026, 11, 30), dt.date(2026, 12, 6)),
                         "30.11–6.12.2026")


class StatsTest(unittest.TestCase):
    def setUp(self):
        self.st = rp.compute_stats(SAMPLE, rp.parse_period("month", "2026-11"))

    def test_totals(self):
        self.assertEqual(self.st.events, 4)
        self.assertEqual(self.st.total_jobs, 550)
        self.assertEqual(self.st.no_figure, 1)
        self.assertEqual(self.st.companies, 3)

    def test_top_aggregates_per_company(self):
        self.assertEqual(self.st.top, [("Bank B", 400), ("Fabryka A", 150)])
        self.assertEqual(self.st.companies_no_figure, ["Firma C"])

    def test_top_is_capped(self):
        rows = [row(company=f"F{i:02d}", jobs_cut=str(i + 1)) for i in range(15)]
        st = rp.compute_stats(rows, rp.parse_period("month", "2026-11"))
        self.assertEqual(len(st.top), rp.TOP_N)
        self.assertEqual(st.top[0], ("F14", 15))

    def test_groups_use_polish_labels(self):
        self.assertEqual(self.st.sectors[0], ("Finanse", 400, 1))
        self.assertIn(("Przemysł", 150, 2), self.st.sectors)
        self.assertIn(("IT", 0, 1), self.st.sectors)
        labels = [v[0] for v in self.st.voivodeships]
        self.assertIn("kilka województw", labels)
        self.assertIn("nie podano", labels)
        self.assertIn(("śląskie", 150, 2), self.st.voivodeships)

    def test_shares(self):
        self.assertEqual(self.st.verified, 2)
        self.assertEqual(self.st.low, 1)
        self.assertEqual(rp.share(2, 4), "2 z 4 (50%)")
        self.assertEqual(rp.share(0, 0), "—")
        self.assertEqual(rp.share(5, 8), "5 z 8 (63%)")  # half up, not banker's rounding

    def test_timeline(self):
        self.assertEqual(len(self.st.timeline), 30)
        per_day = dict(self.st.timeline)
        self.assertEqual(per_day[dt.date(2026, 11, 18)], 2)
        self.assertEqual(sum(per_day.values()), 4)

    def test_bad_date_is_skipped(self):
        st = rp.compute_stats([row(announced_date="2026-11"), row()],
                              rp.parse_period("month", "2026-11"))
        self.assertEqual(st.events, 1)
        self.assertEqual(st.skipped, ["x"])


class RenderTest(unittest.TestCase):
    def render(self, rows=SAMPLE, kind="month", value="2026-11"):
        return rp.render_svg(rp.compute_stats(rows, rp.parse_period(kind, value)), TODAY)

    def test_well_formed_and_sized(self):
        svg = self.render()
        root = ET.fromstring(svg.encode("utf-8"))
        self.assertEqual(root.get("width"), "900")
        self.assertGreater(int(root.get("height")), 400)
        self.assertEqual(root.find(f"{SVG_NS}title").text, "Zwolnienia w Polsce — listopad 2026")

    def test_self_contained_with_background(self):
        svg = self.render()
        self.assertNotIn("<image", svg)
        self.assertNotIn("xlink", svg)
        hrefs = re.findall(r'href="([^"]*)"', svg)
        self.assertTrue(hrefs)  # company links
        self.assertTrue(all(h.startswith("https://") for h in hrefs))
        self.assertEqual(svg.count("href="), len(re.findall(r"<a href=", svg)))  # only on <a>
        self.assertNotIn("@import", svg)
        self.assertIsNone(re.search(r"url\((?!#)", svg))  # only in-document references
        self.assertIn(f'fill="{rp.COLORS["bg"]}"', svg)

    def test_icons_and_banner(self):
        svg = self.render()
        self.assertIn(f'fill="{rp.COLORS["banner"]}"', svg)
        self.assertIn("RAPORT MIESIĘCZNY", texts(svg))
        self.assertIn("= 25 miejsc pracy", texts(svg))  # 550 jobs -> 22 figures of 25
        self.assertNotIn('id="picto-rest"', svg)  # 550 is a multiple of 25
        partial = self.render([row(jobs_cut="1566")])  # 15 figures of 100 + a partial one
        self.assertIn('id="picto-rest"', partial)
        self.assertIn("= 100 miejsc pracy", texts(partial))
        self.assertIn(f'fill="{rp.COLORS["chip"]}"', svg)  # sector icon chips

    def test_content(self):
        t = texts(self.render())
        self.assertIn("550", t)
        self.assertIn("+1 bez podanej liczby", t)
        self.assertIn("Bez podanej liczby: Firma C", t)
        self.assertIn("Bank B", t)
        self.assertTrue(any("zweryfikowane: 2 z 4 (50%)" in s for s in t))
        self.assertTrue(any("niska pewność: 1 z 4 (25%)" in s for s in t))
        self.assertTrue(any("2026-12-09" in s for s in t))

    def test_escaping(self):
        rows = [row(company="Smith & <Sons> \"Ltd\"")]
        svg = self.render(rows)
        ET.fromstring(svg.encode("utf-8"))  # must still parse
        self.assertIn("Smith & <Sons> \"Ltd\"", texts(svg))

    def test_long_name_truncated(self):
        long = "Bardzo Długa Nazwa Spółki Produkcyjnej Sp. z o.o. Oddział w Polsce"
        t = texts(self.render([row(company=long)]))
        self.assertNotIn(long, t)
        self.assertTrue(any(s.startswith("Bardzo Długa") and s.endswith("…") for s in t))

    def test_week_axis_labels(self):
        t = texts(self.render(kind="week", value="2026-W47"))
        self.assertIn("Pn 16.11", t)
        self.assertIn("Nd 22.11", t)

    def test_empty_period(self):
        t = texts(self.render(kind="week", value="2026-W50"))
        self.assertIn("Brak zgłoszonych zwolnień w tym okresie.", t)
        self.assertTrue(any("zweryfikowane: —" in s for s in t))


class LinksTest(unittest.TestCase):
    def test_safe_url(self):
        self.assertEqual(rp.safe_url(" https://a.pl/x?y=1&z=2 "), "https://a.pl/x?y=1&z=2")
        for bad in ("javascript:alert(1)", "ftp://a.pl", "https://a.pl/\"onload=x", ""):
            self.assertIsNone(rp.safe_url(bad))

    def test_company_link_in_svg(self):
        rows = [row(company="Firma X", source_urls="https://a.pl/1?a=1&b=2 | https://b.pl/2"),
                row(company="Firma Y", source_urls="javascript:alert(1)")]
        svg = rp.render_svg(rp.compute_stats(rows, rp.parse_period("month", "2026-11")), TODAY)
        root = ET.fromstring(svg.encode("utf-8"))
        links = root.findall(f".//{SVG_NS}a")
        self.assertEqual([a.get("href") for a in links], ["https://a.pl/1?a=1&b=2"])
        self.assertEqual("".join(links[0].find(f"{SVG_NS}text").itertext()), "Firma X")

    def test_urls_merged_per_company(self):
        rows = [row(source_urls="https://a.pl/1"),
                row(source_urls="https://a.pl/1 | https://b.pl/2", announced_date="2026-11-20")]
        st = rp.compute_stats(rows, rp.parse_period("month", "2026-11"))
        self.assertEqual(st.company_urls["Fabryka A"], ["https://a.pl/1", "https://b.pl/2"])

    def test_markdown(self):
        st = rp.compute_stats(SAMPLE, rp.parse_period("month", "2026-11"))
        md = rp.render_markdown(st, "2026-11.svg")
        lines = md.splitlines()
        self.assertEqual(lines[0], "# Zwolnienia w Polsce — listopad 2026")
        self.assertIn("![Zwolnienia w Polsce — listopad 2026](2026-11.svg)", lines)
        rows = [ln for ln in lines if ln.startswith("| ") and "---" not in ln][1:]
        self.assertEqual(len(rows), 4)
        self.assertTrue(rows[0].startswith("| Bank B | 2026-11-20 | 400 | kilka województw | "
                                           "Finanse | wysoka | [1](https://example.com/a) |"))
        self.assertIn("| 10% |", rows[-1])  # no headcount -> last, shows the percentage
        self.assertIn("niska", rows[-1])

    def test_markdown_escapes_pipes_and_empty(self):
        st = rp.compute_stats([row(company="A | B")], rp.parse_period("month", "2026-11"))
        self.assertIn(r"A \| B", rp.render_markdown(st, "x.svg"))
        empty = rp.compute_stats([], rp.parse_period("month", "2026-11"))
        self.assertIn("Brak zgłoszonych zwolnień", rp.render_markdown(empty, "x.svg"))


class PictogramTest(unittest.TestCase):
    def test_unit(self):
        self.assertEqual(rp.pictogram_unit(1), 1)
        self.assertEqual(rp.pictogram_unit(24), 1)
        self.assertEqual(rp.pictogram_unit(25), 2)
        self.assertEqual(rp.pictogram_unit(1566), 100)
        self.assertEqual(rp.pictogram_unit(10**6), 10**6 // 24 + 1)

    def test_jobs_word(self):
        self.assertEqual(rp.jobs_word(1), "miejsce pracy")
        self.assertEqual(rp.jobs_word(2), "miejsca pracy")
        self.assertEqual(rp.jobs_word(5), "miejsc pracy")
        self.assertEqual(rp.jobs_word(12), "miejsc pracy")
        self.assertEqual(rp.jobs_word(22), "miejsca pracy")


class MainTest(unittest.TestCase):
    def test_writes_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "layoffs.csv"
            with open(src, "w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(SAMPLE[0]))
                w.writeheader()
                w.writerows(SAMPLE)
            out = Path(tmp) / "r" / "x.svg"
            with redirect_stdout(io.StringIO()):
                code = rp.main(["--period", "month", "--value", "2026-11", "--csv", str(src),
                                "--out", str(out), "--today", "2026-12-09"])
            self.assertEqual(code, 0)
            ET.parse(out)
            self.assertIn("(x.svg)", out.with_suffix(".md").read_text(encoding="utf-8"))

    def test_bad_value(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(rp.main(["--period", "week", "--value", "2026-11"]), 1)

    def test_default_out(self):
        p = rp.parse_period("week", "2026-W47")
        self.assertEqual(rp.default_out(p), rp.ROOT / "reports" / "weekly" / "2026-W47.svg")


if __name__ == "__main__":
    unittest.main()
