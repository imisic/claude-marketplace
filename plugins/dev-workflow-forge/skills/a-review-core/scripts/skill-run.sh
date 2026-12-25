#!/usr/bin/env bash
# Run note for a long skill run, so it survives a compaction: hooks/skill-run-after-compact.sh prints it back.
#   skill-run.sh start <skill> <file to re-read>...   open a note; a second start inside a run adds its own section
#   skill-run.sh scope|phase <text>                   replace that line
#   skill-run.sh did|open <text>                      add an action already taken / a decision still waiting
#   skill-run.sh settled <text>                       drop the open lines containing <text>
#   skill-run.sh show | end                           print the note / close the newest section
# One note per session, and subagents share the session id: only the main session writes it.
# Keeping a note must never stop a run: without a session id it says so and exits 0.
set -uo pipefail
dir="${XDG_STATE_HOME:-$HOME/.local/state}/claude-skill-runs"
[ -n "${CLAUDE_CODE_SESSION_ID:-}" ] || { echo "skill-run: no session id, no note kept"; exit 0; }
umask 077
mkdir -p "$dir"
[ "${1:-}" != start ] || find "$dir" -name '*.md' -mtime +21 -delete 2>/dev/null
exec python3 - "$dir/$CLAUDE_CODE_SESSION_ID.md" "$@" <<'PY'
import sys
from pathlib import Path

note, verb, words = Path(sys.argv[1]), (sys.argv[2:] or ["show"])[0], sys.argv[3:]
text = " ".join(" ".join(words).split())
lines = note.read_text().splitlines() if note.exists() else []
start = max((i for i, l in enumerate(lines) if l.startswith("## ")), default=None)

if verb == "start" and words:
    lines += [f"## {words[0]}"] + [f"read: {w}" for w in words[1:]]
elif verb == "show":
    print("\n".join(lines) or "skill-run: no open run")
    sys.exit()
elif start is None or verb not in ("scope", "phase", "did", "open", "settled", "end") or (verb != "end" and not text):
    print(f"skill-run: nothing done, {'no open run (use start first)' if start is None else 'usage: scope|phase|did|open|settled <text>, end'}")
    sys.exit()
elif verb == "end":
    lines = lines[:start]
else:
    head, body = lines[:start + 1], lines[start + 1:]
    if verb in ("scope", "phase"):
        body = [l for l in body if not l.startswith(f"{verb}: ")] + [f"{verb}: {text}"]
    elif verb == "settled":
        body = [l for l in body if not (l.startswith("open: ") and text in l)]
    else:
        body.append(f"{verb}: {text}")
    lines = head + body
if lines:
    note.write_text("\n".join(lines) + "\n")
else:
    note.unlink(missing_ok=True)
PY
