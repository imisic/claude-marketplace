---
name: sanitize-public
description: "Checks what is about to go public for secrets, private hosts, paths, names, clients and unreleased plans. Use before publishing, pushing, packaging, exporting or sharing a plugin, marketplace, public repo, gist, download bundle, package, skill or command with other people, and for “is this safe to publish” or “did anything private leak”. Not for work that stays private, and not a code vulnerability audit."
---

# sanitize-public

Once other people have cloned or downloaded it, a leak can't be taken back. So check exactly what leaves: every file, every old version in the Git history, every commit message, and every finished download.

## Rebuild, don't clean up

Never copy a private file into something public and take the private parts out. You only remove what you thought of. Test files copied from a private project, with the known names replaced, still carry the first name or acronym nobody listed.

1. From the private file, write down only what it does. For a test that is its name and what it checks. No names, no sample data.
2. Close the private file. Write the new one from those notes, with invented examples.

Test data and examples are where names survive, because nobody reads them like text. Editing in place is fine only for a file that is already public.

When you fix a leak, never repeat the value in the commit message, changelog, issue or report. Say what kind of thing it was and where.

## The private list

The scanner can't know your names. Write them to `~/.config/leak-scan/private-terms` (or the file `$LEAK_SCAN_PRIVATE` points to), one `<low|medium|high> <regex>` per line, `#` for comments:

```
medium (?i)\bfoo[\s_\-.]*bar\b
high (?i)@yourcompany\.com\b
```

Employer, clients, colleagues (bare first names too), internal projects, private repository names, hosts. Let a name match every spelling, as the first line does. Never put this file in anything you publish.

If the file is missing, offer to start it from what you can see in this session before scanning. Add a term the first time you catch it heading into something public.

## Run the gate

```bash
bash "${CLAUDE_SKILL_DIR}/scripts/publish_gate.sh" --repo DIR --ref REF --identity PUBLIC_EMAIL [--also PATH]... [--codex]
```

- `--ref` is the commit that will be pushed, not the private working branch.
- `--also` is every other thing people download, as they get it and unpacked: a bundle, a site copy, `npm pack` output. A leak can sit in the repo, its history and a download built from an older tree at once.
- `--codex` adds a second reader for what no pattern sees. It sends the files to OpenAI, so ask before using it. Worth it for a first release and for new prose, examples or test data. It never blocks.

It scans the files and the history, checks who the commits are by, and runs Betterleaks in Docker without network (`docker pull ghcr.io/betterleaks/betterleaks:v2.0.3`). Any check that can't run counts as failed.

For one file or folder with no repo:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/leak_scan.py" PATH [--all-folders] [--ocr]
```

Exit 0 is clean, 1 is findings, 2 is a bad call, 3 means there is no private list and the result would prove nothing (`--allow-no-private` scans anyway, say so in your report). `high` never ships. `medium` ships only with a reason you can say out loud. A line containing `ship-allow` is skipped and counted, so use it only for a value that is public on purpose, such as a contact address.

## Then read it

The scan doesn't know what a sentence gives away. Read [references/patterns.md](references/patterns.md) against the content, and open every picture, PDF and binary the scan lists. `--ocr` reads text in screenshots (needs tesseract) but misses a lot, so still look.

## If something is found

- **Not pushed yet:** fix the file. If it is in an old commit, publish a fresh repository with one clean commit. A repository that ever held a real secret gets a fresh one too, never just a rewritten history.
- **Already public:** say so plainly. Change the secret at its provider first, because removing it from Git doesn't help. Then clean up, and tell the owner what was visible and since when.
- **Wrong author address:** set `git config user.email` in that clone and redo the commits before the first push.

## Report

What was checked (ref and downloads), what was found, what you allowed and why, and what nobody has read yet. A clean scan means the patterns found nothing, not that it is safe to publish.
