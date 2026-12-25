#!/usr/bin/env python3
"""Roll-up across repos of review-capture health: who is capturing findings, and which patterns keep coming back without becoming a rule or a check.

Three questions, counted apart because one number answered none of them:
  open repairs        confirmed findings with no fix recorded (a fix nobody logged still shows here)
  recurring patterns  confirmed findings of one category, fixed or not, active log plus archives. Repairing a case does not prevent the next one, so a fix never removes a pattern.
  noisy checks        findings of one category the verifier or the owner dismissed: evidence for narrowing a check, never for a new rule

A pattern needs attention when it has a new case since the last learning pass or since the rule that was meant to stop it. Those are the NEW column, the OVERDUE verdict and the --clusters list; --all adds the quiet ones.

Stdlib only and read-only on purpose: it has to run on any machine you work on, including one where the repo's own tooling is not installed, and it is meant to be safe to call from a nudge or a cron line.

The v1 fallbacks are copied from scripts/migrate-review-log-v2.py. If the two disagree about what counts as a resolution row, this report contradicts the migration that produced the rows.

Usage:
    review_loop_health.py                   # table of all repos, worst first
    review_loop_health.py --repo NAME       # one repo in detail
    review_loop_health.py --repo NAME --clusters [--all] [--json]   # the patterns a-self-learner judges
    review_loop_health.py --repo NAME --loose [--json]              # categories under the bar, to spot one pattern filed under several names
    review_loop_health.py --clusters        # the patterns of every OVERDUE repo
    review_loop_health.py --json            # everything, machine-readable
    review_loop_health.py --root ~/work     # scan somewhere else
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

# Copied from migrate-review-log-v2.py. Two independent v1 conventions grew up in the wild: one project's fix skill prefixes the message, and any *-fix skill appending to the same log marks itself by name.
FIXED_PREFIXES = ("fixed:", "fix:", "resolved:")

# A cluster a-self-learner would act on: enough repeats, and spread over more than one review day so a single noisy run cannot manufacture one.
CLUSTER_MIN_FINDINGS = 3
CLUSTER_MIN_DATES = 2

STAMP = "rules-optimizer: audited"
INJ_CHECK = re.compile(r"INJ-\d")
# applied-learnings.md has two shapes in the wild: dated headings and a markdown table. Counting only headings reports a table-shaped file's entries as 0.
LEARN_HEADING = re.compile(r"^#{2,6}\s+(\d{4}-\d{2}-\d{2})")
LEARN_TABLE_ROW = re.compile(r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|")
# What an entry is about: `[cluster <hash or slug>]` or `[clusters a, b]` in a heading, the first backticked name in a table row.
LEDGER_CLUSTER = re.compile(r"\[clusters? ([^\]]+)\]")
LEDGER_TABLE_NAME = re.compile(r"^\|[^|]*\|\s*`([^`]+)`")
SLUG_IN_CODE = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)*)`")


def is_resolution_v1(row: dict) -> bool:
    msg = str(row.get("message") or "").strip().lower()
    if msg.startswith(FIXED_PREFIXES):
        return True
    skill = str(row.get("skill") or "").lower()
    return skill.endswith("-fix") or skill.endswith("_fix")


def is_resolution(row: dict) -> bool:
    """v2 says so explicitly; v1 has to be inferred."""
    if row.get("schema") == 2:
        return str(row.get("type") or "").lower() == "resolution"
    return is_resolution_v1(row)


def read_jsonl(path: Path) -> tuple[list[dict], list[int], str | None]:
    """Return (rows, malformed_line_numbers, read_error). A bad line is skipped and counted, never fatal."""
    rows: list[dict] = []
    malformed: list[int] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return rows, malformed, f"unreadable: {exc.strerror or exc}"
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            malformed.append(lineno)
            continue
        # A bare list or string is syntactically valid JSON but not a finding row.
        if isinstance(obj, dict):
            rows.append(obj)
        else:
            malformed.append(lineno)
    return rows, malformed, None


def read_text_or_note(path: Path, notes: list[str]) -> str:
    """Content scans must never abort the run for the other repos. A root:root file left behind by a sudo-cp is a common trap, so an unreadable file is reported and skipped."""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        notes.append(f"unreadable, skipped: {path} ({exc.strerror or exc})")
        return ""


def parse_ledger(path: Path) -> tuple[list[tuple[str, str]], str | None]:
    """Return ([(date, cluster name or "")], note) from applied-learnings.md or rejected-proposals.md. A file with a header and no entries is a stub, which is not a run."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [], f"{path.name} unreadable: {exc.strerror or exc}"
    entries: list[tuple[str, str]] = []
    day = ""
    for line in text.splitlines():
        line = line.strip()
        match = LEARN_HEADING.match(line) or LEARN_TABLE_ROW.match(line)
        if match:
            day = match.group(1)
            group = LEDGER_CLUSTER.search(line) or LEDGER_TABLE_NAME.match(line)
            names = [n.strip().lower() for n in group.group(1).split(",")] if group else [""]
            entries.extend((day, n) for n in names)
        elif day and line.startswith("**Cluster"):
            # Older entries number their heading ([P-1]) and name the pattern on the line below it.
            entries.extend((day, n) for n in SLUG_IN_CODE.findall(line))
    return sorted(entries), None if entries else f"{path.name} present but holds no dated entries (stub)"


