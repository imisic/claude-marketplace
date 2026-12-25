"""Tests for verify-rule-globs.js: rules for a list of files, bridge drift, and what a split stops covering. Throwaway repos only."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "verify-rule-globs.js"


def sh(cwd: Path, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, input=stdin, check=False)


def tool(repo: Path, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    return sh(repo, "node", str(SCRIPT), *args, stdin=stdin)


def write(repo: Path, rel: str, text: str = "x\n") -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    sh(tmp_path, "git", "init", "-q", "-b", "main")
    for f in ("app/a.php", "app/deep/b.php", "tests/a_test.php", "web/x.js"):
        write(tmp_path, f)
    write(tmp_path, ".claude/rules/always.md", "# always\n")
    # unquoted, quoted and wildcard paths in one file: the old shell check dropped the first and called the last a missing file
    write(tmp_path, ".claude/rules/php.md", '---\npaths:\n  - app/**/*.php\n  - "tests/*_test.php"\n---\n# php\n')
    write(tmp_path, ".claude/rules/web.md", "---\npaths:\n  - web/**\n---\n# web\n")
    sh(tmp_path, "git", "add", "-A")
    sh(tmp_path, "git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    return tmp_path


def test_rules_for_a_list_of_files(repo):
    out = json.loads(tool(repo, "--files-from", "-", "--json", stdin="app/a.php\napp/deep/b.php\nweb/x.js\n").stdout)
    by = {r["rule"]: r for r in out["rules"]}
    assert by["always.md"]["class"] == "always"
    assert by["php.md"]["files"] == ["app/a.php", "app/deep/b.php"] and by["web.md"]["files"] == ["web/x.js"]


def test_files_from_reads_the_scope_json(repo):
    write(repo, "scope.json", json.dumps({"mode": "range", "files": ["web/x.js"]}))
    out = json.loads(tool(repo, "--files-from", "scope.json", "--json").stdout)
    assert [r["rule"] for r in out["rules"]] == ["always.md", "web.md"]


def test_no_files_still_names_the_always_on_rules(repo):
    out = json.loads(tool(repo, "--files-from", "-", "--json", stdin="").stdout)
    assert [r["rule"] for r in out["rules"]] == ["always.md"]


BRIDGE = "# A\n<!-- CLAUDE-CODEX-BRIDGE START -->\n{}\n3. Read matching path-scoped rules:\n   - `.claude/rules/web.md`\n<!-- CLAUDE-CODEX-BRIDGE END -->\n- `.claude/rules/other.md`\n"


@pytest.mark.parametrize("intro", ["2. Read the always-on rule files before code changes:", "2. Read these always-on rules before the applicable task:"])
def test_bridge_wordings(repo, intro):
    write(repo, "AGENTS.md", BRIDGE.format(f"{intro}\n   - `.claude/rules/always.md`"))
    assert tool(repo, "--bridge").returncode == 0
    write(repo, "AGENTS.md", BRIDGE.format(f"{intro}\n   - `.claude/rules/php.md`\n   - `.claude/rules/gone.md`"))
    result = tool(repo, "--bridge", "--json")
    out = json.loads(result.stdout)
    assert result.returncode == 1
    assert out["named_but_scoped"] == ["php.md"] and out["named_but_missing"] == ["gone.md"] and out["not_named"] == ["always.md"]


def test_generic_bridge_names_nothing_and_cannot_drift(repo):
    write(repo, "AGENTS.md", BRIDGE.format("2. Read applicable always-on `.claude/rules/` before the task, when present."))
    result = tool(repo, "--bridge")
    assert result.returncode == 0 and "names no rule files" in result.stdout


def test_no_bridge_is_not_a_failure(repo):
    assert tool(repo, "--bridge").returncode == 0
    write(repo, "AGENTS.md", "# plain\n")
    assert "no CLAUDE-CODEX-BRIDGE block" in tool(repo, "--bridge").stdout


def test_split_that_drops_a_folder_is_named(repo):
    write(repo, ".claude/rules/php-app.md", "---\npaths:\n  - app/*.php\n---\n# app\n")
    write(repo, ".claude/rules/php-tests.md", "---\npaths:\n  - tests/**\n---\n# tests\n")
    (repo / ".claude/rules/php.md").unlink()
    result = tool(repo, "--split", "HEAD:.claude/rules/php.md", "--into", "php-app.md", "php-tests.md", "--json")
    out = json.loads(result.stdout)
    assert result.returncode == 1 and out["reached_before"] == 3 and out["lost"] == ["app/deep/b.php"]
    write(repo, ".claude/rules/php-app.md", "---\npaths:\n  - app/**\n---\n# app\n")
    assert tool(repo, "--split", "HEAD:.claude/rules/php.md", "--into", "php-app.md", "php-tests.md").returncode == 0


def test_split_into_an_always_on_file_loses_nothing(repo):
    assert tool(repo, "--split", "HEAD:.claude/rules/php.md", "--into", "always.md").returncode == 0


def test_split_needs_both_sides(repo):
    assert tool(repo, "--split", "HEAD:.claude/rules/php.md").returncode == 2
    assert tool(repo, "--split", "HEAD:.claude/rules/nope.md", "--into", "always.md").returncode == 2


def test_single_file_form_is_unchanged(repo):
    out = json.loads(tool(repo, "--for", "app/a.php", "--json").stdout)
    assert out["target"] == "app/a.php" and [r["rule"] for r in out["rules"]] == ["always.md", "php.md"]


IDS = SCRIPT.with_name("identifiers.sh")


def test_identifiers_lost_and_moved(tmp_path):
    write(tmp_path, "a.md", "Host 192.0.2.14, see src/core/engine.py, run `x --dry-run`, MAX_ROWS_TOTAL, since 2026-05-06, a ` stray.\n")
    saved = sh(tmp_path, "bash", str(IDS), "save", "a.md").stdout.strip()
    assert sh(tmp_path, "bash", str(IDS), "check", saved, "a.md").returncode == 0
    write(tmp_path, "a.md", "Host 192.0.2.14, run `x`, since 2026-05-06.\n")
    write(tmp_path, "b.md", "MAX_ROWS_TOTAL\n")
    result = sh(tmp_path, "bash", str(IDS), "check", saved, "a.md", "b.md")
    assert result.returncode == 1
    assert sorted(result.stdout.split("\n")[:-1]) == ["LOST: --dry-run", "LOST: /core/engine.py"]


def test_identifiers_refuse_to_pass_without_input(tmp_path):
    (tmp_path / "empty").mkdir()
    write(tmp_path, "a.md")
    for args in (["check", "empty", "a.md"], ["check", "gone", "a.md"], ["save"], ["save", "nope.md"], []):
        assert sh(tmp_path, "bash", str(IDS), *args).returncode == 2, args


def test_identifiers_sees_loss_in_a_rule_file(tmp_path):
    """The saved copy of a file under .claude/ is a dotfile, which rg skips unless told otherwise."""
    write(tmp_path, ".claude/rules/security.md", "Only from 192.0.2.7 and through HttpClient.php\n")
    saved = sh(tmp_path, "bash", str(IDS), "save", ".claude/rules/security.md").stdout.strip()
    write(tmp_path, ".claude/rules/security.md", "Only from the office.\n")
    result = sh(tmp_path, "bash", str(IDS), "check", saved, ".claude/rules/security.md")
    assert result.returncode == 1 and "LOST: 192.0.2.7" in result.stdout


def test_identifiers_finds_a_word_in_front_of_a_large_text(tmp_path):
    (tmp_path / "big.md").write_text("tokens.css\n" + "plain words here\n" * 40000)
    folder = sh(tmp_path, "bash", str(IDS), "save", "big.md").stdout.strip()
    r = sh(tmp_path, "bash", str(IDS), "check", folder, "big.md")
    assert r.returncode == 0, r.stdout
