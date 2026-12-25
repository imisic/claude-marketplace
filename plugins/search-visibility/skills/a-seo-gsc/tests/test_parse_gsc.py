import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from scripts import parse_gsc as parser


class Exports(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=Path(__file__).parent.resolve())
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def cli(self, *args, status=0):
        result = subprocess.run([sys.executable, "-B", parser.__file__, *args, "."],
                                cwd=self.root, text=True, capture_output=True)
        self.assertEqual(result.returncode, status, result.stderr)
        self.err = result.stderr
        return result.stdout

    def findings(self):
        return json.loads(self.cli("--json"))

    def test_01_file_locale_and_ctr(self):
        for sep, ctr, pos in [(",", "0.97%", "1.25"), (".", "0,97 %", "1,25"),
                              (",", "0.0097", "1.25")]:
            data = f'Query,Clicks,Impressions,CTR,Position\nx,12,"1{sep}234","{ctr}","{pos}"\ny,0,0,1,3'
            rows = parser._ingest({"q.csv": data}).queries
            self.assertEqual(rows[0]["impressions"], 1234)
            self.assertEqual(rows[0]["position"], 1.25)
            self.assertAlmostEqual(rows[0]["ctr"], 12 / 1234)
            self.assertEqual(rows[1]["ctr"], 0)
        self.write("q.csv", 'Query,Clicks,Impressions,Position\nx,1,"1,234",1\n')
        self.assertAlmostEqual(self.findings()["ctr_underperformers"][0]["ctr"], 1 / 1234)

    def test_02_overlapping_and_unknown_exports(self):
        for name, clicks in [("a", 4), ("b", 9)]:
            with zipfile.ZipFile(self.root / f"{name}.zip", "w") as archive:
                archive.writestr("Dates.csv", f"Date,Clicks,Impressions,CTR,Position\n2026-12-01,{clicks},20,0,3")
                archive.writestr("Queries.csv", f"Query,Clicks,Impressions,CTR,Position\nx,{clicks},20,0,3")
        self.write("loose.csv", "Query,Clicks,Impressions,CTR,Position\nx,99,100,0,1")
        f = self.findings()
        self.assertEqual(f["baseline"]["clicks"], 4)
        self.assertEqual(f["baseline"]["queries_tracked"], 1)
        for output in (self.err, self.cli()):
            for term in ("a.zip", "b.zip", "loose.csv", "current/", "previous/"):
                self.assertIn(term, output)

    def test_02_compare(self):
        self.write("Queries.csv", "Top queries,Last 3 months Clicks,Previous 3 months Clicks,Last 3 months Impressions,Previous 3 months Impressions\nx,5,12,30,40")
        f = self.findings()
        self.assertEqual(f["baseline"]["clicks"], 5)
        self.assertEqual(f["changes"]["previous"]["clicks"], 12)
        self.assertIn("Last 3 months", self.cli())

    def test_03_click_changes(self):
        for folder, a, b in [("current", 2, 20), ("previous", 9, 3)]:
            for dim in ("Page", "Query"):
                self.write(f"{folder}/{dim}.csv", f"{dim},Clicks,Impressions,CTR,Position\na,{a},30,0,5\nb,{b},40,0,2")
        f = self.findings()["changes"]
        self.assertEqual(f["click_delta"], 10)
        for kind in ("pages", "queries"):
            self.assertEqual(f[kind]["lost"][0]["delta"], -7)
            self.assertEqual(f[kind]["gained"][0]["delta"], 17)
        out = self.cli()
        self.assertIn("What changed", out)
        self.assertIn("9 -> 2", out)
        self.assertIn("3 -> 20", out)

    def test_04_weighted_dates(self):
        self.write("dates.csv", "Date,Clicks,Impressions,CTR,Position\n2026-09-10,2,10,0,2\n2026-09-11,4,30,0,6")
        self.write("q.csv", "Query,Clicks,Impressions,CTR,Position\nx,1,3,0,12")
        b = self.findings()["baseline"]
        self.assertEqual((b["clicks"], b["impressions"], b["impression_weighted_position"]), (6, 40, 5))

    def test_05_parameters(self):
        self.write("pages.csv", "Page,Clicks,Impressions,CTR,Position\n" + "".join(
            f"{url},1,2,0,1\n" for url in ("/a?id=1", "/a?id=2", "/b", "/b?utm_x=1&gclid=y&fbclid=z")))
        f = self.findings()
        self.assertEqual([x["clean_url"] for x in f["param_cannibalization"]], ["/b"])
        self.assertIn("same path, different parameters: check", self.cli().lower())

    def test_06_reasons(self):
        self.write("chart.csv", "Date,Not indexed,Indexed\n2026-09-10,90,10")
        reasons = ["Page with redirect", "Alternate page with proper canonical tag",
                   "Excluded by 'noindex' tag", "Blocked by robots.txt"]
        self.write("issues.csv", "Reason,Pages\n" + "".join(f"{r},20\n" for r in reasons))
        self.assertNotIn("starvation", self.cli().lower())
        self.write("issues.csv", "Reason,Pages\nCrawled - currently not indexed,90")
        self.assertIn("starvation candidate", self.cli().lower())

    def test_07_languages(self):
        for names in [
            "Top queries,Top pages,Clicks,Impressions,CTR,Position,Date,Country,Device",
            "Häufigste Suchanfragen,Die häufigsten Seiten,Klicks,Impressionen,CTR,Position,Datum,Land,Gerät",
            "Requêtes les plus fréquentes,Pages les plus populaires,Clics,Impressions,CTR,Position,Date,Pays,Appareil",
            "Consultas principales,Páginas principales,Clics,Impresiones,CTR,Posición,Fecha,País,Dispositivo",
            "Query più frequenti,Pagine principali,Clic,Impressioni,CTR,Posizione,Data,Paese,Dispositivo",
            "Principais consultas,Principais páginas,Cliques,Impressões,CTR,Posição,Data,País,Dispositivo",
            "Meest uitgevoerde zoekopdrachten,Toppagina’s,Klikken,Vertoningen,CTR,Positie,Datum,Land,Apparaat",
            "Najczęstsze zapytania,Najpopularniejsze strony,Kliknięcia,Wyświetlenia,CTR,Pozycja,Data,Kraj,Urządzenie",
            "Najčešći upiti,Najpopularnije stranice,Klikovi,Pojavljivanja,CTR,Položaj,Datum,Država,Uređaj",
        ]:
            fields = names.split(",")
            for dim, bucket in zip(fields[:2] + fields[6:], ("queries", "pages", "dates", "countries", "devices")):
                with self.subTest(header=dim):
                    header = ",".join([dim] + fields[2:6])
                    report = parser._ingest({"x.csv": header + "\nx,3,20,0,4"})
                    self.assertEqual(getattr(report, bucket)[0]["clicks"], 3)

    def test_07_fallback_and_unknown(self):
        self.write("Queries.csv", "A,B,C,D,E\nx,4,20,20%,3")
        self.write("mystery.csv", "A,B\nx,y")
        for text in (self.cli(), self.err):
            self.assertIn("column order", text)
            self.assertIn("Queries.csv", text)
            self.assertIn("mystery.csv", text)
        self.write("Queries.csv", "A,B,C,D,E\nx,bad,bad,bad,bad")
        self.assertIn("Queries.csv", self.cli(status=2))

    def test_08_long(self):
        self.write("queries.csv", "Query,Clicks,Impressions,CTR,Position\n" + "x" * 200000 + ",1,5,0,1")
        self.assertEqual(self.findings()["baseline"]["queries_tracked"], 1)

    def test_09_discover(self):
        self.write("pages.csv", "Page,Clicks,Impressions,CTR\n/a,2,40,5%")
        self.assertIsNone(self.findings()["baseline"]["impression_weighted_position"])
        self.assertNotIn("avg position", self.cli())

    def test_10_coverage_and_comparison(self):
        self.write("current/dates.csv", "Date,Clicks,Impressions,CTR,Position\n2026-04-28,10,100,0,2")
        self.write("previous/dates.csv", "Date,Clicks,Impressions,CTR,Position\n2026-04-27,9,90,0,4")
        self.write("current/q.csv", "Query,Clicks,Impressions,CTR,Position\nx,4,30,0,2")
        out = self.cli()
        self.assertLess(out.index("Coverage"), out.index("Baseline"))
        for term in ("40.00%", "30.00%", "2026-04-28", "2026-04-27",
                     "impressions, CTR and position cannot be compared", "clicks can", "6211453"):
            self.assertIn(term, out)

    def test_10_other_errors(self):
        for day, kind, expected in [("2026-05-07", "discover", "Discover"),
                                    ("2026-05-21", "discover", "Discover"),
                                    ("2026-06-24", "discover", "Discover"),
                                    ("2026-08-13", "discover", "Discover"),
                                    ("2026-05-07", "web", "FAQ"),
                                    ("2026-08-17", "web", "restored"),
                                    ("2026-11-09", "web", "AI"),
                                    ("2026-12-05", "web", "branded")]:
            self.write("Filters.csv", f"Filter,Value\nSearch type,{kind}")
            self.write("dates.csv", f"Date,Clicks,Impressions,CTR,Position\n{day},4,100,0,3")
            self.assertIn(expected, self.cli())

    def test_11_ai(self):
        self.write("dates.csv", "Date,Clicks,Impressions,CTR,Position\n2026-10-12,10,100,0,2")
        self.write("ai_dates.csv", "Date,Clicks,Impressions,CTR,Position\n2026-10-12,2,10,0,")
        self.write("ai_pages.csv", "Page,Clicks,Impressions,CTR,Position\n/ai,2,11,0,")
        f = self.findings()
        self.assertEqual(f["baseline"]["clicks"], 10)
        self.assertEqual(f["baseline"]["pages_tracked"], 0)
        self.assertEqual(f["ai_features"]["clicks"], 2)
        self.assertIn("20.00%", self.cli())
        self.write("ai_dates.csv", "Date,Clicks,Impressions,CTR,Position\n")
        self.write("ai_pages.csv", "Page,Clicks,Impressions,CTR,Position\n")
        self.assertIn("no rows", self.cli())

    def test_loose_duplicate_tables_and_undated_directories(self):
        for file in ("one/first.csv", "one/second.csv", "two/third.csv"):
            self.write(file, "Query,Clicks,Impressions,CTR,Position\nx,6,10,0,9")
        f = self.findings()
        self.assertEqual(f["baseline"]["clicks"], 6)
        self.assertNotIn("changes", f)
        for file in ("first.csv", "second.csv", "third.csv"):
            self.assertIn(file, self.err)

    def test_disjoint_dates_and_search_type(self):
        for folder, day, kind, clicks in [("a", "2026-03-01", "Web", 9),
                                          ("b", "2026-04-01", "Web", 3),
                                          ("c", "2026-04-01", "Image", 40)]:
            self.write(folder + "/chart.csv", f"Date,Clicks,Impressions,Position\n{day},{clicks},100,5")
            self.write(folder + "/Filters.csv", f"Filter,Value\nSearch type,{kind}")
        self.assertEqual(self.findings()["changes"]["click_delta"], -6)
        self.assertEqual(json.loads(self.cli("--json", "--search-type", "image"))["baseline"]["clicks"], 40)

    def test_compare_two_date_columns_and_date_labels(self):
        self.write("Chart.csv", "Last 3 months Date,Previous 3 months Date,Last 3 months Clicks,Previous 3 months Clicks,Last 3 months Impressions,Previous 3 months Impressions\n2026-05-01,2026-02-01,11,5,50,100")
        f = self.findings()
        self.assertEqual(f["coverage"]["period"][0], "2026-05-01")
        self.assertEqual(f["previous_coverage"]["period"][0], "2026-02-01")
        self.assertIn("warning", f["changes"])

    def test_other_metrics_and_locale(self):
        data = 'Najčešći upiti;Broj klikova;Pojavljivanja;CTR;Prosječna pozicija\nx;1.234;12.340;10 %;2,1'
        r = parser._ingest({"upiti.csv": data})
        self.assertEqual(r.queries[0]["clicks"], 1234)
        self.assertEqual(r.queries[0]["position"], 2.1)

    def test_ai_no_rows_without_query_totals(self):
        self.write("dates.csv", "Date,Clicks,Impressions,CTR\n2026-09-10,1,100,1%")
        self.write("ai_dates.csv", "Date,Clicks,Impressions,CTR\n")
        self.assertIn("no rows", self.cli())
        self.write("queries.csv", "Query,Clicks,Impressions,CTR\n")
        self.assertEqual(self.findings()["coverage"]["clicks"], 0)

    def test_pairs_with_locale_and_zero_impressions(self):
        self.write("pairs.csv", 'Page,Query,Clicks,Impressions,CTR,Position\n/a,x,1,"1,200",1,4\n/b,x,5,900,0,2')
        self.write("queries.csv", "Query,Clicks,Impressions,CTR,Position\nx,0,0,100%,4")
        f = self.findings()
        self.assertEqual(f["query_cannibalization"][0]["total_impressions"], 2100)
        self.assertEqual(f["baseline"]["ctr"], 0)

    def test_compare_commas_and_unknown_start(self):
        self.write("Queries.csv", 'Query,Last 3 months Clicks,Previous 3 months Clicks,Last 3 months Impressions,Previous 3 months Impressions,Last 3 months CTR,Previous 3 months CTR,Last 3 months Position,Previous 3 months Position\nx,6,2,"1,234","2,345",0.49%,0.09%,2,4')
        f = self.findings()
        self.assertEqual(f["baseline"]["impressions"], 1234)
        self.assertEqual(f["changes"]["previous"]["impressions"], 2345)

    def test_paired_cli_ai_and_discover(self):
        for folder, ai_clicks in (("current", 5), ("previous", 2)):
            self.write(folder + "/dates.csv", "Date,Clicks,Impressions,CTR,Position\n2026-09-10,10,100,10%,")
            self.write(folder + "/ai_dates.csv", f"Date,Clicks,Impressions,CTR,Position\n2026-09-10,{ai_clicks},30,10%,")
            self.write(folder + "/Filters.csv", "Filter,Value\nSearch type,Discover")
        self.assertNotIn("changes", self.findings())
        self.write("previous/dates.csv", "Date,Clicks,Impressions,CTR,Position\n2026-09-09,10,100,10%,")
        self.write("previous/ai_dates.csv", "Date,Clicks,Impressions,CTR,Position\n2026-09-09,2,30,10%,")
        f = self.findings()
        self.assertEqual(f["ai_features"]["clicks"], 5)
        self.assertEqual(f["previous_ai_features"]["clicks"], 2)

    def test_empty_and_malformed_exports_are_named(self):
        self.write("empty.csv", "")
        self.write("Search appearance.csv", "Search appearance,Clicks,Impressions,CTR,Position\nRich result,4,50,8%,2")
        self.write("filters.csv", "foo,bar,baz\nx,y,z")
        self.write("dates.csv", "Date,Clicks,Impressions,CTR\n2026-12-01,4,40,0")
        for text in (self.cli(), self.err):
            for name in ("filters.csv", "Search appearance.csv", "empty.csv"):
                self.assertIn(name, text)

    def test_partial_coverage_and_no_date(self):
        self.write("devices.csv", "Device,Clicks,Impressions,CTR,Position\nMobile,8,90,8%,4")
        self.write("queries.csv", "Query,Clicks,Impressions,CTR,Position\nx,0,50,0,4")
        self.assertNotIn("clicks", self.findings()["coverage"])
        self.assertIn("dates unknown", self.cli())

    def test_no_assumption_from_exclusions_alone(self):
        self.write("chart.csv", "Date,Not indexed,Indexed\n2026-09-10,90,10")
        self.assertIn("insufficient exclusion details", self.cli())
        self.write("issues.csv", "Reason,Pages\nPage with redirect,90")
        self.assertNotIn("starvation", self.cli().lower())
        self.write("issues.csv", "Reason,Pages\nDiscovered - currently not indexed,6\nPage with redirect,84")
        self.assertIn("bloat candidate", self.cli().lower())

    def test_local_date_and_missing_ctr(self):
        self.write("dates.csv", "Datum;Klikovi;Prikazi;Položaj\n13.05.2025;0;0;0\n14.05.2025;2;40;1,5")
        f = self.findings()
        self.assertEqual(f["coverage"]["period"], ["2025-05-13", "2025-05-14"])
        self.assertEqual(f["baseline"]["ctr"], 0.05)
        self.assertIn("Clicks", " ".join(f["coverage"]["warnings"]))

    def test_empty_header_unrecognized(self):
        self.write("empty.csv", "")
        self.write("dates.csv", "Date,Clicks,Impressions,CTR\n2026-03-01,10,120,0")
        self.assertIn("empty.csv", self.cli())
        self.assertIn("empty.csv", self.err)

    def test_15_section_links_are_not_duplicates_and_small_moves_are_noise(self):
        for period, clicks in (("previous", 9), ("current", 2)):
            self.write(f"{period}/Dates.csv", f"Date,Clicks,Impressions,CTR,Position\n{'2026-10-01' if period == 'previous' else '2026-11-20'},12,200,0,3")
            self.write(f"{period}/Pages.csv", f"Page,Clicks,Impressions,CTR,Position\nhttps://a.test/p,{clicks},90,0,4\nhttps://a.test/p#part,1,9,0,4\nhttps://a.test/q,{clicks // 9},50,0,4")
        f = self.findings()
        self.assertEqual(f["param_cannibalization"], [])
        self.assertEqual([(m["url"], m["previous"], m["current"]) for m in f["changes"]["pages"]["lost"]], [("https://a.test/p", 10, 3)])
        self.assertEqual(f["coverage"]["warnings"], [])

    def test_16_a_query_is_listed_once(self):
        self.write("Queries.csv", "Query,Clicks,Impressions,CTR,Position\nfront,0,400,0,5\nback,0,300,0,31")
        f = self.findings()
        self.assertEqual([q["query"] for q in f["ctr_underperformers"]], ["front"])
        self.assertEqual([q["query"] for q in f["zero_click"]], ["back"])