def valid_date(value: str) -> bool:
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except (ValueError, TypeError):
        return False


def days_since(day: str | None, today: date) -> int | None:
    if not day or not valid_date(day):
        return None
    return (today - datetime.strptime(day, "%Y-%m-%d").date()).days


def glob_files(root: Path, patterns: tuple[str, ...]) -> list[Path]:
    found: list[Path] = []
    for pattern in patterns:
        try:
            found.extend(p for p in root.glob(pattern) if p.is_file())
        except OSError:
            continue
    # `**/*.sh` also matches the directory's own files, so the two patterns overlap. The callers set-dedupe by name, but an unreadable file would otherwise be reported once per pattern.
    return sorted(set(found))


def day_of(row: dict) -> str:
    day = str(row.get("date") or "")
    return day if valid_date(day) else ""


def newest(*days: str | None) -> str | None:
    return max((d for d in days if d), default=None)


def is_dismissed(row: dict, dismissed_ids: set[str]) -> bool:
    return row.get("whitelisted") is True or str(row.get("disposition") or "").lower() == "dismissed" or str(row.get("finding_id")) in dismissed_ids


class Log:
    """One repo's rows, active log and archives together: a finding moved to the archive after its fix still happened."""

    def __init__(self, rows: list[dict], aliases: dict[str, str]):
        self.aliases = aliases
        unique: dict[str, dict] = {}
        for i, row in enumerate(rows):
            unique.setdefault(str(row.get("finding_id") or f"row-{i}"), row)
        rows = list(unique.values())
        self.findings = [r for r in rows if not is_resolution(r)]
        self.resolutions = [r for r in rows if is_resolution(r)]
        self.linked = {str(r["resolves"]): r for r in self.resolutions if r.get("resolves")}
        # A linked resolution closes the finding it names and nothing else. Only an unlinked one falls back to category and file.
        self.unlinked: dict[tuple[str, str], str] = {}
        for row in self.resolutions:
            if not row.get("resolves"):
                pair = (self.category(row), str(row.get("file")))
                self.unlinked[pair] = max(self.unlinked.get(pair, ""), day_of(row))
        gone = {i for i, r in self.linked.items() if str(r.get("action") or "").lower() == "dismissed"}
        self.dismissed = [r for r in self.findings if is_dismissed(r, gone)]
        self.confirmed = [r for r in self.findings if not is_dismissed(r, gone)]

    def category(self, row: dict) -> str:
        slug = str(row.get("category") or "(uncategorized)")
        return self.aliases.get(slug, slug)

    def closed_on(self, row: dict) -> str | None:
        """Date the finding was closed, "" when closed on an unknown date, None while open."""
        link = self.linked.get(str(row.get("finding_id")))
        if link:
            return day_of(link)
        if row.get("processed_by") or row.get("processed_date") or row.get("covered_by"):
            return str(row.get("processed_date") or day_of(row))
        pair = (self.category(row), str(row.get("file")))
        if pair not in self.unlinked:
            return None
        fixed, found = self.unlinked[pair], day_of(row)
        # An undated row on either side leaves the order untestable, so the bare pair match stands. A finding logged after its own fix came back and stays open.
        return fixed if not fixed or not found or found <= fixed else None

    def cases(self) -> dict[str, list[list[dict]]]:
        """Confirmed findings per category, each defect once: the same place reported again before a fix is another look at one case."""
        places: dict[tuple, list[list[dict]]] = defaultdict(list)
        for row in sorted(self.confirmed, key=day_of):
            seen = places[(self.category(row), str(row.get("file")), row.get("line") or str(row.get("message")))]
            closed = [c for c in (self.closed_on(r) for r in seen[-1]) if c is not None] if seen else []
            if seen and not (closed and min(closed) <= (day_of(row) or "9999")):
                seen[-1].append(row)
            else:
                seen.append([row])
        out: dict[str, list[list[dict]]] = defaultdict(list)
        for (category, *_), found in places.items():
            out[category].extend(found)
        return out

    def slugs(self, category: str) -> list[str]:
        return sorted({category, *(a for a, target in self.aliases.items() if target == category)})


