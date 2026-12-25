#!/usr/bin/env bash
# Tests for scripts/review-scope.sh against a throwaway git repo with fixed commit dates.
#
# Three commits a few days apart, a capture log whose newest date falls between them, then an uncommitted edit. Each case asserts the mode, the base and the file list the engine would act on.
set -euo pipefail

SCRIPT=$(cd "$(dirname "$0")/.." && pwd)/scripts/review-scope.sh
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
check() {  # check <name> <expected> <actual>
  if [ "$2" = "$3" ]; then pass=$((pass + 1)); echo "ok   $1"
  else fail=$((fail + 1)); echo "FAIL $1"; echo "     expected: $2"; echo "     actual:   $3"; fi
}
field() {  # field <json> <key>  (lists are joined with a space)
  python3 -c 'import json,sys; v=json.load(open(sys.argv[1]))[sys.argv[2]]; print(" ".join(v) if isinstance(v,list) else v)' "$1" "$2"
}
run() { bash "$SCRIPT" "$@" --json > "$WORK/out.json"; }

commit() {  # commit <date> <file>
  echo "$2 $1" > "$2"
  git add "$2"
  GIT_AUTHOR_DATE="$1" GIT_COMMITTER_DATE="$1" git -c user.name=t -c user.email=t@t commit -q -m "$2"
}

repo=$WORK/repo
mkdir -p "$repo" && cd "$repo"
git init -q
commit "2026-01-01 12:00:00 +0000" a.txt
commit "2026-01-05 10:00:00 +0000" b.txt
commit "2026-01-08 09:00:00 +0000" c.txt
c1=$(git rev-parse HEAD~2); c2=$(git rev-parse HEAD~1); c3=$(git rev-parse HEAD)

# capture log: newest date 2026-01-03, between c1 and c2; a blank line and a dateless row must not break the parse
mkdir -p .claude/reviews
printf '%s\n' '{"date":"2026-01-02","message":"x"}' '' '{"message":"no date"}' '{"date":"2026-01-03","message":"y"}' > .claude/reviews/review-issues.jsonl
git add .claude && GIT_AUTHOR_DATE="2026-01-08 09:30:00 +0000" GIT_COMMITTER_DATE="2026-01-08 09:30:00 +0000" git -c user.name=t -c user.email=t@t commit -q -m log
c4=$(git rev-parse HEAD)

echo "# clean tree, log present"
run
check "since-last-review mode" since-last-review "$(field "$WORK/out.json" mode)"
check "base is newest commit before the log date" "$c1" "$(field "$WORK/out.json" base)"
check "base_date comes from the log" 2026-01-03 "$(field "$WORK/out.json" base_date)"
check "files are everything after the base" ".claude/reviews/review-issues.jsonl b.txt c.txt" "$(field "$WORK/out.json" files)"
check "file_count matches" 3 "$(field "$WORK/out.json" file_count)"
check "diff_bytes is positive" True "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["diff_bytes"] > 0)' "$WORK/out.json")"

echo "# log date equal to a commit's date: that day's commits are in scope (midnight cutoff)"
printf '%s\n' '{"date":"2026-01-05"}' > .claude/reviews/review-issues.jsonl
git add .claude && GIT_AUTHOR_DATE="2026-01-08 10:00:00 +0000" GIT_COMMITTER_DATE="2026-01-08 10:00:00 +0000" git -c user.name=t -c user.email=t@t commit -q -m log1
run
check "base stays before the review day" "$c1" "$(field "$WORK/out.json" base)"
check "the review day's own commit is in scope" True "$(python3 -c 'import json,sys; print("b.txt" in json.load(open(sys.argv[1]))["files"])' "$WORK/out.json")"

