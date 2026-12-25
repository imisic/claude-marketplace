#!/usr/bin/env bash
# Tests for references/capture-finding.sh in a throwaway folder.
set -uo pipefail
helper=$(cd "$(dirname "$0")/.." && pwd)/references/capture-finding.sh
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT; cd "$work" || exit 1
fails=0
mkdir -p .claude/skills/x-review/references .claude/skills/y-review/references
printf '| Slug | Checks | Note |\n|-|-|-|\n| `dead-code` | QUAL-01 | n |\n| `sql-injection` | SEC-01 | n |\n' > .claude/skills/x-review/references/capture-slugs.md
base=(--project p --run-id r --dimension quality --severity low --file a.php)
cap() { bash "$helper" "${base[@]}" "$@" 2>err; }
last() { tail -1 .claude/reviews/review-issues.jsonl | python3 -c "import json,sys; print(json.load(sys.stdin).get('$1'))"; }
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: expected [$3] got [$2]"; fails=$((fails + 1)); fi; }
says() { if grep -q -- "$2" err; then echo "ok   $1"; else echo "FAIL $1: no [$2] in: $(cat err)"; fails=$((fails + 1)); fi; }

id=$(cap --skill x-review --category dead-code --message "a \"b\" 'c' \\ d"); check "prints the id it wrote" "$id" "$(last finding_id)"
check "a known slug is quiet" "$(cat err)" ""
check "text is escaped" "$(last message)" "a \"b\" 'c' \\ d"
cap --skill x-review --category dead-codes --message m >/dev/null; says "a near miss is suggested" "did you mean: dead-code"
check "and still written" "$(last category)" dead-codes
check "unknown slug kept" "$(cut -f1 .claude/reviews/unknown-slugs.txt)" dead-codes
cap --skill x-review --category brand-new --message m --new-slug >/dev/null; check "--new-slug is quiet" "$(cat err)" ""
cap --skill x-fix --category dead-cod --message m --action fixed --resolves "$id" >/dev/null; says "a fix skill uses the review skill's slugs" "did you mean: dead-code"
check "a fix is a resolution" "$(last type)/$(last action)/$(last resolves)" "resolution/fixed/$id"
cap --skill x-review --category dead-code --message "FIXED: gone" >/dev/null; says "FIXED without --action is called out" "--action fixed"
check "and still written as a finding" "$(last type)" finding
cap --skill x-review --category dead-code --message m --check-id SEC-01 >/dev/null; says "a check under the wrong slug is called out" "backed by sql-injection"
cap --skill x-review --category sql-injection --message m --check-id SEC-01 >/dev/null; check "the right slug is quiet" "$(cat err)" ""
cap --skill team --vocabulary-skill x-review --category other --message m --new-slug >/dev/null; check "borrowed vocabulary, quiet when new" "$(cat err)" ""
check "borrowed vocabulary keeps the slug even when new" "$(tail -1 .claude/reviews/unknown-slugs.txt)" "$(printf 'other\tteam')"
cap --skill team --vocabulary-skill ../x --category o --message m >/dev/null; check "a path as vocabulary is refused" $? 2
cap --skill team --vocabulary-skill y-review --category o --message m >/dev/null; check "a missing borrowed vocabulary is refused" $? 2
n=$(wc -l < .claude/reviews/review-issues.jsonl)
chmod 000 .claude/reviews/unknown-slugs.txt
cap --skill team --vocabulary-skill x-review --category later --message m >/dev/null; check "a lost receipt fails the borrowed call" $? 1
check "before anything is written" "$(wc -l < .claude/reviews/review-issues.jsonl)" "$n"
cap --skill x-review --category later --message m >/dev/null; check "but never an ordinary one" $? 0
cap --skill x-review --category dead-code --message m --dismissed "why" >/dev/null; check "dismissal" "$(last disposition)/$(last dismiss_reason)" "dismissed/why"
cap --skill x-review --category dead-code --message m --action covered >/dev/null; check "covered needs its defence" $? 2
cap --skill x-review --category dead-code >/dev/null; check "a missing field is refused" $? 2
echo "failed: $fails"; exit $((fails > 0))