def ledger_date(entries: list[tuple[str, str]], slugs: list[str]) -> str | None:
    """Newest entry naming the category, by slug or by hash prefix (eight characters or more)."""
    hashes = [hashlib.sha256(s.lower().encode("utf-8")).hexdigest()[:16] for s in slugs]
    names = {s.lower() for s in slugs}
    return newest(*(day for day, name in entries if name in names or (len(name) >= 8 and any(h.startswith(name) for h in hashes))))


def describe(log: Log, kind: str, category: str, cases: list[list[dict]], applied: list, rejected: list, unanswered: list) -> dict:
    slugs = log.slugs(category)
    waiting_for_answer = ledger_date(unanswered, slugs) is not None
    # An individual repair is not prevention. Only a rule or check recorded as covering the pattern starts the clock for "it came back anyway".
    covered = [day_of(r) for r in log.resolutions if r.get("action") == "covered" and log.category(r) == category]
    prevented = newest(*covered, ledger_date(applied, slugs))
    refused = ledger_date(rejected, slugs)
    # A pass settles every pattern it showed, except one whose proposal the user hasn't answered yet.
    since = newest(None if waiting_for_answer else applied[-1][0] if applied else None, prevented, refused)
    days = [day_of(c[0]) for c in cases]
    dated = sorted(d for d in days if d)
    fresh = sum(1 for d in days if since is None or d > since)
    # A declined proposal comes back only on new evidence that would qualify by itself, counted from the refusal and not from a later pass over other patterns.
    declined = refused is not None and (prevented is None or refused >= prevented)
    enough = sum(1 for d in days if d > refused) >= CLUSTER_MIN_FINDINGS if declined else True
    return {
        "kind": kind, "category": category, "slugs": slugs, "count": len(cases), "dates": len(set(dated)),
        "first": dated[0] if dated else None, "last": dated[-1] if dated else None,
        "files": len({str(c[0].get("file") or "") for c in cases}),
        "open": sum(1 for c in cases if all(log.closed_on(r) is None for r in c)) if kind == "recurring" else 0,
        "fresh": fresh, "prevented": prevented, "rejected": refused,
        "needs_attention": fresh > 0 and enough,
        "example": str(cases[-1][-1].get("message") or ""),
        "finding_ids": [str(c[0]["finding_id"]) for c in cases if c[0].get("finding_id")],
    }


