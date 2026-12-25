#!/usr/bin/env bash
# Did a rewrite lose an identifier (address, date, host, path, file name, constant, camelCase name, flag)?
#   identifiers.sh save <file>...             copy the files as they are now, print the folder
#   identifiers.sh check <folder> <file>...   list what the saved text had and none of these files has
# Exit: 0 nothing lost, 1 something lost, 2 usage or no saved text.
set -uo pipefail
verb=${1:-}; shift || true
case "$verb" in
  save)
    [ $# -gt 0 ] || { echo "save needs files" >&2; exit 2; }
    dir=$(mktemp -d "${TMPDIR:-/tmp}/rules-before.XXXXXX") || exit 2
    for f in "$@"; do
      [ -f "$f" ] || { echo "not a file: $f" >&2; exit 2; }
      # The path is part of the name, so two CLAUDE.md files don't overwrite each other.
      cp "$f" "$dir/saved_$(printf '%s' "$f" | tr '/' '_')" || exit 2
    done
    echo "$dir" ;;
  check)
    dir=${1:-}; shift || true
    [ -d "$dir" ] && [ -n "$(ls -A "$dir")" ] && [ $# -gt 0 ] || { echo "check needs a saved folder and files" >&2; exit 2; }
    for f in "$@"; do [ -r "$f" ] || { echo "not readable: $f" >&2; exit 2; }; done
    # Shapes, never backtick pairs: one backtick inside a code span shifts the pairing for the rest of the line.
    # --hidden: the folder can sit under a hidden one.
    ids=$(rg -oNI --hidden --no-ignore \
      -e '[0-9]{1,3}(\.[0-9]{1,3}){3}(:[0-9]+)?' -e '[0-9]{4}-[0-9]{2}-[0-9]{2}' -e '\bv?[0-9]+\.[0-9]+\.[0-9]+\b' \
      -e '[A-Za-z0-9_*.-]+\.(lan|net|com|local|io|dev)\b' -e '(/[A-Za-z0-9._-]+){2,}' \
      -e '[A-Za-z0-9_-]+\.(yml|yaml|json|jsonl|conf|sh|py|php|js|ts|tsx|css|sql|md|service|sock)\b' \
      -e '\b[A-Z][A-Z0-9]{2,}(_[A-Z0-9]+)+\b' -e '\b[a-z]+([A-Z][a-z0-9]+)+\b' -e '(^|\s)--[a-z][a-z0-9-]+' \
      "$dir")
    [ $? -le 1 ] || { echo "could not read the saved text in $dir" >&2; exit 2; }
    lost=$(printf '%s\n' "$ids" | sed 's/^[[:space:]]*//' | sed '/^$/d' | sort -u | while IFS= read -r id; do
        # Straight from the files: with a pipe, rg -q stops at the first hit and pipefail reports a miss.
        rg -qF --hidden --no-ignore -e "$id" -- "$@" || echo "LOST: $id"
      done)
    [ -z "$lost" ] && { echo "nothing lost"; exit 0; }
    printf '%s\n' "$lost"; exit 1 ;;
  *) echo "usage: identifiers.sh save <file>... | check <folder> <file>..." >&2; exit 2 ;;
esac
