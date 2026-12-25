import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import fetch_gsc as gsc


class FetchGSC(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.requests = []
        self.errors = io.StringIO()
        self.enterContext(redirect_stderr(self.errors))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(gsc, "resolve_key_path", return_value="unused"))
        self.enterContext(patch.object(gsc, "load_key", return_value={"client_email": "test@example.test"}))
        self.enterContext(patch.object(gsc, "access_token", return_value="fake"))
        self.open = self.enterContext(patch("urllib.request.urlopen", side_effect=self.respond))

    def respond(self, request, timeout):
        data = json.loads(request.data)
        self.requests.append(data)
        keys = [data["startDate"] if d == "date" else "example" for d in data["dimensions"]]
        row = {"keys": keys, "clicks": 2, "impressions": 10, "ctr": 0.2}
        return io.BytesIO(json.dumps({"rows": [row]}).encode())

    def fetch(self, kind="web", end="2026-05-21"):
        args = ["fetch_gsc.py", "--key", "unused", "--property", "sc-domain:example.test", "--search-type", kind,
                "--days", "3", "--end", end, "--out", str(self.root)]
        with patch.object(sys, "argv", args):
            return gsc.main()

    def test_discover_missing_position(self):
        self.assertEqual(self.fetch("discover"), 0)
        with (self.root / "current/dates.csv").open() as f:
            self.assertEqual(next(csv.DictReader(f))["Position"], "")

    def test_ai_windows_and_dimensions(self):
        self.assertEqual(self.fetch(), 0)
        ai = [p for p in self.requests if p.get("scope") == "generativeAi"]
        self.assertEqual({p["startDate"] for p in ai}, {"2026-05-18", "2026-05-19"})
        self.assertEqual({tuple(p["dimensions"]) for p in ai},
                         {("date",), ("country",), ("page",), ("device",)})
        for folder in ("current", "previous"):
            for name in ("dates", "countries", "pages", "devices"):
                with (self.root / folder / f"ai_{name}.csv").open() as f:
                    row = next(csv.DictReader(f))
                    self.assertEqual(row["CTR"], "20.00%")
                    self.assertFalse(row.get("Position"))
        self.assertEqual(self.fetch("discover"), 0)
        self.assertFalse(list(self.root.glob("*/ai_devices.csv")))
        self.assertEqual(self.fetch(end="2026-05-17"), 0)
        self.assertFalse(list(self.root.glob("*/ai_*.csv")))

    def test_ai_http_error_keeps_web(self):
        def fail_ai(request, timeout):
            if json.loads(request.data).get("scope") == "generativeAi":
                raise HTTPError(request.full_url, 400, "unavailable", {}, io.BytesIO())
            return self.respond(request, timeout)

        self.open.side_effect = fail_ai
        self.assertEqual(self.fetch(), 0)
        self.assertIn("HTTP 400", self.errors.getvalue())
        self.assertTrue((self.root / "current/queries.csv").exists())

    def test_multimodal_type(self):
        self.assertEqual(self.fetch("webMultimodal"), 0)
        for req in self.requests:
            self.assertEqual(req["type"], "webMultimodal")
            self.assertNotIn("searchType", req)

    def test_page_limit_warning(self):
        with patch.object(gsc, "ROW_LIMIT", 1), patch.object(gsc, "MAX_PAGES", 2):
            rows = gsc.query_api("example.test", "fake", ["date"], "2026-01-01", "2026-01-02", "web")
        self.assertEqual([p["startRow"] for p in self.requests], [0, 1])
        self.assertEqual(len(rows), 2)
        self.assertIn("limit", self.errors.getvalue())
        self.assertIn("date", self.errors.getvalue())

    def test_short_page_ends_fetch(self):
        self.open.side_effect = [io.BytesIO(b'{"rows":[{},{}]}'), io.BytesIO(b'{"rows":[{}]}')]
        with patch.object(gsc, "ROW_LIMIT", 2):
            rows = gsc.query_api("example.test", "fake", ["page"], "2026-01-01", "2026-01-02", "web")
        self.assertEqual(len(rows), 3)
        self.assertEqual(self.open.call_count, 2)
        self.assertFalse(self.errors.getvalue())
