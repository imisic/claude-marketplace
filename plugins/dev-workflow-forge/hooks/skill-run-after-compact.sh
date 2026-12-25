#!/usr/bin/env bash
# SessionStart hook (compact): hand an unfinished skill run its note back (scripts/skill-run.sh writes it).
# A compaction keeps about the first 20,000 characters of an invoked skill and nothing of a file loaded with Read,
# so a long run otherwise goes on without its later phases, its approvals and the engine it was following.
# Silent without a note. Fail open: this hook never blocks a session.
session=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("session_id",""))' 2>/dev/null)
case "$session" in ''|*[!A-Za-z0-9_-]*) exit 0 ;; esac
note="${XDG_STATE_HOME:-$HOME/.local/state}/claude-skill-runs/$session.md"
[ -s "$note" ] || exit 0
echo "UNFINISHED SKILL RUN. This session was inside the run below when it was compacted. Before anything else, read every file on a \"read:\" line in full. Then go on from \"phase:\" with the same scope. Lines starting \"did:\" are finished: do not repeat them. Lines starting \"open:\" still wait for the user: do not decide them yourself."
if [ "$(wc -c < "$note")" -le 8000 ]; then
  cat "$note"
else
  # The newest lines hold the last approval and the open question, so they must not be the ones cut off.
  echo "The note is too long to print here. Read all of $note before going on. It ends with:"
  tail -n 25 "$note" | tail -c 5000
fi
exit 0
