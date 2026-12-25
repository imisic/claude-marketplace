#!/usr/bin/env bash
# publish_gate.sh: every leak check in one run, on exactly what will be pushed.
#
#   publish_gate.sh --repo DIR --ref REF --identity EMAIL [--also PATH]... [--no-private] [--codex]
#
# REF is the commit that gets pushed. --also adds a finished download that isn't that tree: an unpacked bundle, a package from `npm pack`, a site copy. --no-private runs without your own name list, which checks far less. --codex sends the files to OpenAI's Codex for a second read of what no pattern sees; it reports and never blocks.
#
# Exit 0 clean, 1 findings or a check that couldn't run, 2 bad invocation.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
PROMPT="$HERE/../references/contextual-review.md"
PRIVATE="${LEAK_SCAN_PRIVATE:-$HOME/.config/leak-scan/private-terms}"
# By the Gitleaks author, who only patches Gitleaks now. Pinned because 2.x is new. Never add -v: here it means "validate", which sends what it finds to the provider.
SECRETS_IMAGE="ghcr.io/betterleaks/betterleaks:v2.0.3"

repo="" ref="" identity="" codex=0
private_arg=()
also=()
while [ $# -gt 0 ]; do
  case "$1" in
    --repo) repo="$2"; shift 2 ;;
    --ref) ref="$2"; shift 2 ;;
    --identity) identity="$2"; shift 2 ;;
    --also) [ -e "$2" ] || { echo "no such path: $2" >&2; exit 2; }; also+=("$(python3 -c 'import os,sys;print(os.path.realpath(sys.argv[1]))' "$2")"); shift 2 ;;
    --codex) codex=1; shift ;;
    --no-private) private_arg=(--allow-no-private); shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
[ -n "$repo" ] && [ -n "$ref" ] && [ -n "$identity" ] || {
  echo "usage: $0 --repo DIR --ref REF --identity EMAIL [--also PATH]... [--no-private] [--codex]" >&2; exit 2; }
git -C "$repo" rev-parse --verify -q "$ref^{commit}" >/dev/null || { echo "no such ref: $ref" >&2; exit 2; }

umask 077
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
fail=0
step() { printf '\n== %s\n' "$1"; }
bad() { echo "FAIL: $1"; fail=1; }

step "1/5 private list"
if [ -s "$PRIVATE" ] && grep -qE '^[[:space:]]*(low|medium|high)[[:space:]]+[^[:space:]]' "$PRIVATE"; then
  echo "using $PRIVATE"
elif [ "${#private_arg[@]}" -gt 0 ]; then
  echo "none: running without your own names (--no-private)"
else
  bad "no private list at $PRIVATE, so your names would pass as clean. Write one, or pass --no-private"; exit 1
fi

scan() {  # scan LABEL ARGS...
  local label="$1" rc=0; shift
  python3 "$HERE/leak_scan.py" "$@" ${private_arg[@]+"${private_arg[@]}"} > "$work/scan.txt" 2>&1 || rc=$?
  sed "s|$work/tree/||g" "$work/scan.txt" | grep -v '^leak-scan: .*generic rules'
  [ "$rc" = 0 ] || bad "$label"
}

# Not `git archive`: that leaves out export-ignore files, and a push doesn't.
step "2/5 files at $ref"
export GIT_INDEX_FILE="$work/index"
git -C "$repo" read-tree "$ref"
git -C "$repo" checkout-index -a --prefix="$work/tree/"
unset GIT_INDEX_FILE
mkdir -p "$work/tree"
scan "files" "$work/tree"
for p in ${also[@]+"${also[@]}"}; do echo "-- $p"; scan "$p" "$p" --all-folders; done

step "3/5 history: $(git -C "$repo" rev-list --count "$ref") commit(s) reachable from $ref"
scan "history" "$repo" --history "$ref"

step "4/5 commit identities"
others="$(git -C "$repo" log "$ref" --format='%ae%n%ce' | sort -u | grep -vxF "$identity" || true)"
if [ -n "$others" ]; then bad "identities other than $identity: $(echo "$others" | tr '\n' ' ')"; else echo "all commits by $identity"; fi

step "5/5 second secret scanner ($SECRETS_IMAGE)"
if command -v docker >/dev/null && docker image inspect "$SECRETS_IMAGE" >/dev/null 2>&1; then
  # A bare copy holds only what a push would send.
  git init -q --bare "$work/history.git"
  git -C "$work/history.git" fetch -q --no-tags "$(cd "$repo" && pwd -P)" "$(git -C "$repo" rev-parse "$ref^{commit}"):refs/heads/ship"
  secrets() {  # secrets LABEL MODE PATH
    if docker run --rm --network none -u "$(id -u)" -v "$3:/w:ro" \
        "$SECRETS_IMAGE" "$2" /w --no-banner --no-color --redact=100 > "$work/secrets.txt" 2>&1; then
      echo "$1: clean"
    else
      grep -E '^┌|path \.|commit|FTL|ERR' "$work/secrets.txt" | sed 's|/w/||'; bad "$1"
    fi
  }
  secrets files filesystem "$work/tree"
  secrets history git "$work/history.git"
  for p in ${also[@]+"${also[@]}"}; do secrets "$p" filesystem "$p"; done
else
  bad "docker or the image is missing: docker pull $SECRETS_IMAGE"
fi

if [ "$codex" = 1 ]; then
  step "second reader (Codex, never blocks)"
  report="${TMPDIR:-/tmp}/publish-gate-$(basename "$(cd "$repo" && pwd -P)")-$(date +%Y%m%d-%H%M%S).md"
  { cat "$PROMPT"; printf '\nSCOPE: %s %s\n' "$work/tree" "${also[*]-}"; } |
    codex exec -c model_reasoning_effort=high -s read-only --skip-git-repo-check \
      --disable apps --disable browser_use -C "$work/tree" -o "$report" - >/dev/null 2>&1 || echo "Codex run failed, read it yourself"
  [ -f "$report" ] && { tail -1 "$report"; echo "full report: $report"; }
fi

echo
if [ "$fail" = 0 ]; then
  echo "GATE: files, history, identities and secrets are clean. Someone still has to read it for what no pattern sees."
else
  echo "GATE: FAILED"
fi
exit "$fail"