echo "# rows that are not a review don't move the date"
printf '%s\n' '{"date":"2026-01-03","skill":"x-review"}' '{"date":"2026-01-07","skill":"x-fix","type":"resolution"}' '{"date":"2026-01-07","skill":"simplify"}' > .claude/reviews/review-issues.jsonl
printf '%s\n' '{"date":"2026-01-05","skill":"x-review"}' > .claude/reviews/review-issues-archive.jsonl
git add .claude && GIT_AUTHOR_DATE="2026-01-08 10:10:00 +0000" GIT_COMMITTER_DATE="2026-01-08 10:10:00 +0000" git -c user.name=t -c user.email=t@t commit -q -m log1b
run
check "newest review row, archive included" 2026-01-05 "$(field "$WORK/out.json" base_date)"
check "a range is read from HEAD" "HEAD git diff $c1...HEAD" "$(field "$WORK/out.json" at) $(field "$WORK/out.json" diff)"
check "earlier findings on the scope's files, both spacings" 2 "$(printf '%s\n' '{"file": "b.txt","date":"2026-01-02"}' '{"file":"b.txt","date":"2026-01-01"}' '{"file":"zz","date":"2026-01-01"}' > .claude/reviews/review-issues.jsonl; python3 "$(dirname "$SCRIPT")/prior-findings.py" "$WORK/out.json" | grep -c b.txt)"
check "a pending edit is read from the working tree" "working tree git diff HEAD" "$(run; field "$WORK/out.json" at) $(field "$WORK/out.json" diff)"
git rm -q --cached .claude/reviews/review-issues-archive.jsonl; rm .claude/reviews/review-issues-archive.jsonl
printf '%s\n' '{"date":"2026-01-05"}' > .claude/reviews/review-issues.jsonl
git add .claude && GIT_AUTHOR_DATE="2026-01-08 10:20:00 +0000" GIT_COMMITTER_DATE="2026-01-08 10:20:00 +0000" git -c user.name=t -c user.email=t@t commit -q -m log1c

echo "# --full keeps the recent half"
run --full
check "full mode" full "$(field "$WORK/out.json" mode)"
check "full keeps the since-last-review base" "$c1" "$(field "$WORK/out.json" base)"
check "full keeps the recent file list" ".claude/reviews/review-issues.jsonl b.txt c.txt" "$(field "$WORK/out.json" files)"
check "full note names the recent half" True "$(python3 -c 'import json,sys; print("since-last-review" in json.load(open(sys.argv[1]))["note"])' "$WORK/out.json")"

echo "# --base wins"
run --base "$c2"
check "range mode" range "$(field "$WORK/out.json" mode)"
check "range base is the given ref" "$c2" "$(field "$WORK/out.json" base)"
check "range files" ".claude/reviews/review-issues.jsonl c.txt" "$(field "$WORK/out.json" files)"
check "bad --base exits 2" 2 "$(bash "$SCRIPT" --base nope --json >/dev/null 2>&1; echo $?)"

echo "# dirty tree"
echo edit >> a.txt
run
check "working-tree mode" working-tree "$(field "$WORK/out.json" mode)"
check "working-tree base is HEAD" HEAD "$(field "$WORK/out.json" base)"
check "working-tree files" a.txt "$(field "$WORK/out.json" files)"
run --base "$c2"
check "--base beats a dirty tree" range "$(field "$WORK/out.json" mode)"
run --full
check "--full on a dirty tree keeps the working tree as the recent half" a.txt "$(field "$WORK/out.json" files)"
run --base HEAD
check "--base with an empty range falls back to the dirty tree" "working-tree a.txt" "$(field "$WORK/out.json" mode) $(field "$WORK/out.json" files)"
check "the fallback is named in the note" True "$(python3 -c 'import json,sys; print("no commits" in (json.load(open(sys.argv[1]))["note"] or ""))' "$WORK/out.json")"
run --base "$c2"
check "a range on a dirty tree leaves the edits out and says so" "False True" "$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print("a.txt" in d["files"], "1 uncommitted" in (d["note"] or ""))' "$WORK/out.json")"
git checkout -q -- a.txt
run --base HEAD
check "--base with an empty range on a clean tree is empty" empty "$(field "$WORK/out.json" mode)"
echo 'print(1)' > only-new.py
run --base HEAD
check "--base HEAD sees an untracked file" only-new.py "$(field "$WORK/out.json" files)"
rm only-new.py