def build_patterns(log: Log, applied: list, rejected: list, unanswered: list) -> tuple[list[dict], list[dict]]:
    """Return (patterns over the bar, categories under it). The one definition every view reads, so the skill judges the same list the table counted."""
    noisy: dict[str, list[list[dict]]] = defaultdict(list)
    for row in log.dismissed:
        noisy[log.category(row)].append([row])  # not folded: every repeat dismissal cost another check
    over, under = [], []
    for kind, groups in (("recurring", log.cases()), ("noisy", noisy)):
        for category, cases in groups.items():
            item = describe(log, kind, category, cases, applied, rejected, unanswered)
            (over if item["count"] >= CLUSTER_MIN_FINDINGS and item["dates"] >= CLUSTER_MIN_DATES else under).append(item)
    order = lambda c: (c["kind"] != "recurring", -c["fresh"], -c["count"], c["category"])  # noqa: E731
    return sorted(over, key=order), sorted((c for c in under if c["kind"] == "recurring"), key=lambda c: c["category"])


def scan_repo(repo: Path, today: date, since: str = "") -> dict:
    claude = repo / ".claude"
    log = claude / "reviews" / "review-issues.jsonl"
    notes: list[str] = []

    review_skills = sorted(
        p.name for p in (claude / "skills").glob("*") if p.is_dir() and "review" in p.name.lower()
    ) if (claude / "skills").is_dir() else []

    # Some projects call the check script review-metrics.sh, so match on content and never on filename.
    inj_files = [p.name for p in glob_files(claude / "scripts", ("*.sh", "**/*.sh"))
                 if INJ_CHECK.search(read_text_or_note(p, notes))]
    stamp_files = [p.name for p in glob_files(claude / "rules", ("*.md", "**/*.md"))
                   if STAMP in read_text_or_note(p, notes)]

    applied, rejected, unanswered = [], [], []
    for name, target in (("applied-learnings.md", applied), ("rejected-proposals.md", rejected), ("unanswered-proposals.md", unanswered)):
        if (claude / "reviews" / name).is_file():
            entries, note = parse_ledger(claude / "reviews" / name)
            target.extend(entries)
            if note and target is applied:
                notes.append(note)
    learn_dates = [day for day, _ in applied]

    info = {
        "repo": repo.name,
        "path": str(repo),
        "group": repo.parent.name,
        "has_log": log.is_file(),
        "schema": "-",
        "findings": 0,
        "resolutions": 0,
        "open_repairs": 0,
        "malformed": 0,
        "runs": 0,
        "last_review": None,
        "last_learn": learn_dates[-1] if learn_dates else None,
        "first_learn": learn_dates[0] if learn_dates else None,
        "learn_entries": len(learn_dates),
        "days_since_review": None,
        "days_since_learn": days_since(learn_dates[-1] if learn_dates else None, today),
        "review_skills": review_skills,
        "inj_files": sorted(set(inj_files)),
        "optimizer_stamp_files": sorted(set(stamp_files)),
        "clusters": [],
        "under_the_bar": [],
        "verdict": "NO-CAPTURE",
        "reason": "",
        "notes": notes,
    }

    # The archive counts as much as the active log: a project that moved its last finding there still has its history.
    archives = sorted((claude / "reviews").glob("review-issues-archive*.jsonl"))
    if not log.is_file() and not archives:
        info["reason"] = "no .claude/reviews/review-issues.jsonl"
        return info

    rows: list[dict] = []
    for path in ([log] if log.is_file() else []) + archives:
        more, bad, error = read_jsonl(path)
        rows.extend(more)
        if path == log:
            info["malformed"] = len(bad)
            if error:
                notes.append(error)
                info["reason"] = error
                return info
        if error or bad:
            notes.append(f"{path.name}: {error or f'{len(bad)} malformed line(s) skipped at {bad[:5]}'}")
    if not rows:
        info["reason"] = "review log present but empty"
        notes.append("review log present but holds no rows")
        return info

    seen_schemas = {2 if row.get("schema") == 2 else 1 for row in rows}
    info["schema"] = {frozenset({1}): "v1", frozenset({2}): "v2"}.get(frozenset(seen_schemas), "MIXED")

    aliases: dict[str, str] = {}
    alias_file = claude / "reviews" / "slug-aliases.md"
    if alias_file.is_file():
        # Only "- `kept` <- `other`, `other`" lines merge; the note in brackets and the "Keep separate" list do not.
        for kept, others in re.findall(r"^- `([a-z0-9-]+)` <- ([^(\n]+)", read_text_or_note(alias_file, notes), re.M):
            aliases.update(dict.fromkeys(SLUG_IN_CODE.findall(others), kept))

    log_rows = Log(rows, aliases)
    findings = log_rows.findings
    review_dates = sorted(d for d in map(day_of, findings) if d)
    info["last_review"] = review_dates[-1] if review_dates else None
    info["days_since_review"] = days_since(info["last_review"], today)
    undated = len(findings) - len(review_dates)
    if undated:
        notes.append(f"{undated} finding row(s) carry no usable date" + (", left out of the window" if since else ""))
    if since:
        # Every number below describes the window, the verdict too. Undated rows can't be in it, but a window with nothing else in it stays unknown.
        in_window = lambda rs: [r for r in rs if day_of(r) >= since]  # noqa: E731
        log_rows.confirmed, log_rows.dismissed, findings = in_window(log_rows.confirmed), in_window(log_rows.dismissed), in_window(findings)
        undated = 0 if findings else undated
    info["findings"] = len(findings)
    info["resolutions"] = len(log_rows.resolutions)
    info["runs"] = len({str(r.get("run_id")) for r in rows if r.get("run_id")})

    info["open_repairs"] = sum(1 for r in log_rows.confirmed if log_rows.closed_on(r) is None)
    info["clusters"], info["under_the_bar"] = build_patterns(log_rows, applied, rejected, unanswered)
    waiting = [c for c in info["clusters"] if c["kind"] == "recurring" and c["needs_attention"]]
    noisy = [c for c in info["clusters"] if c["kind"] == "noisy" and c["needs_attention"]]
    noise = f"; {len(noisy)} noisy check(s) to narrow" if noisy else ""

    if undated and undated * 2 >= len(findings):
        info["verdict"] = "UNKNOWN"
        info["reason"] = f"{undated} of {len(log_rows.findings)} findings carry no date, so what recurs cannot be told"
    elif waiting:
        info["verdict"] = "OVERDUE"
        since = f"since the last learning on {info['last_learn']}" if info["last_learn"] else "and a-self-learner never ran"
        back = sum(1 for c in waiting if c["prevented"])
        info["reason"] = f"{len(waiting)} recurring pattern(s) with new cases {since}" + (f", {back} of them despite a rule or check" if back else "") + noise
    else:
        info["verdict"] = "OK"
        info["reason"] = "no recurring pattern has a new case" + (f" since {info['last_learn']}" if info["last_learn"] else "") + noise
    return info


