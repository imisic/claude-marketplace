"""Tests for the v1 to v2 link rule in migrate-review-log-v2.py: a fix may close an earlier finding, never a later one."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("migrate", Path(__file__).resolve().parents[1] / "scripts" / "migrate-review-log-v2.py")
mig = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mig)


def finding(day, fid="f1"):
    return {"date": day, "skill": "x-review", "category": "c", "category_hash": "h", "file": "a.php", "message": "bug", "finding_id": fid}


def fix(day):
    return {"date": day, "skill": "x-fix", "category": "c", "category_hash": "h", "file": "a.php", "message": "FIXED: bug", "finding_id": "r1"}


def link(rows):
    out, _ = mig.migrate(rows)
    return next(r for r in out if r["type"] == "resolution").get("resolves")


def test_a_fix_never_links_to_a_later_finding():
    assert link([fix("2026-01-10"), finding("2026-03-01")]) is None


def test_the_only_earlier_finding_is_linked():
    assert link([finding("2026-01-05"), fix("2026-01-10"), finding("2026-03-01", "f2")]) == "f1"


def test_same_day_links():
    assert link([finding("2026-01-10"), fix("2026-01-10")]) == "f1"


def test_two_earlier_findings_stay_unlinked():
    assert link([finding("2026-01-05"), finding("2026-01-06", "f2"), fix("2026-01-10")]) is None


@pytest.mark.parametrize("finding_day,fix_day", [(None, "2026-01-10"), ("2026-01-05", None)])
def test_an_unknown_order_stays_unlinked(finding_day, fix_day):
    assert link([finding(finding_day), fix(fix_day)]) is None
