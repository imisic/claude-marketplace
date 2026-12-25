"""Tests for seed-defects.py: what restore may reset, what plant writes, and which findings score. Throwaway repos under tmp_path only."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "seed-defects.py"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def tool(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)


def defect(did: str, snippet: list[str], line: int | None = 2) -> dict:
    seed = {"mode": "append", "snippet": snippet}
    if line is not None:
        seed["defect_line"] = line
    return {"id": did, "stack": "python", "category": f"cat-{did}", "severity": "high", "dimension": "quality",
            "target_ext": ".py", "recurrence": {"findings": 3, "files": 2, "run_dates": 2}, "description": "d", "seed": seed}


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    git(r, "config", "user.email", "t@t")
    git(r, "config", "user.name", "t")
    (r / "a.py").write_text("x = 1\n")
    git(r, "add", "-A")
    git(r, "commit", "-qm", "init")
    (r / "a.py").write_text("x = 2\n")
    git(r, "commit", "-qam", "second")
    git(r, "switch", "-qc", "benchmark/one")
    return r


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    path = tmp_path / "corpus.json"
    path.write_text(json.dumps({"schema": 1, "defects": [
        defect("d1", ["def one():", "    return 1"]), defect("d2", ["def two():", "    return 2"])]}))
    return path


def plant(repo: Path, corpus: Path, *extra: str) -> subprocess.CompletedProcess:
    return tool("--plant", "--repo", str(repo), "--corpus", str(corpus), "--target", "a.py", *extra)


def test_restore_refuses_on_another_branch(repo: Path, corpus: Path):
    """The state file belongs to the working tree, not the branch, so switching to an older clean main used to pass and get hard-reset."""
    assert plant(repo, corpus).returncode == 0
    git(repo, "switch", "-q", "main")
    git(repo, "reset", "-q", "--hard", "HEAD~1")
    before = git(repo, "rev-parse", "main")
    result = tool("--restore", "--repo", str(repo))
    assert result.returncode == 2 and "REFUSED" in result.stderr
    assert git(repo, "rev-parse", "main") == before


def test_restore_refuses_on_another_branch_at_the_planted_tip(repo: Path, corpus: Path):
    assert plant(repo, corpus).returncode == 0
    git(repo, "switch", "-qc", "keep-me")
    tip = git(repo, "rev-parse", "HEAD")
    assert tool("--restore", "--repo", str(repo)).returncode == 2
    assert git(repo, "rev-parse", "HEAD") == tip


def test_restore_refuses_when_planted_commits_were_rewritten(repo: Path, corpus: Path):
    assert plant(repo, corpus).returncode == 0
    message = git(repo, "log", "-1", "--format=%s")
    (repo / "mine.txt").write_text("real work\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--amend", "-m", message)
    result = tool("--restore", "--repo", str(repo))
    assert result.returncode == 2 and (repo / "mine.txt").exists()


def test_restore_resets_its_own_commits(repo: Path, corpus: Path):
    base = git(repo, "rev-parse", "HEAD")
    assert plant(repo, corpus).returncode == 0
    assert tool("--restore", "--repo", str(repo)).returncode == 0
    assert git(repo, "rev-parse", "HEAD") == base
    assert not (repo / ".git" / "seed-defects-state.json").exists()


def test_restore_after_a_manual_reset_only_drops_the_state(repo: Path, corpus: Path):
    base = git(repo, "rev-parse", "HEAD")
    assert plant(repo, corpus).returncode == 0
    git(repo, "reset", "-q", "--hard", base)
    assert tool("--restore", "--repo", str(repo)).returncode == 0
    assert git(repo, "rev-parse", "HEAD") == base


def test_commit_messages_do_not_name_the_defect(repo: Path, corpus: Path):
    assert plant(repo, corpus).returncode == 0
    log = git(repo, "log", "--format=%B", "main..HEAD")
    assert "cat-d1" not in log and "d1" not in log and "seed" not in log.lower() and "defect" not in log.lower()


@pytest.mark.parametrize("snippet,line", [([], None), (["def x():"], None), (["def x():"], 5), (["def x():"], 0)])
def test_unusable_snippet_is_skipped_before_anything_is_written(repo: Path, tmp_path: Path, snippet, line):
    """A draft corpus leaves snippets empty and promises that plant skips them. It used to commit the empty block, then crash without a state file."""
    path = tmp_path / "draft.json"
    path.write_text(json.dumps({"schema": 1, "defects": [defect("bad", snippet, line), defect("good", ["def g():", "    return 1"])]}))
    result = plant(repo, path)
    assert result.returncode == 0, result.stderr
    assert "SKIPPED bad" in result.stdout
    assert git(repo, "rev-list", "--count", "main..HEAD") == "1"
    assert tool("--restore", "--repo", str(repo)).returncode == 0


def test_all_snippets_unusable_writes_nothing(repo: Path, tmp_path: Path):
    path = tmp_path / "draft.json"
    path.write_text(json.dumps({"schema": 1, "defects": [defect("bad", [], None)]}))
    assert plant(repo, path).returncode == 2
    assert git(repo, "rev-list", "--count", "main..HEAD") == "0"
    assert git(repo, "status", "--porcelain") == ""


def score(repo: Path, tmp_path: Path, rows: list[dict], *extra: str) -> subprocess.CompletedProcess:
    path = tmp_path / "found.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return tool("--score", str(path), "--repo", str(repo), *extra)


def hit(repo: Path, did: str, **extra) -> dict:
    state = json.loads((repo / ".git" / "seed-defects-state.json").read_text())
    entry = next(e for e in state["planted"] if e["id"] == did)
    return {"file": entry["file"], "line": entry["defect_line"], "category": entry["category"], **extra}


@pytest.mark.parametrize("extra", [{"type": "resolution"}, {"disposition": "dismissed"}, {"whitelisted": True}, {"verdict": "REFUTED"}])
def test_only_confirmed_findings_score(repo: Path, corpus: Path, tmp_path: Path, extra):
    assert plant(repo, corpus).returncode == 0
    result = score(repo, tmp_path, [hit(repo, "d1", **extra)])
    assert "recall     0/2" in result.stdout, result.stdout


def test_run_id_selects_one_run(repo: Path, corpus: Path, tmp_path: Path):
    assert plant(repo, corpus).returncode == 0
    rows = [hit(repo, "d1", run_id="old"), hit(repo, "d2", run_id="new")]
    refused = score(repo, tmp_path, rows)
    assert refused.returncode == 2 and "old" in refused.stderr and "new" in refused.stderr
    picked = score(repo, tmp_path, rows, "--run-id", "new")
    assert "recall     1/2" in picked.stdout and "HIT     d2" in picked.stdout
    assert score(repo, tmp_path, rows, "--run-id", "typo").returncode == 2


def test_relaxed_match_shows_what_the_reviewer_said(repo: Path, corpus: Path, tmp_path: Path):
    """A finding on the right line about something else counts as a hit with --match file-line, so the reader needs to see it."""
    assert plant(repo, corpus).returncode == 0
    row = hit(repo, "d1", message="missing docstring")
    row["category"] = "docs"
    result = score(repo, tmp_path, [row], "--match", "file-line")
    assert "HIT     d1" in result.stdout and "docs: missing docstring" in result.stdout
