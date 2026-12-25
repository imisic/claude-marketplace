#!/usr/bin/env python3
"""Print the newest findings and dismissals on the files of a review scope, one JSON row a line, oldest first.

    prior-findings.py <scope.json from review-scope.sh> [--max 40]

Reads .claude/reviews/review-issues*.jsonl in the current repository, archives included. Prints "none" when there are none.
"""
import json
import sys
from pathlib import Path

if len(sys.argv) < 2:
    sys.exit(__doc__)
files = set(json.loads(Path(sys.argv[1]).read_text())["files"])
limit = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 40
rows, seen = [], set()
for log in sorted(Path(".claude/reviews").glob("review-issues*.jsonl")):
    for line in log.read_text(errors="replace").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(row, dict) or row.get("file") not in files:
            continue
        key = row.get("finding_id") or line
        if key not in seen:
            seen.add(key)
            rows.append((str(row.get("date") or ""), line.strip()))
rows.sort(key=lambda r: r[0])
print("\n".join(line for _, line in rows[-limit:]) or "none")
