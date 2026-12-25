"""The template's own checks, run as written: a search that could not run must read as `error`, never as `pass`."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

TEMPLATE = Path(__file__).resolve().parents[1] / "references" / "preflight-template.md"


def script(tmp_path: Path, pattern: str = r"eval\(") -> Path:
    block = re.search(r"## Script Structure\n\n```bash\n(.*?)\n```", TEMPLATE.read_text(encoding="utf-8"), re.S).group(1)
    parts = re.split(r"(?=^# =+\n# GROUP [A-Z]:)", block, flags=re.M)
    wanted = [parts[0]] + [p for p in parts if re.match(r"# =+\n# GROUP [AE]:", p)]
    text = "".join(wanted).replace("[PATTERN]", pattern).replace("--type [TYPE]", "--type py") + '\ncat "$RESULTS_FILE"\n'
    path = tmp_path / "preflight.sh"
    path.write_text(text, encoding="utf-8")
    return path


def run(path: Path, src: Path) -> dict[str, dict]:
    out = subprocess.run(["bash", str(path), str(src)], capture_output=True, text=True, check=False)
    assert out.returncode == 0, out.stderr
    return {r["id"]: r for r in map(json.loads, out.stdout.splitlines())}


@pytest.fixture
def src(tmp_path: Path) -> Path:
    d = tmp_path / "a folder"
    d.mkdir()
    (d / "ok.py").write_text("x = 1\n")
    return d


def test_clean_tree_passes(tmp_path, src):
    assert {k: v["status"] for k, v in run(script(tmp_path), src).items()} == {"SEC-01": "pass", "QUAL-01": "pass"}


def test_hits_are_reported_with_locations(tmp_path, src):
    (src / "bad.py").write_text("eval(x)\n" + "y = 1\n" * 400)
    out = run(script(tmp_path), src)
    assert out["SEC-01"]["status"] == "fail" and out["SEC-01"]["locations"] == [f"{src}/bad.py:1"]
    assert out["QUAL-01"]["count"] == 1 and out["QUAL-01"]["locations"] == [f"{src}/bad.py"]


def test_missing_folder_is_an_error(tmp_path):
    assert {v["status"] for v in run(script(tmp_path), tmp_path / "gone").values()} == {"error"}


def test_broken_pattern_is_an_error(tmp_path, src):
    assert run(script(tmp_path, r"eval("), src)["SEC-01"]["status"] == "error"
