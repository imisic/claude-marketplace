#!/usr/bin/env bash
# Tests for skill-run.sh and hooks/skill-run-after-compact.sh, in a throwaway state folder.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
XDG_STATE_HOME=$(mktemp -d); export XDG_STATE_HOME; trap 'rm -rf "$XDG_STATE_HOME"' EXIT
export CLAUDE_CODE_SESSION_ID=test-1
fails=0
run() { bash "$here/../scripts/skill-run.sh" "$@"; }
hook() { printf '{"session_id":"%s","source":"compact"}' "$1" | bash "$here/../../../hooks/skill-run-after-compact.sh"; }
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: expected [$3] got [$2]"; fails=$((fails + 1)); fi; }
has() { case "$2" in *"$3"*) echo "ok   $1" ;; *) echo "FAIL $1: [$3] not in [$2]"; fails=$((fails + 1)) ;; esac; }

check "no note, hook silent" "$(hook test-1)" ""
has "a verb without a run says so" "$(run phase x)" "no open run"
run start a-self-learner /a/SKILL.md /b/ref.md; run scope "HEAD~3..HEAD"; run phase one; run phase "two  of
three"; run did "captured 4 findings (run r-1)"; run open "rule for cache purge?"; run open "narrow SEC-01?"
out=$(hook test-1)
has "hook names the files" "$out" "read: /b/ref.md"
has "phase is replaced and kept on one line" "$out" "phase: two of three"
check "only one phase line" "$(grep -c '^phase:' <<<"$out")" 1
has "done actions come back" "$out" "did: captured 4 findings (run r-1)"
check "another session gets nothing" "$(hook test-2)" ""
check "a session id with a path in it is refused" "$(hook ../test-1)" ""
for i in $(seq 1 300); do run did "step $i of a long run with some words in it"; done; run open "newest question?"
out=$(hook test-1)
has "a long note still shows its end" "$out" "open: newest question?"
has "and says to read all of it" "$out" "Read all of"
run settled "newest question"; run settled "cache purge"
check "a settled question goes, the other stays" "$(run show | grep '^open:')" "open: narrow SEC-01?"
run start a-rules-optimizer /c/SKILL.md; run phase inner; run end
check "ending the inner run keeps the outer one" "$(run show | grep -E '^(##|phase)' | tr '\n' '|')" "## a-self-learner|phase: two of three|"
run end
check "ending the last run is silent again" "$(hook test-1)" ""
check "bad hook input is silent" "$(echo nonsense | bash "$here/../../../hooks/skill-run-after-compact.sh")" ""
has "no session id does not fail" "$(env -u CLAUDE_CODE_SESSION_ID bash "$here/../scripts/skill-run.sh" start x; echo "rc=$?")" "rc=0"
echo "failed: $fails"; exit $((fails > 0))