def find_repos(root: Path) -> list[Path]:
    # A projects root often nests one level of grouping folders, but --root pointed straight at one group should still work rather than silently reporting nothing.
    seen: dict[Path, None] = {}
    for pattern in ("*", "*/*"):
        try:
            candidates = sorted(root.glob(pattern))
        except OSError:
            continue
        for path in candidates:
            if path.is_dir() and (path / ".claude").is_dir():
                seen.setdefault(path.resolve(), None)
    return list(seen)


def attention(info: dict, kind: str) -> int:
    return sum(1 for c in info["clusters"] if c["kind"] == kind and c["needs_attention"])


def sort_key(info: dict) -> tuple:
    # Worst first. A repo that reviews but never learns outranks one that never captured; a repo with no log but a review skill installed is a live gap, while one with neither is simply not in the loop yet.
    if info["verdict"] == "OVERDUE":
        rank = 0
    elif info["verdict"] == "UNKNOWN" or (info["verdict"] == "NO-CAPTURE" and info["review_skills"]):
        rank = 1
    elif info["verdict"] == "NO-CAPTURE":
        rank = 3
    else:
        rank = 2
    return (rank, -attention(info, "recurring"), -(info["days_since_learn"] or 0), info["repo"].lower())


def flag(value) -> str:
    return "yes" if value else "no"


