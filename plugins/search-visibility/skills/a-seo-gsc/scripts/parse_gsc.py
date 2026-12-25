#!/usr/bin/env python3
"""
parse_gsc.py: normalize Google Search Console exports into a findings report.

Deterministic pre-processor for the a-seo-gsc skill. Point it at one or more
GSC export zips (or a directory / loose CSVs) and it auto-detects each report
type, normalizes the numbers, and emits a structured set of findings: striking-
distance queries, zero-click high-impression queries, CTR outliers vs an
expected curve, parameter-duplicate cannibalization, coverage buckets, and a
categorized list of not-indexed URLs.

The model reads this output and layers strategy on top. Keeping the arithmetic
here makes the analysis fast, cheap, and repeatable across sites.

Pure standard library. No third-party deps. Cross-platform.

Usage:
    python3 parse_gsc.py <path...> [options]

    <path>              One or more GSC export .zip files, a directory
                        containing them (or extracted CSVs), or loose .csv files.

Options:
    --brand "a,b,c"     Comma-separated brand terms to split branded vs
                        non-branded queries (case-insensitive substring match).
    --min-impressions N Minimum impressions for a query to surface in findings
                        (default: 5).
    --json              Emit JSON instead of the markdown report.
    --out FILE          Write output to FILE instead of stdout.

Exit codes: 0 on success, 2 on "no recognizable GSC data found".
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import unicodedata
import zipfile
from urllib.parse import parse_qsl, urlencode

# Rough organic CTR-by-position reference (desktop+mobile blended, no single
# named source, set before AI Overviews were common). Used only to flag
# snippet underperformance, not as truth.
EXPECTED_CTR = {
    1: 0.275, 2: 0.150, 3: 0.100, 4: 0.070, 5: 0.055,
    6: 0.043, 7: 0.034, 8: 0.028, 9: 0.024, 10: 0.021,
}
PAGE2_CTR = 0.010  # positions 11-20, generic


# https://support.google.com/webmasters/answer/6211453, read 2026-12-25
ANOMALIES = [
    ("2025-05-13", "2026-04-27", "search", "Impressions, CTR and position were wrong. Clicks were unaffected."),
    ("2026-08-13", "2026-08-17", "ai", "Generative AI impressions were low and later restored."),
    ("2026-11-09", "2026-11-11", "ai", "Generative AI impressions were low."),
    ("2026-05-07", "2026-05-08", "discover", "Discover clicks and impressions were low."),
    ("2026-05-21", "2026-05-21", "discover", "Discover clicks and impressions were low."),
    ("2026-06-24", "2026-06-24", "discover", "Discover clicks and impressions were low."),
    ("2026-08-13", "2026-08-13", "discover", "Discover clicks and impressions were low."),
    ("2026-05-07", "2026-05-07", "search", "FAQ rich results ended, so their impressions drop from here."),
    ("2026-12-05", "2026-12-05", "search", "Google changed which queries its own branded filter counts."),
]
ANOMALY_SOURCE = "https://support.google.com/webmasters/answer/6211453 (read 2026-12-25)"
csv.field_size_limit(sys.maxsize if sys.platform != "win32" else 2**31 - 1)


def _num(cell, comma=False):
    value = "".join(cell.split()).rstrip("%")
    if comma:
        value = value.replace(".", "").replace(",", ".")
    else:
        value = value.replace(",", "")
    try:
        return float(value)
    except ValueError:
        return 0.0


def _read_csv(text: str) -> tuple[list[str], list[list[str]]]:
    """Return (header, rows). Handles quoted multi-line cells (GSC query cells)."""
    delimiter = ";" if text.partition("\n")[0].count(";") > text.partition("\n")[0].count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows = [r for r in reader if r]
    if not rows:
        return [], []
    return rows[0], rows[1:]


def _find_col(header: list[str], *names: str) -> int:
    low = [h.strip().lower() for h in header]
    for name in names:
        n = name.lower()
        for i, h in enumerate(low):
            if h == n or h.startswith(n) or n in h:
                return i
    return -1


def _collect_csvs(paths: list[str]) -> tuple[dict[str, str], dict[str, str]]:
    """Return ({logical_name: csv_text}, {logical_name: source_export}) from zips/dirs/loose csvs.

    The second map records which export each CSV came from (the zip, or the
    directory holding it). Performance exports carry their settings in a
    sibling Filters.csv, so grouping by source is what lets us tell a Web
    export from an Image one before anything gets merged.
    """
    out: dict[str, str] = {}
    src: dict[str, str] = {}

    def add(name: str, text: str, source: str) -> None:
        base = os.path.basename(name)
        key = base
        n = 1
        while key in out:  # keep duplicates from multiple exports distinct
            n += 1
            key = f"{base}#{n}"
        out[key] = text
        src[key] = source

    def handle_file(path: str) -> None:
        if not os.path.exists(path):
            print(f"warning: path not found, skipping: {path}", file=sys.stderr)
            return
        low = path.lower()
        if low.endswith(".zip"):
            try:
                with zipfile.ZipFile(path) as z:
                    for info in z.namelist():
                        if info.lower().endswith(".csv"):
                            with z.open(info) as f:
                                add(info, f.read().decode("utf-8-sig", "replace"), os.path.join(path, os.path.dirname(info)))
            except zipfile.BadZipFile:
                print(f"warning: not a valid zip, skipping: {path}", file=sys.stderr)
        elif low.endswith(".csv"):
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                add(path, f.read(), os.path.dirname(os.path.abspath(path)))

    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs.sort()
                for fn in sorted(files):
                    handle_file(os.path.join(root, fn))
        else:
            handle_file(p)
    return out, src


def _basename_of(key: str) -> str:
    return os.path.basename(key).split("#", 1)[0].lower()


def _classify_url(url: str) -> str:
    """Generic path-pattern bucket for a not-indexed URL (site-agnostic)."""
    u = url.lower()
    path = u.split("://", 1)[-1]
    path = "/" + path.split("/", 1)[1] if "/" in path else "/"
    if "?" in u:
        return "parameter-url"
    if any(seg in path for seg in ("/feed", "/rss", "/atom")) or path.endswith(".xml"):
        return "feed"
    if any(seg in path for seg in ("/visit", "/go/", "/out/", "/redirect", "/goto")):
        return "redirect-endpoint"
    if "/page/" in path or "/p/" in path.rstrip("/").rsplit("/", 1)[0] + "/":
        return "pagination"
    if any(seg in path for seg in ("/tag/", "/tags/", "/label/", "/topic/", "/topics/")):
        return "taxonomy-tag"
    if any(seg in path for seg in ("/category/", "/categories/", "/cat/", "/c/")):
        return "taxonomy-category"
    if any(seg in path for seg in ("/product/", "/products/", "/shop/", "/item/")):
        return "product"
    return "content-page"


class Report:
    def __init__(self) -> None:
        self.queries: list[dict] = []
        self.pages: list[dict] = []
        self.countries: list[dict] = []
        self.devices: list[dict] = []
        self.dates: list[dict] = []          # perf time series
        self.coverage_issues: list[dict] = []
        self.coverage_series: list[dict] = []  # indexed vs not-indexed over time
        self.not_indexed: list[dict] = []     # drilldown table
        self.pairs: list[dict] = []           # page+query rows (API only)
        self.drill_issue: str = ""
        self.previous = None
        self.ai = None
        self.label = ""
        self.source = ""
        self.search_type = ""
        self.bounds = ()
        self.notes = []
        self.files = {}

    def warn(self, message):
        self.notes.append(message)
        print(message, file=sys.stderr)

    def period(self):
        dates = [d["date"] for d in self.dates if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d["date"])]
        return (min(dates), max(dates)) if dates else self.bounds

    def totals(self):
        return self.dates or self.devices or self.countries or self.queries or self.pages


DIMENSIONS = {
    "queries": "query queries zoekopdrachten zoekopdracht suchanfrage suchanfragen requete requetes consulta consultas zapytania zapytanie upit upiti",
    "pages": "url page pages seite seiten pagina paginas pagine toppagina toppaginas strona strony stranica stranice",
    "dates": "date dates datum fecha data",
    "countries": "country countries land lander pays pais paises paese paesi kraj kraje drzava drzave zemlja zemlje",
    "devices": "device devices gerat gerate appareil appareils dispositivo dispositivos dispositivi apparaat apparaten urzadzenie urzadzenia uredaj uredaji",
}
METRICS = {
    "clicks": "clicks klicks clics clic cliques klikken klikniecia klikniec klikovi klikova",
    "impressions": "impressions impressionen impresiones impressioni impressoes vertoningen wyswietlenia wyswietlen prikazi prikaza pojavljivanja",
    "ctr": "ctr tctr tcl taux",
    "position": "position posicion posizione posicao positie pozycja polozaj pozicija",
}
LABELS = dict(queries="query", pages="url", countries="country", devices="device", dates="date")


def _fold(value):
    return "".join(c for c in unicodedata.normalize("NFD", value.casefold().replace("đ", "d")) if not unicodedata.combining(c))


def _dimension(value):
    words = set(re.findall(r"\w+", _fold(value)))
    return next((k for k, names in DIMENSIONS.items() if words.intersection(names.split())), "")


def _metric(value):
    words = _fold(value).split()
    for metric, names in METRICS.items():
        for i, word in enumerate(words):
            if word.strip("():") in names.split():
                period = " ".join(value.split()[:i] + value.split()[i+1:]).strip(" :-()")
                return metric, period
    return "", ""


def _comma_decimal(rows, columns, header):
    for i in ("position", "ctr", "clicks", "impressions"):
        for col in columns:
            if i not in col:
                continue
            for row in rows:
                if len(row) <= col[i]:
                    continue
                cell = row[col[i]].strip(" %")
                if "," in cell or "." in cell:
                    return cell.rfind(",") > cell.rfind(".") if i in ("position", "ctr") else "." in cell
    return bool(set(_fold(" ".join(header)).split()) & set(METRICS["clicks"].split()[1:]))


def _performance(report, name, header, rows):
    dims = [_dimension(h) for h in header]
    bucket = dims[0]
    metrics = [_metric(h) for h in header]
    compare = sum(metric == "clicks" for metric, _ in metrics) > 1
    columns = {}
    for i, (metric, period) in enumerate(metrics):
        if metric:
            columns.setdefault(period if compare else "", {})[metric] = i
    periods = [key for key, col in columns.items() if {"clicks", "impressions"} <= col.keys()]
    if not periods and len(header) == 5 and rows and all(
            len(row) == 5 and all(re.fullmatch(r"[\d.,%\s]+", x) for x in row[1:]) for row in rows):
        columns = {"": dict(clicks=1, impressions=2, ctr=3, position=4)}
        periods = [""]
        report.warn(f"{name} uses the standard column order. Check the headers.")
    if not periods or (compare and len(periods) != 2):
        return False
    if not bucket and _fold(header[0]) in {"search appearance", "search type", "search feature"}:
        return False
    if not bucket:
        bucket = _dimension(_basename_of(name).removeprefix("ai_").removesuffix(".csv"))
        if _basename_of(name) in ("chart.csv", "dates.csv"):
            bucket = "dates"
    if not bucket and len(header) == 5 and rows and rows[0] and not any(dims):
        first = rows[0][0]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", first):
            bucket = "dates"
        elif first.lower() in ("desktop", "mobile", "tablet"):
            bucket = "devices"
        else:
            bucket = "pages" if first.startswith(("/", "http")) else "queries"
        report.warn(f"{name} uses column order. Assuming {bucket}.")
    if not bucket:
        return False
    if "pages" in dims and "queries" in dims:
        bucket = "pairs"
    if len(periods) == 2:
        if "previous" in periods[0].lower():
            periods.reverse()
        if not report.previous:
            report.previous = Report()
    comma = _comma_decimal(rows, columns.values(), header)
    for target, label in zip((report, report.previous), periods):
        if label:
            target.label = label
            dates = re.findall(r"\d{4}-\d{2}-\d{2}", label)
            if len(dates) == 2:
                target.bounds = tuple(dates)
        col = columns[label]
        dest = getattr(target, bucket)
        if bucket in target.files:
            report.warn(f"Using {target.files[bucket]}, skipping {name}. Compare with current/ and previous/ folders.")
            continue
        target.files[bucket] = name
        dim_cols = ("pages", "queries") if bucket == "pairs" else (bucket,)
        keys = {LABELS[d]: dims.index(d) if d in dims else 0 for d in dim_cols}
        if bucket == "dates" and len(periods) == 2 and dims.count("dates") == 2:
            keys["date"] = [i for i, d in enumerate(dims) if d == "dates"][periods.index(label)]
        required = max(*keys.values(), col["clicks"], col["impressions"])
        for row in rows:
            if len(row) <= required:
                continue
            record = {k: row[i].strip() for k, i in keys.items()}
            if not all(record.values()):
                continue
            if bucket == "dates" and re.fullmatch(r"\d{1,2}[./]\d{1,2}[./]\d{4}", record["date"]):
                raw = record["date"]
                fmt = "%m/%d/%Y" if "/" in raw and not comma else "%d/%m/%Y"
                try:
                    record["date"] = dt.datetime.strptime(raw.replace(".", "/"), fmt).date().isoformat()
                except ValueError:
                    report.warn(f"{name} has an invalid date {raw}. Check the range.")
            clicks = int(_num(row[col["clicks"]], comma))
            impressions = int(_num(row[col["impressions"]], comma))
            pos = row[col["position"]] if col.get("position", len(row)) < len(row) else ""
            record.update(clicks=clicks, impressions=impressions,
                          ctr=clicks / impressions if impressions else 0.0,
                          position=_num(pos, comma) or None)
            dest.append(record)
    if rows and not getattr(report, bucket):
        return False
    return True


def _ingest(csvs, sources=None, prefer="web"):
    reports = {}
    r = Report()
    for name, text in csvs.items():
        source = sources[name] if sources else ""
        export = reports.setdefault(source, Report())
        base = _basename_of(name)
        try:
            header, rows = _read_csv(text)
        except csv.Error as error:
            r.warn(f"Cannot read {name} ({error})")
            continue
        h = [c.strip().lower() for c in header]
        if h == ["filter", "value"] or (base == "filters.csv" and len(h) == 2):
            for row in rows:
                if len(row) < 2:
                    continue
                if row[0].lower() == "search type":
                    export.search_type = row[1].strip().lower()
                if "date" in row[0].lower():
                    dates = re.findall(r"\d{4}-\d{2}-\d{2}", row[1])
                    if len(dates) == 2:
                        export.bounds = tuple(dates)
            continue

        # --- Coverage drilldown table: URL,Last crawled ---
        if "url" in h and any("crawl" in c for c in h):
            ci = _find_col(header, "url")
            cc = _find_col(header, "last crawled", "crawled")
            for row in rows:
                if len(row) > ci and row[ci].strip():
                    r.not_indexed.append({
                        "url": row[ci].strip(),
                        "last_crawled": row[cc].strip() if cc >= 0 and len(row) > cc else "",
                    })
            continue

        # --- Coverage issue tables: Reason,Source,Validation,Pages ---
        if "reason" in h and "pages" in h:
            cr = _find_col(header, "reason")
            cp = _find_col(header, "pages")
            for row in rows:
                if len(row) > cr and row[cr].strip():
                    r.coverage_issues.append({
                        "reason": row[cr].strip(),
                        "pages": int(_num(row[cp])) if cp >= 0 and len(row) > cp else 0,
                    })
            continue

        # --- Coverage chart: Date,Not indexed,Indexed,Impressions ---
        if "date" in h and any("not indexed" in c for c in h) and any(c == "indexed" or c.endswith("indexed") for c in h):
            cn = _find_col(header, "not indexed")
            cidx = -1
            for i, c in enumerate(h):
                if c == "indexed" or (c.endswith("indexed") and "not" not in c):
                    cidx = i
                    break
            for row in rows:
                if len(row) <= cn or row[cn].strip() == "":
                    continue
                r.coverage_series.append({
                    "date": row[0].strip(),
                    "not_indexed": int(_num(row[cn])),
                    "indexed": int(_num(row[cidx])) if cidx >= 0 and len(row) > cidx else 0,
                })
            continue

        target = export
        if base.startswith("ai_"):
            if not export.ai:
                export.ai = Report()
            target = export.ai
        if not header or not _performance(target, name, header, rows):
            r.warn(f"Unrecognized file {name} in {source or '.'}. Check the headers and column order.")
    return _select(reports, r, prefer)


def _select(reports, extra, prefer):
    types = {x.search_type for x in reports.values() if x.search_type and x.files}
    keep = next((t for t in (prefer.lower(), "web") if t in types), min(types, default=""))
    exports = []
    for source, report in reports.items():
        extra.notes.extend(report.notes)
        if report.ai:
            extra.notes.extend(report.ai.notes)
        if not (report.totals() or report.pairs or (report.ai and report.ai.files)):
            continue
        if report.search_type and report.search_type != keep:
            extra.warn(f"Using {keep}. Ignored {source} ({', '.join(report.files.values())}) ({report.search_type}). Re-run with --search-type to select another.")
            continue
        report.source = source
        exports.append(report)
    if not exports:
        return extra

    current = next((x for x in exports if os.path.basename(x.source).lower() == "current"), exports[0])
    previous = current.previous
    for other in exports:
        if other is current:
            continue
        a, b = current.period(), other.period()
        named = {os.path.basename(x.source).lower() for x in (current, other)} == {"current", "previous"}
        if not previous and not other.previous:
            if a and b and a[1] < b[0]:
                previous, current = current, other
                continue
            if (a and b and b[1] < a[0]) or (named and not (a and b)):
                previous = other
                continue
        extra.warn(f"Using {current.source} ({', '.join(current.files.values())}). Skipped {other.source} "
                   f"({', '.join(other.files.values())}) because periods overlap, are unknown or a comparison "
                   "is already selected. To compare, put the two exports in current/ and previous/ "
                   "with separate date ranges, or use Google's Compare export.")
    current.previous = previous
    current.notes = extra.notes
    current.coverage_issues = extra.coverage_issues
    current.coverage_series = extra.coverage_series
    current.not_indexed = extra.not_indexed
    if previous:
        previous.search_type = previous.search_type or current.search_type
    return current


def _clean_url(url):
    path, _, query = url.split("#", 1)[0].partition("?")
    params = [(key, value) for key, value in parse_qsl(query, keep_blank_values=True)
              if not key.lower().startswith("utm_") and key.lower() not in
              {"gclid", "fbclid", "msclkid", "dclid", "gbraid", "wbraid", "mc_cid", "mc_eid"}]
    return path + ("?" + urlencode(params) if params else "")


def _totals(rows):
    clicks = sum(d["clicks"] for d in rows)
    impressions = sum(d["impressions"] for d in rows)
    return dict(clicks=clicks, impressions=impressions, ctr=clicks / impressions if impressions else 0.0)


def _baseline(r):
    totals = r.totals()
    weighted = sum(d["position"] * d["impressions"] for d in totals if d["position"])
    weight = sum(d["impressions"] for d in totals if d["position"])
    if r.search_type in ("discover", "googlenews"):
        weight = 0
    return {**_totals(totals), "impression_weighted_position": round(weighted / weight, 2) if weight else None,
            "queries_tracked": len(r.queries), "pages_tracked": len(r.pages)}


def _coverage(r, baseline):
    period = r.period()
    coverage = dict(period=period, label=r.label, warnings=[])
    if r.dates and (r.queries or "queries" in r.files):
        sample = _totals(r.queries)
        for key in ("clicks", "impressions"):
            if baseline[key]:
                coverage[key] = sample[key] / baseline[key]
    if period:
        for start, end, kind, message in ANOMALIES:
            if kind == "discover" and r.search_type and r.search_type != "discover":
                continue
            if kind == "search" and r.search_type in ("discover", "googlenews"):
                continue
            if period[1] >= start and period[0] <= end:
                coverage["warnings"].append(f"{start}{'' if start == end else ' to ' + end}. {message}")
    if coverage["warnings"]:
        coverage["source"] = ANOMALY_SOURCE
    return coverage


MIN_CLICK_CHANGE = 3  # one or two clicks more or less say nothing


def _changes(current, previous, baseline, before):
    changes = {"previous": before, "current": baseline,
               "click_delta": baseline["clicks"] - before["clicks"]}
    for bucket, key in (("pages", "url"), ("queries", "query")):
        old, new = collections.Counter(), collections.Counter()
        for side, window in ((old, previous), (new, current)):
            for x in getattr(window, bucket):
                side[x[key].split("#")[0] if key == "url" else x[key]] += x["clicks"]
        if not old or not new:
            continue
        moves = []
        for name in sorted(old.keys() | new.keys()):
            a, b = old.get(name, 0), new.get(name, 0)
            if abs(a - b) >= MIN_CLICK_CHANGE:
                moves.append({key: name, "previous": a, "current": b, "delta": b-a,
                              "missing": name not in old or name not in new})
        moves.sort(key=lambda x: x["delta"])
        changes[bucket] = {"lost": [x for x in moves if x["delta"] < 0][:10],
                           "gained": [x for x in reversed(moves) if x["delta"] > 0][:10]}
    return changes


def analyze(r: Report, brand: list[str], min_imp: int) -> dict:
    baseline = _baseline(r)
    tot_imp = baseline["impressions"]
    f = {"coverage": _coverage(r, baseline), "baseline": baseline, "notes": r.notes}
    before = _baseline(r.previous) if r.previous else None
    if before:
        f["previous_coverage"] = _coverage(r.previous, before)
        f["changes"] = _changes(r, r.previous, baseline, before)
        start, end = ANOMALIES[0][:2]
        periods = [r.period(), r.previous.period()]
        if (all(periods) and r.search_type not in ("discover", "googlenews")
                and sum(a <= end and b >= start for a, b in periods) == 1):
            f["changes"]["warning"] = "Because of the Google data error, impressions, CTR and position cannot be compared. Only clicks can."
    for window, key in ((r, "ai_features"), (r.previous, "previous_ai_features")):
        if not window or not window.ai:
            continue
        totals = baseline if window is r else before
        ai = _totals(window.ai.totals())
        for metric in ("clicks", "impressions"):
            ai[metric + "_share"] = ai[metric] / totals[metric] if totals[metric] else None
        ai["top_pages"] = sorted(window.ai.pages, key=lambda x: -x["clicks"])[:5]
        ai["search_type"] = window.search_type or "web"
        f[key] = ai if window.ai.totals() else {"status": "no rows"}

    # Branded vs non-branded
    if brand and r.queries:
        bl = [b.lower() for b in brand if b.strip()]
        def is_brand(q: str) -> bool:
            ql = q.lower()
            return any(b in ql for b in bl)
        bq = [q for q in r.queries if is_brand(q["query"])]
        nbq = [q for q in r.queries if not is_brand(q["query"])]
        f["branded_split"] = {
            "branded": {"clicks": sum(q["clicks"] for q in bq), "impressions": sum(q["impressions"] for q in bq)},
            "non_branded": {"clicks": sum(q["clicks"] for q in nbq), "impressions": sum(q["impressions"] for q in nbq)},
        }

    # Striking distance: page-2 queries (pos 11-20) with real impressions.
    striking = sorted(
        [q for q in r.queries if q["position"] and 10.5 < q["position"] <= 20.5 and q["impressions"] >= min_imp],
        key=lambda q: -q["impressions"],
    )
    f["striking_distance"] = striking[:30]

    # Page-1 low CTR: pos <=10, impressions >= min, actual CTR far below expected.
    ctr_outliers = []
    for q in r.queries:
        if q["position"] and q["position"] <= 10.5 and q["impressions"] >= min_imp:
            exp = EXPECTED_CTR.get(round(q["position"]), PAGE2_CTR)
            if q["ctr"] < exp * 0.4:  # under 40% of expected = snippet/intent problem
                ctr_outliers.append({**q, "expected_ctr": round(exp, 3)})
    f["ctr_underperformers"] = sorted(ctr_outliers, key=lambda q: -q["impressions"])[:30]

    # Zero-click high-impression
    f["zero_click"] = sorted(
        [q for q in r.queries if q["clicks"] == 0 and q["impressions"] >= max(min_imp, 10)
         and not (q["position"] and q["position"] <= 10.5)],  # those are in the table above
        key=lambda q: -q["impressions"],
    )[:30]

    paths = {}
    groups: dict[str, list[dict]] = {}
    for p in r.pages:
        if "#" in p["url"]:  # a link Google shows to a section of the page, not a second address
            continue
        clean = _clean_url(p["url"])
        paths.setdefault(clean.split("?", 1)[0], set()).add(clean)
        groups.setdefault(clean, []).append(p)
    f["parameter_checks"] = {path: sorted(urls) for path, urls in paths.items() if len(urls) > 1}
    dup = []
    for clean, variants in groups.items():
        if len({v["url"] for v in variants}) > 1:
            dup.append({
                "clean_url": clean,
                "variants": sorted(variants, key=lambda p: -p["impressions"]),
                "total_impressions": sum(v["impressions"] for v in variants),
            })
    f["param_cannibalization"] = sorted(dup, key=lambda d: -d["total_impressions"])

    # Shared-query candidates: one query, several of your pages appearing for it.
    #
    # Only possible from page+query pairs, which no GSC export contains. The
    # UI's own export lists queries and pages in separate tables, so this
    # question was unanswerable until the API path existed. Absent pairs, the
    # key is left out entirely rather than reported as "none found", because
    # nothing was looked at and saying otherwise would read as a clean bill.
    if r.pairs:
        by_query: dict[str, list[dict]] = {}
        for row in r.pairs:
            if "#" in row["url"]:
                continue
            by_query.setdefault(row["query"], []).append(row)
        cannibal = []
        for query, hits in by_query.items():
            total = sum(x["impressions"] for x in hits)
            # Rank by impressions, but report position too: the actionable
            # signal is a mismatch, where the page Google shows most often is
            # not the page that ranks best for the query.
            ranked = sorted(hits, key=lambda x: -x["impressions"])
            rivals = [x for x in ranked if x["impressions"] >= min_imp]
            if len(rivals) < 2 or total <= 0:
                continue
            # A runner-up holding a token share is noise, not competition.
            if rivals[1]["impressions"] / total < 0.20:
                continue
            # Over rivals, NOT over hits. Picking the best position from every
            # page for the query lets a page below the impression floor win,
            # and the report then names a URL that does not appear in its own
            # evidence list while the listed numbers contradict the claim.
            best = min(rivals, key=lambda x: x["position"] if x["position"] else 999)
            cannibal.append({
                "query": query,
                "total_impressions": total,
                "rival_impressions": sum(x["impressions"] for x in rivals),
                "pages_seen": len(hits),
                "total_clicks": sum(x["clicks"] for x in hits),
                "pages": rivals,
                "most_shown": ranked[0]["url"],
                "best_ranked": best["url"],
                "split_mismatch": best["url"] != ranked[0]["url"],
            })
        f["query_cannibalization"] = sorted(
            cannibal, key=lambda d: -d["total_impressions"]
        )[:30]
        f["pairs_seen"] = len(r.pairs)

    # Concentration: what share of impressions does the top page hold?
    if r.pages:
        top = max(r.pages, key=lambda p: p["impressions"])
        f["concentration"] = {
            "top_page": top["url"],
            "top_page_impressions": top["impressions"],
            "share_of_total": round(top["impressions"] / tot_imp, 3) if tot_imp else 0.0,
        }

    # Coverage
    if r.coverage_issues:
        buckets = {}
        for c in r.coverage_issues:
            buckets[c["reason"]] = buckets.get(c["reason"], 0) + c["pages"]
        f["coverage_issues"] = buckets
    if r.coverage_series:
        first = min(r.coverage_series, key=lambda x: x["date"])
        last = max(r.coverage_series, key=lambda x: x["date"])
        intentional = sum(issue["pages"] for issue in r.coverage_issues if re.search(
            r"page with redirect|alternate .*canonical|canonical alternate|noindex|blocked by robots|robots.txt block|^redirects?$", issue["reason"], re.I))
        unexplained = max(0, last["not_indexed"] - intentional)
        candidate = "insufficient exclusion details"
        if r.coverage_issues:
            if unexplained > last["indexed"]:
                candidate = "index-starvation candidate"
            elif unexplained > last["indexed"] * 0.5:
                candidate = "index-bloat candidate"
            else:
                candidate = "no candidate above threshold"
        f["coverage_trend"] = {
            "first": first, "last": last,
            "indexed_delta": last["indexed"] - first["indexed"],
            "not_indexed_delta": last["not_indexed"] - first["not_indexed"],
            "intentional_exclusions": intentional,
            "candidate": candidate,
        }

    # Not-indexed URL categorization
    if r.not_indexed:
        cats: dict[str, list[str]] = {}
        for u in r.not_indexed:
            cats.setdefault(_classify_url(u["url"]), []).append(u["url"])
        f["not_indexed"] = {
            "issue": r.drill_issue or "not indexed",
            "total": len(r.not_indexed),
            "by_category": {k: {"count": len(v), "sample": v[:12]} for k, v in
                            sorted(cats.items(), key=lambda kv: -len(kv[1]))},
        }
    return f


def _pct(x: float) -> str:
    return f"{x * 100:.2f}%"


def _position(value):
    return f"{value:.1f}" if value else "n/a"


def to_markdown(f: dict) -> str:
    o: list[str] = ["# GSC parsed findings", ""]
    o += ["## Coverage", ""]
    for label, key in (("Current", "coverage"), ("Previous", "previous_coverage")):
        if key not in f:
            continue
        coverage = f[key]
        dates = " to ".join(coverage["period"]) or "dates unknown"
        if coverage["label"]:
            dates = coverage["label"] + " (" + dates + ")"
        o.append(f"- {label} {dates}")
        if "clicks" in coverage or "impressions" in coverage:
            shares = [f"{_pct(coverage[m])} of {m}" for m in ("clicks", "impressions") if m in coverage]
            o.append("  - Query rows explain " + " and ".join(shares) + " in the date totals.")
        else:
            o.append("  - Query coverage unavailable.")
        for warning in coverage["warnings"]:
            o.append(f"  - **Warning** {warning}")
    if any(f.get(k, {}).get("warnings") for k in ("coverage", "previous_coverage")):
        o.append(f"- Google data anomalies {ANOMALY_SOURCE}")
    o.extend(f"- {note}" for note in f["notes"])
    o.append("")
    b = f["baseline"]
    o += [
        "## Baseline",
        f"- **{b['clicks']}** clicks | **{b['impressions']}** impressions | **{_pct(b['ctr'])}** CTR",
        f"- {b['queries_tracked']} queries tracked | {b['pages_tracked']} pages tracked",
    ]
    if b["impression_weighted_position"] is not None:
        o.append(f"- Impression-weighted avg position **{b['impression_weighted_position']}**")
    o.append("")
    if "changes" in f:
        changes = f["changes"]
        before = changes["previous"]
        o += ["## What changed", "", "Previous -> current", "",
              f"- Clicks {before['clicks']} -> {b['clicks']} ({changes['click_delta']:+})"]
        if "warning" in changes:
            o.extend(["", "**Warning** " + changes["warning"]])
        else:
            o += [f"- Impressions {before['impressions']} -> {b['impressions']}",
                  f"- CTR {_pct(before['ctr'])} -> {_pct(b['ctr'])}"]
            if before["impression_weighted_position"] and b["impression_weighted_position"]:
                o.append(f"- Position {before['impression_weighted_position']} -> {b['impression_weighted_position']}")
        for kind, field in (("pages", "url"), ("queries", "query")):
            if kind not in changes:
                continue
            for direction, moves in changes[kind].items():
                if moves:
                    o += ["", f"### {kind.title()} that {direction} the most clicks", ""]
                for move in moves:
                    note = " (missing from one export, counted as 0)" if move["missing"] else ""
                    o.append(f"- `{move[field]}` {move['previous']} -> {move['current']} ({move['delta']:+}){note}")
        o += ["", f"_Changes under {MIN_CLICK_CHANGE} clicks are left out._", ""]
    for key, title in (("ai_features", "AI features"), ("previous_ai_features", "AI features in the previous period")):
        if key not in f:
            continue
        ai = f[key]
        o.append("## " + title)
        if "status" in ai:
            o.append(ai["status"])
        else:
            o.append(f"- {ai['clicks']} clicks | {ai['impressions']} impressions | {_pct(ai['ctr'])} CTR")
            shares = [f"{_pct(ai[m + '_share'])} of {m}" for m in ("clicks", "impressions") if ai[m + "_share"] is not None]
            if shares:
                o.append(f"- Share of {ai['search_type']} totals is " + " and ".join(shares) + ".")
            if ai["top_pages"]:
                o.append("- Top pages by clicks")
            for page in ai["top_pages"]:
                o.append(f"  - `{page['url']}` {page['clicks']} clicks and {page['impressions']} impressions")
        o.append("")
    if "branded_split" in f:
        bs = f["branded_split"]
        o += [
            "## Branded vs non-branded",
            f"- Branded: {bs['branded']['clicks']} clicks / {bs['branded']['impressions']} impr",
            f"- Non-branded: {bs['non_branded']['clicks']} clicks / {bs['non_branded']['impressions']} impr",
            "",
        ]
    if f.get("concentration"):
        c = f["concentration"]
        o += ["## Concentration",
              f"- Top page holds **{_pct(c['share_of_total'])}** of all impressions: `{c['top_page']}` ({c['top_page_impressions']} impr)",
              ""]

    def qtable(title: str, rows: list[dict], extra: str = "") -> None:
        nonlocal o
        o.append(f"## {title}")
        if not rows:
            o.extend(["_none_", ""])
            return
        o.append(f"| query | clicks | impr | CTR | pos |{' expected CTR |' if extra=='exp' else ''}")
        o.append(f"|---|--:|--:|--:|--:|{'--:|' if extra=='exp' else ''}")
        for q in rows:
            line = f"| {q['query']} | {q['clicks']} | {q['impressions']} | {_pct(q['ctr'])} | {_position(q['position'])} |"
            if extra == "exp":
                line += f" {_pct(q.get('expected_ctr', 0))} |"
            o.append(line)
        o.append("")

    if b["queries_tracked"]:
        qtable("Striking distance (pos 11-20, quick wins)", f.get("striking_distance", []))
        qtable("Page-1 CTR underperformers (snippet/intent problem)", f.get("ctr_underperformers", []), "exp")
        qtable("Seen but never clicked, below page 1", f.get("zero_click", []))

    if f["parameter_checks"]:
        o.append("## Same path, different parameters: check")
        for path, urls in f["parameter_checks"].items():
            o.append(f"- `{path}` may serve different content. Check " + ", ".join(f"`{url}`" for url in urls))
        o.append("")
    if f.get("param_cannibalization"):
        o.append("## Tracking parameter duplicates")
        for d in f["param_cannibalization"]:
            o.append(f"- `{d['clean_url']}`: {len(d['variants'])} tracking variants, {d['total_impressions']} impr total")
            for v in d["variants"]:
                o.append(f"    - {v['impressions']} impr, pos {_position(v['position'])}: `{v['url']}`")
        o.append("")

    if "query_cannibalization" in f:
        o.append("## Shared-query candidates (from page+query pairs; investigate before merging)")
        o.append(f"_{f.get('pairs_seen', 0)} page+query rows analysed._")
        if f["query_cannibalization"]:
            for d in f["query_cannibalization"]:
                flag = "  **position/impression mismatch**" if d["split_mismatch"] else ""
                tail = ""
                if d.get("pages_seen", 0) > len(d["pages"]):
                    tail = (f", {d['pages_seen'] - len(d['pages'])} more below the "
                            f"impression floor")
                o.append(
                    f"- `{d['query']}`: {len(d['pages'])} pages competing on "
                    f"{d.get('rival_impressions', d['total_impressions'])} of "
                    f"{d['total_impressions']} impr, {d['total_clicks']} clicks{tail}{flag}"
                )
                for pg in d["pages"]:
                    o.append(
                        f"    - {pg['impressions']} impr, {pg['clicks']} clicks, "
                        f"pos {_position(pg['position'])}: `{pg['url']}`"
                    )
                if d["split_mismatch"]:
                    o.append(
                        f"    - Google shows `{d['most_shown']}` most, but "
                        f"`{d['best_ranked']}` ranks better."
                    )
        else:
            o.append("_none detected_")
        o.append("")

    if "coverage_issues" in f:
        o.append("## Coverage issues")
        for reason, n in sorted(f["coverage_issues"].items(), key=lambda kv: -kv[1]):
            o.append(f"- **{n}**: {reason}")
        o.append("")
    if "coverage_trend" in f:
        t = f["coverage_trend"]
        o += ["## Coverage trend",
              f"- {t['first']['date']}: {t['first']['indexed']} indexed / {t['first']['not_indexed']} not indexed",
              f"- {t['last']['date']}: {t['last']['indexed']} indexed / {t['last']['not_indexed']} not indexed",
              f"- {t['intentional_exclusions']} pages had intentional exclusions.",
              f"- **{t['candidate']}**", ""]
    if "not_indexed" in f:
        ni = f["not_indexed"]
        o.append(f"## Not-indexed URLs ({ni['total']} total)")
        for cat, d in ni["by_category"].items():
            o.append(f"### {cat} ({d['count']})")
            for u in d["sample"]:
                o.append(f"- {u}")
            if d["count"] > len(d["sample"]):
                o.append(f"- … +{d['count'] - len(d['sample'])} more")
            o.append("")
    return "\n".join(o)


def main() -> int:
    ap = argparse.ArgumentParser(description="Normalize GSC exports into findings.")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--brand", default="")
    ap.add_argument("--min-impressions", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default="")
    ap.add_argument(
        "--search-type",
        default="web",
        help="which search type to parse when the paths hold more than one "
             "(web, image, video, news). Default web.",
    )
    args = ap.parse_args()

    csvs, sources = _collect_csvs(args.paths)
    if not csvs:
        print("No CSV files found in the given paths.", file=sys.stderr)
        return 2

    report = _ingest(csvs, sources, args.search_type)
    if report.search_type:
        print(f"note: search type '{report.search_type}'.", file=sys.stderr)
    valid = bool(report.totals() or report.pairs or report.coverage_issues or report.not_indexed
                 or report.coverage_series or (report.ai and report.ai.totals()))
    if not valid:
        report.warn("No recognizable GSC performance or coverage data found.")

    brand = [b for b in args.brand.split(",") if b.strip()]
    findings = analyze(report, brand, args.min_impressions)
    out = json.dumps(findings, indent=2, ensure_ascii=False) if args.json else to_markdown(findings)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(out + "\n")
        print(f"Wrote {args.out}")
    else:
        print(out)
    return 0 if valid else 2


if __name__ == "__main__":
    sys.exit(main())