echo "# untracked files"
mkdir -p "new dir" && echo 'print(1)' > "new dir/added.py"
run
check "untracked-only tree is working-tree, not empty" working-tree "$(field "$WORK/out.json" mode)"
check "untracked file is in scope" "new dir/added.py" "$(field "$WORK/out.json" files)"
check "untracked content counts toward diff_bytes" 9 "$(field "$WORK/out.json" diff_bytes)"
check "untracked file is not staged" "" "$(git diff --cached --name-only)"
check "note says untracked files were included" True "$(python3 -c 'import json,sys; print("untracked" in (json.load(open(sys.argv[1]))["note"] or ""))' "$WORK/out.json")"
echo edit >> a.txt
run
check "tracked edit and untracked file together" "a.txt new dir/added.py" "$(field "$WORK/out.json" files)"
git checkout -q -- a.txt
printf 'new dir/\n' > .git/info/exclude
run
check "ignored untracked file stays out" since-last-review "$(field "$WORK/out.json" mode)"
: > .git/info/exclude
rm -rf "new dir"
mkdir nested && git -C nested init -q && echo x > nested/f
run
check "an untracked nested repo alone does not abort or count as a change" since-last-review "$(field "$WORK/out.json" mode)"
echo 'print(1)' > added.py
run
check "an untracked nested repo is skipped beside a real untracked file" added.py "$(field "$WORK/out.json" files)"
rm -rf nested added.py
git rm -q b.txt
run
check "a deleted tracked file is in scope" b.txt "$(field "$WORK/out.json" files)"
git reset -q HEAD -- b.txt && git checkout -q -- b.txt
git mv c.txt "c renamed.txt"
run
check "a staged rename lists the new path (rename detection)" "c renamed.txt" "$(python3 -c 'import json,sys; print(" ".join(sorted(json.load(open(sys.argv[1]))["files"])))' "$WORK/out.json")"
git mv "c renamed.txt" c.txt

echo "# empty: the log is newer than every commit"
printf '%s\n' '{"date":"2026-01-10"}' > .claude/reviews/review-issues.jsonl
git add .claude && GIT_AUTHOR_DATE="2026-01-09 09:00:00 +0000" GIT_COMMITTER_DATE="2026-01-09 09:00:00 +0000" git -c user.name=t -c user.email=t@t commit -q -m log2
run
check "empty mode when nothing landed since" empty "$(field "$WORK/out.json" mode)"
check "empty still names its base" "$(git rev-parse HEAD)" "$(field "$WORK/out.json" base)"
check "empty has zero files" 0 "$(field "$WORK/out.json" file_count)"

echo "# no capture log"
git rm -q -r .claude && GIT_AUTHOR_DATE="2026-01-11 09:00:00 +0000" GIT_COMMITTER_DATE="2026-01-11 09:00:00 +0000" git -c user.name=t -c user.email=t@t commit -q -m rmlog
run
check "no log falls back to 24 hours and says so" True "$(python3 -c 'import json,sys; print("24 hours" in (json.load(open(sys.argv[1]))["note"] or ""))' "$WORK/out.json")"
check "no log leaves base_date null" None "$(field "$WORK/out.json" base_date)"

echo "# human output"
bash "$SCRIPT" > "$WORK/out.txt"
check "human form prints one line per field" "mode base base_date file_count diff_bytes diff at note files" "$(grep -oE '^[a-z_]+:' "$WORK/out.txt" | tr -d ':' | tr '\n' ' ' | sed 's/ $//')"

echo "# outside git"
mkdir -p "$WORK/nogit" && cd "$WORK/nogit"
check "exit 2 outside a repo" 2 "$(bash "$SCRIPT" >/dev/null 2>&1; echo $?)"
check "stderr says why" True "$({ bash "$SCRIPT" 2>&1 >/dev/null || true; } | grep -q 'not inside a git repository' && echo True || echo False)"

echo
echo "passed: $pass  failed: $fail"
[ "$fail" -eq 0 ]