def print_aligned(rows: list[tuple[str, ...]]) -> None:
    """Header row first; a dash rule follows it, then the data rows."""
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    for index, row in enumerate(rows):
        print("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip())
        if index == 0:
            print("  ".join("-" * w for w in widths))


def print_clusters(clusters: list[dict]) -> None:
    if not clusters:
        print("(nothing qualifies)")
        return
    rows = [("KIND", "CATEGORY", "COUNT", "NEW", "OPEN", "DATES", "FIRST", "LAST", "FILES", "PREVENTED", "REJECTED")]
    for c in clusters:
        rows.append((c["kind"], c["category"], str(c["count"]), str(c["fresh"]), str(c["open"]), str(c["dates"]), c["first"] or "-",
                     c["last"] or "-", str(c["files"]), c["prevented"] or "-", c["rejected"] or "-"))
    print_aligned(rows)


def print_table(reports: list[dict]) -> None:
    header = ("REPO", "VERDICT", "SCHEMA", "FIND", "FIXES", "OPEN", "RECUR", "NEW", "NOISY",
              "LAST-REVIEW", "LAST-LEARN", "AGE", "SKILL", "INJ", "STAMP")
    rows = [header]
    for r in reports:
        age = r["days_since_learn"]
        rows.append((
            r["repo"], r["verdict"], r["schema"], str(r["findings"]), str(r["resolutions"]),
            str(r["open_repairs"]), str(sum(c["kind"] == "recurring" for c in r["clusters"])),
            str(attention(r, "recurring")), str(attention(r, "noisy")),
            r["last_review"] or "-", r["last_learn"] or "never",
            f"{age}d" if age is not None else "-",
            flag(r["review_skills"]), flag(r["inj_files"]), flag(r["optimizer_stamp_files"]),
        ))
    print_aligned(rows)
    print()
    print(f"{len(reports)} repo(s) with .claude/. OPEN: confirmed findings with no fix recorded. RECUR: categories with >={CLUSTER_MIN_FINDINGS} confirmed cases "
          f"over >={CLUSTER_MIN_DATES} dates, fixed or not. NEW: those with a case since the last learning. NOISY: the same bar for dismissed findings. "
          "AGE is days since the last applied learning.")
    overdue = [r for r in reports if r["verdict"] == "OVERDUE"]
    if overdue:
        print()
        print("OVERDUE:")
        for r in overdue:
            print(f"  {r['repo']}: {r['reason']}")
            for c in [c for c in r["clusters"] if c["needs_attention"] and c["kind"] == "recurring"][:3]:
                print(f"      {c['fresh']:>4} new of {c['count']:>3} x {c['category']} ({c['first']} to {c['last']})")
    notes = [(r["repo"], n) for r in reports for n in r["notes"]]
    if notes:
        print()
        print("Notes:")
        for repo, note in notes:
            print(f"  {repo}: {note}")


def print_detail(r: dict) -> None:
    print(f"{r['repo']}  ({r['path']})")
    print(f"  verdict          {r['verdict']}  {r['reason']}")
    print(f"  capture schema   {r['schema']}")
    print(f"  findings         {r['findings']}  ({r['open_repairs']} with no fix recorded, {r['resolutions']} fix rows)")
    print(f"  runs             {r['runs']}")
    print(f"  malformed lines  {r['malformed']}")
    print(f"  last review      {r['last_review'] or '-'}"
          + (f"  ({r['days_since_review']}d ago)" if r["days_since_review"] is not None else ""))
    print(f"  last learning    {r['last_learn'] or 'never'}"
          + (f"  ({r['days_since_learn']}d ago)" if r["days_since_learn"] is not None else ""))
    print(f"  learn entries    {r['learn_entries']}"
          + (f"  ({r['first_learn']} to {r['last_learn']})" if r["learn_entries"] else ""))
    print(f"  review skills    {', '.join(r['review_skills']) or '(none)'}")
    print(f"  INJ checks in    {', '.join(r['inj_files']) or '(none found)'}")
    print(f"  optimizer stamp  {', '.join(r['optimizer_stamp_files']) or '(none found)'}")
    for kind, title in (("recurring", "patterns with new cases"), ("noisy", "noisy checks")):
        listed = [c for c in r["clusters"] if c["kind"] == kind and c["needs_attention"]]
        print(f"  {title}:" + ("" if listed else " none"))
        for c in listed:
            print(f"      {c['fresh']:>4} new of {c['count']:>3} x {c['category']} ({c['first']} to {c['last']})"
                  + (f", despite a rule or check from {c['prevented']}" if c["prevented"] else ""))
    for note in r["notes"]:
        print(f"  note: {note}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Report which repos capture review findings and which never turn them into rules.")
    parser.add_argument("--root", default="~/Projects", help="directory to scan (default: ~/Projects)")
    parser.add_argument("--repo", help="inspect one repo: a directory name under --root, or a path (.), which is read exactly there")
    parser.add_argument("--json", action="store_true", dest="as_json", help="machine-readable output")
    parser.add_argument("--clusters", action="store_true",
                        help="list the patterns that need attention, for --repo or for each OVERDUE repo")
    parser.add_argument("--all", action="store_true", dest="show_all", help="with --clusters: also the patterns with nothing new")
    parser.add_argument("--loose", action="store_true", help="list the categories under the bar, with one example each")
    parser.add_argument("--since", default="", metavar="YYYY-MM-DD", help="count only findings from this day on")
    args = parser.parse_args()
    if args.since and not valid_date(args.since):
        parser.error("--since needs a date as YYYY-MM-DD")

    root = Path(args.root).expanduser()
    today = date.today()
    # A path means that directory and no other: a scratch copy must not report the history of the real checkout.
    exact = Path(args.repo).expanduser().resolve() if args.repo and args.repo.startswith((".", "/", "~")) else None
    if exact is None and not root.is_dir():
        message = f"root not found: {root}"
        print(json.dumps({"error": message, "repos": []}, indent=2) if args.as_json else message)
        return 0

    repos = ([exact] if (exact / ".claude").is_dir() else []) if exact else find_repos(root)
    if args.repo:
        if not exact:
            repos = [p for p in repos if p.name.lower() == args.repo.lower()]
        if not repos:
            message = f"no .claude/ directory in {exact}" if exact else f"no repo named {args.repo!r} with a .claude/ directory under {root}"
            print(json.dumps({"error": message, "repos": []}, indent=2) if args.as_json else message)
            return 0

    reports = sorted((scan_repo(repo, today, args.since) for repo in repos), key=sort_key)

    if args.clusters or args.loose:
        # Without --repo only OVERDUE repos are listed: an OK repo has nothing new, and NO-CAPTURE has nothing at all.
        chosen = reports if args.repo else [r for r in reports if r["verdict"] == "OVERDUE"]
        lists = [(r, r["under_the_bar"] if args.loose else [c for c in r["clusters"] if args.show_all or c["needs_attention"]]) for r in chosen]
        if args.as_json:
            # `repo` rides on every object so the multi-repo array stays self-describing when several repos are concatenated.
            print(json.dumps([{"repo": r["repo"], **c} for r, clusters in lists for c in clusters], indent=2))
            return 0
        if not chosen:
            print(f"no OVERDUE repo under {root}")
            return 0
        for index, (report, clusters) in enumerate(lists):
            if index:
                print()
            print(f"{report['repo']}  ({report['verdict']}: {report['reason']})")
            print_clusters(clusters)
        return 0

    if args.as_json:
        print(json.dumps({"generated": today.isoformat(), "root": str(root), "repos": reports}, indent=2))
    elif args.repo:
        # --json already emits every match, so detail mode has to as well or two groups holding the same directory name make the two output modes disagree.
        for index, report in enumerate(reports):
            if index:
                print()
            print_detail(report)
    elif not reports:
        print(f"no repo with a .claude/ directory under {root}")
    else:
        print_table(reports)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
