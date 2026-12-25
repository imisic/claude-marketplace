"""Tests for review_loop_health.py. Everything runs against synthetic trees under tmp_path; no real repo is read."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "review_loop_health.py"


def slug_hash(category: str) -> str:
    return hashlib.sha256(category.lower().encode()).hexdigest()[:16]


def finding(category: str, day: str | None, fid: str, file: str = "src/a.py", line: int = 1, **extra) -> dict:
    row = {"schema": 2, "type": "finding", "date": day, "finding_id": fid, "severity": "medium", "category": category,
           "file": file, "line": line, "message": f"m-{fid}", "category_hash": slug_hash(category), "disposition": "confirmed"}
    return {**row, **extra}


def fix(category: str, day: str, resolves: str | None = None, file: str = "src/a.py", action: str = "fixed", **extra) -> dict:
    row = {"schema": 2, "type": "resolution", "date": day, "finding_id": f"r-{category}-{day}-{resolves}", "category": category,
           "file": file, "category_hash": slug_hash(category), "action": action}
    if resolves:
        row["resolves"] = resolves
    return {**row, **extra}


def three(category: str, **extra) -> list[dict]:
    """A pattern that qualifies: three findings in three files over two dates."""
    return [finding(category, "2026-09-01", f"{category}-1", "a.py", **extra), finding(category, "2026-09-01", f"{category}-2", "b.py", **extra),
            finding(category, "2026-09-03", f"{category}-3", "c.py", **extra)]


def make(root: Path, rows: list[dict], archive: list[dict] | None = None, applied: str | None = None, rejected: str | None = None,
         aliases: str | None = None, unanswered: str | None = None, name: str = "demo") -> Path:
    reviews = root / "grp" / name / ".claude" / "reviews"
    reviews.mkdir(parents=True)
    dump = lambda items: "".join(json.dumps(r) + "\n" for r in items)  # noqa: E731
    (reviews / "review-issues.jsonl").write_text(dump(rows))
    if archive is not None:
        (reviews / "review-issues-archive.jsonl").write_text(dump(archive))
    if applied is not None:
        (reviews / "applied-learnings.md").write_text(applied)
    if rejected is not None:
        (reviews / "rejected-proposals.md").write_text(rejected)
    if unanswered is not None:
        (reviews / "unanswered-proposals.md").write_text(unanswered)
    if aliases is not None:
        (reviews / "slug-aliases.md").write_text(aliases)
    return root


def run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), *args], capture_output=True, text=True, check=False)


def info(root: Path, name: str = "demo") -> dict:
    return json.loads(run(root, "--repo", name, "--json").stdout)["repos"][0]


def patterns(root: Path, *args: str) -> dict[str, dict]:
    return {c["category"]: c for c in json.loads(run(root, "--repo", "demo", "--clusters", "--json", *args).stdout)}


def test_bar_is_three_findings_over_two_dates(tmp_path):
    rows = three("qualifies") + [finding("one-date", "2026-09-02", f"d{i}", f"{i}.py") for i in range(3)] + \
        [finding("too-few", "2026-09-01", "c1"), finding("too-few", "2026-09-02", "c2", "b.py")]
    found = patterns(make(tmp_path, rows))
    assert list(found) == ["qualifies"]
    c = found["qualifies"]
    assert (c["kind"], c["count"], c["dates"], c["files"], c["first"], c["last"]) == ("recurring", 3, 2, 3, "2026-09-01", "2026-09-03")
    assert c["finding_ids"] == ["qualifies-1", "qualifies-2", "qualifies-3"]
    assert info(tmp_path)["verdict"] == "OVERDUE"


def test_dismissed_findings_are_a_noisy_check_not_a_pattern(tmp_path):
    """One project read OVERDUE with five patterns, all of them findings the verifier had thrown out."""
    root = make(tmp_path, three("noise", disposition="dismissed"))
    data = info(root)
    assert data["verdict"] == "OK" and data["open_repairs"] == 0
    assert patterns(root)["noise"]["kind"] == "noisy"


def test_whitelisted_v1_row_counts_as_dismissed(tmp_path):
    rows = [{**r, "schema": 1, "whitelisted": True} for r in three("noise")]
    assert patterns(make(tmp_path, rows))["noise"]["kind"] == "noisy"


def test_fixing_every_case_does_not_hide_the_pattern(tmp_path):
    """One real project: 12 confirmed cases, each fixed, and the report never named the pattern."""
    rows = three("cache")
    rows += [fix("cache", r["date"], r["finding_id"], r["file"]) for r in rows]
    root = make(tmp_path, rows)
    assert info(root)["open_repairs"] == 0
    assert patterns(root)["cache"]["open"] == 0 and info(root)["verdict"] == "OVERDUE"


def test_archived_findings_count_once(tmp_path):
    rows = three("split")
    root = make(tmp_path, rows[2:], archive=rows)
    c = patterns(root)["split"]
    assert c["count"] == 3 and info(root)["findings"] == 3


def test_same_place_seen_again_is_one_case_until_fixed(tmp_path):
    again = [finding("dup", d, f"i{n}", "a.py", 7) for n, d in enumerate(["2026-09-01", "2026-09-02", "2026-09-03"])]
    root = make(tmp_path, again)
    assert patterns(root, "--all") == {}
    back = [again[0], fix("dup", "2026-09-01", "i0"), again[1], fix("dup", "2026-09-02", "i1"), again[2]]
    assert patterns(make(tmp_path / "x", back), "--all")["dup"]["count"] == 3


def test_a_linked_fix_closes_only_the_finding_it_names(tmp_path):
    rows = [finding("k", "2026-09-01", "one", line=1), finding("k", "2026-09-01", "two", line=50), fix("k", "2026-09-02", "one")]
    assert info(make(tmp_path, rows))["open_repairs"] == 1


def test_an_unlinked_fix_falls_back_to_category_and_file(tmp_path):
    rows = [finding("k", "2026-09-01", "one"), finding("k", "2026-09-05", "later", line=9), fix("k", "2026-09-02")]
    assert info(make(tmp_path, rows))["open_repairs"] == 1


def test_only_covered_counts_as_prevention(tmp_path):
    rows = three("k")
    assert patterns(make(tmp_path / "a", rows + [fix("k", "2026-09-02", "k-1")]))["k"]["prevented"] is None
    c = patterns(make(tmp_path / "b", rows + [fix("k", "2026-09-02", "k-1", action="covered")]))["k"]
    assert c["prevented"] == "2026-09-02" and c["fresh"] == 1


def test_ledger_entry_names_the_prevention_by_hash_or_slug(tmp_path):
    rows = three("k")
    for i, name in enumerate([slug_hash("k")[:8], "k"]):
        c = patterns(make(tmp_path / str(i), rows, applied=f"# Applied\n\n### 2026-09-02: [cluster {name}] rule added\n"))["k"]
        assert c["prevented"] == "2026-09-02" and c["fresh"] == 1
    table = "| Date | Cluster | Target | Note |\n|-|-|-|-|\n| 2026-09-02 | `k` | x | y |\n"
    assert patterns(make(tmp_path / "t", rows, applied=table))["k"]["prevented"] == "2026-09-02"


def test_nothing_new_since_the_last_learning_is_ok(tmp_path):
    root = make(tmp_path, three("k"), applied="### 2026-09-03: pass notes (no change)\n")
    assert info(root)["verdict"] == "OK"
    assert patterns(root) == {} and patterns(root, "--all")["k"]["fresh"] == 0


def test_a_new_case_since_the_last_learning_is_overdue(tmp_path):
    root = make(tmp_path, three("k"), applied="### 2026-09-02: pass notes (no change)\n")
    assert info(root)["verdict"] == "OVERDUE" and patterns(root)["k"]["fresh"] == 1


def test_a_rejected_pattern_needs_three_new_cases(tmp_path):
    ledger = "### 2026-09-02: [cluster k] no\n"
    root = make(tmp_path / "a", three("k"), rejected=ledger)
    assert info(root)["verdict"] == "OK" and patterns(root, "--all")["k"]["rejected"] == "2026-09-02"
    more = three("k") + [finding("k", "2026-09-04", "x1", "d.py"), finding("k", "2026-09-05", "x2", "e.py")]
    assert info(make(tmp_path / "b", more, rejected=ledger))["verdict"] == "OVERDUE"


def test_undated_log_is_unknown_not_ok(tmp_path):
    rows = [finding("k", None, f"u{i}", f"{i}.py") for i in range(4)]
    data = info(make(tmp_path, rows))
    assert data["verdict"] == "UNKNOWN" and "4 of 4" in data["reason"]


def test_approved_aliases_merge_before_counting(tmp_path):
    rows = [finding("a-slug", "2026-09-01", "1"), finding("b-slug", "2026-09-02", "2", "b.py"), finding("c-slug", "2026-09-03", "3", "c.py")]
    assert patterns(make(tmp_path / "a", rows)) == {}
    merged = patterns(make(tmp_path / "b", rows, aliases="# Slug aliases\n\n## Merged\n- `a-slug` <- `b-slug`, `c-slug` (2026-09-13, the `my-review` table)\n\n## Keep separate\n- `a-slug` vs `d-slug` (different)\n"))
    assert merged["a-slug"]["count"] == 3 and merged["a-slug"]["slugs"] == ["a-slug", "b-slug", "c-slug"]


def test_ledger_names_the_cluster_in_its_heading_or_below_it(tmp_path):
    heading = "### 2026-09-10: [clusters other-one, k] Two gaps\n"
    below = "### 2026-09-10: [P-1] A title\n\n**Cluster:** `older-name` / `k`: 3 findings in `app/x.php`\n"
    for i, ledger in enumerate((heading, below)):
        found = patterns(make(tmp_path / str(i), three("k") + [finding("k", "2026-09-20", "n", "n.py")], applied=ledger))
        assert found["k"]["prevented"] == "2026-09-10" and found["k"]["fresh"] == 1


def test_loose_lists_what_stays_under_the_bar(tmp_path):
    rows = three("k") + [finding("alone", "2026-09-04", "z", "z.py")]
    out = json.loads(run(make(tmp_path, rows), "--repo", "demo", "--loose", "--json").stdout)
    assert [(c["category"], c["count"], c["example"]) for c in out] == [("alone", 1, "m-z")]


def test_v1_log_reads_fixed_rows_as_fixes(tmp_path):
    rows = [{"date": f"2026-08-0{i}", "skill": "old-review", "category": "legacy", "file": f"{i}.php", "message": "a"} for i in (1, 2, 3)]
    rows.append({"date": "2026-08-04", "skill": "old-fix", "category": "legacy", "file": "1.php", "message": "FIXED: done"})
    root = make(tmp_path, rows)
    data = info(root)
    assert (data["schema"], data["findings"], data["resolutions"], data["open_repairs"]) == ("v1", 3, 1, 2)
    assert patterns(root)["legacy"]["count"] == 3


def test_table_counts_match_the_cluster_list(tmp_path):
    root = make(tmp_path, three("a") + three("b") + three("n", disposition="dismissed"))
    table = run(root).stdout.splitlines()
    row = dict(zip(table[0].split(), next(line for line in table if line.startswith("demo ")).split()))
    listed = json.loads(run(root, "--repo", "demo", "--clusters", "--json").stdout)
    assert int(row["NEW"]) == sum(c["kind"] == "recurring" for c in listed) == 2
    assert int(row["NOISY"]) == sum(c["kind"] == "noisy" for c in listed) == 1


def test_exit_zero_when_there_is_nothing_to_say(tmp_path):
    root = make(tmp_path, [finding("solo", "2026-09-01", "s1")])
    result = run(root, "--repo", "demo", "--clusters")
    assert result.returncode == 0 and result.stdout.splitlines()[-1] == "(nothing qualifies)"
    assert run(root, "--clusters").stdout.startswith("no OVERDUE repo under")
    assert run(root, "--repo", "nope").stdout.startswith("no repo named 'nope'")
    assert run(root, "--repo", "nope").returncode == 0


def test_detail_view_keeps_the_verdict_line_the_hook_reads(tmp_path):
    lines = run(make(tmp_path, three("k")), "--repo", "demo").stdout.splitlines()
    assert any(line.strip().startswith("verdict") and "OVERDUE" in line for line in lines)


def test_an_unanswered_proposal_stays_on_the_list(tmp_path):
    """Approving one proposal used to move the cutoff for all of them, so the ones left open vanished."""
    applied = "# Applied\n\n### 2026-09-10: [cluster answered] done\n"
    root = make(tmp_path / "a", three("answered") + three("waiting"), applied=applied)
    assert patterns(root) == {}
    root = make(tmp_path / "b", three("answered") + three("waiting"), applied=applied, unanswered="### 2026-09-10: [cluster waiting] page x\n")
    assert list(patterns(root)) == ["waiting"] and info(root)["verdict"] == "OVERDUE"


def test_since_limits_the_cases_that_count(tmp_path):
    root = make(tmp_path, three("old") + [finding("old", "2026-12-01", "n")])
    assert patterns(root)["old"]["count"] == 4
    assert patterns(root, "--since", "2026-09-02") == {}
    assert run(root, "--since", "last week").returncode == 2


def test_a_path_reads_that_directory_only(tmp_path):
    make(tmp_path / "real", three("k"))
    copy = tmp_path / "scratch" / "demo"
    (copy / ".claude").mkdir(parents=True)
    root = tmp_path / "real"
    assert json.loads(run(root, "--repo", str(copy), "--json").stdout)["repos"][0]["verdict"] == "NO-CAPTURE"
    assert run(root, "--repo", str(tmp_path / "nowhere" / "demo")).stdout.startswith("no .claude/ directory in")


def test_a_log_whose_rows_are_all_archived_still_counts(tmp_path):
    assert info(make(tmp_path, [], archive=three("k")))["verdict"] == "OVERDUE"


def test_undated_rows_do_not_hide_a_pattern_inside_the_window(tmp_path):
    rows = three("k") + [finding("old", None, f"u{i}", f"u{i}.py") for i in range(4)]
    out = json.loads(run(make(tmp_path, rows), "--repo", "demo", "--since", "2026-08-01", "--json").stdout)["repos"][0]
    assert (out["verdict"], out["findings"]) == ("OVERDUE", 3)
    assert json.loads(run(tmp_path, "--repo", "demo", "--since", "2026-11-01", "--json").stdout)["repos"][0]["verdict"] == "UNKNOWN"


def test_a_rejection_keeps_its_bar_after_a_later_unrelated_learning(tmp_path):
    late = [finding("k", f"2026-12-{d}", f"late-{d}", f"late{d}.py") for d in ("15", "16", "17")]
    ledgers = {"applied": "## 2026-12-10: other `other`\n", "rejected": "### 2026-12-05: [cluster k] no\n"}
    make(tmp_path / "one", three("k") + late[:1], **ledgers)
    make(tmp_path / "three", three("k") + late, **ledgers)
    assert not patterns(tmp_path / "one", "--all")["k"]["needs_attention"]
    assert patterns(tmp_path / "three", "--all")["k"]["needs_attention"]
