# sanitize-public

sanitize-public helps anyone publishing a plugin, repository or download check it for credentials and private details before it goes public. It scans the files and their full Git history for keys, passwords, internal hostnames, private IP addresses and home-folder paths, matches your own private names (employer, clients, internal projects) from a local list you keep, and walks a short checklist for the leaks a scanner can't see. Out of the box it knows only the generic patterns; add your own private terms to make it catch what matters to you.

Installing a Claude Code plugin **copies the plugin directory onto the installer's machine**, and relative-path plugins pull in the whole marketplace repo. There is no "delete it later" once something ships. This skill turns the pre-publish check into a deterministic scan plus a short manual-review checklist, instead of something you have to remember to do by hand every time.

## Install

```
/plugin marketplace add imisic/claude-marketplace
/plugin install sanitize-public@imisic
```

Then the command is `/sanitize-public:sanitize-public`.

Needs Python 3 for the scanner. The full pre-push gate (`scripts/publish_gate.sh`, a set of checks that fails when any of them fails) also needs Git and Docker with the Betterleaks image (`docker pull ghcr.io/betterleaks/betterleaks:v2.0.3`). Without it that check counts as failed. Output is findings in the terminal.

The longer write-up lives on the storefront: [ivanmisic.net/toolshed/plugins/sanitize-public](https://ivanmisic.net/toolshed/plugins/sanitize-public).

## First: your private names

The scanner knows generic shapes only. Your employer, clients, colleagues, internal projects and hosts go in a file you write, `~/.config/leak-scan/private-terms` (or wherever `$LEAK_SCAN_PRIVATE` points), one `<low|medium|high> <regex>` per line:

```
medium (?i)\bfoo[\s_\-.]*bar\b
high (?i)@yourcompany\.com\b
```

The first line catches `FooBar`, `foo_bar`, `foo-bar` and `Foo Bar`, also inside a name like `BenchFooBarPanel`. The file stays on your machine. Without it a scan stops with exit 3, because most real leaks would look clean.

## Quickstart

From a clone of this repo, in `plugins/sanitize-public/` (inside Claude Code, `/sanitize-public:sanitize-public` runs it for you):

```bash
python3 skills/sanitize-public/scripts/leak_scan.py <artifact>                # file, folder or archive
python3 skills/sanitize-public/scripts/leak_scan.py <artifact> --ocr          # also read text in pictures (tesseract)
python3 skills/sanitize-public/scripts/leak_scan.py <repo> --history <ref>    # every commit reachable from a ref
```

Point it at what will actually ship, not the wider tree you authored it in. Exit code 0 is clean, 1 is findings, 2 is a bad call, 3 is no private list. `high` findings should never ship; `medium` findings almost never should.

A clean scan means the patterns found nothing. It is not the same as "safe to publish": walk `skills/sanitize-public/references/patterns.md` for what no pattern sees, such as unreleased plans, a client described but not named, or your network described in words.

## The full gate

Point `--repo` at the root of the repository you are about to publish:

```bash
bash /path/to/sanitize-public/skills/sanitize-public/scripts/publish_gate.sh \
  --repo /absolute/path/to/target/repository --ref <what-you-will-push> --identity <public-email>
```

For a Claude Code install, `/path/to/sanitize-public` is `~/.claude/plugins/cache/imisic/sanitize-public/<version>`; in a clone of this repo it is `plugins/sanitize-public`.

It checks the files a push of that ref would send, every commit reachable from it including old files and commit messages, the email on each commit, and runs Betterleaks as a second opinion on secrets. Add `--also <dir>` for anything else that ships, such as an unzipped download bundle. Any finding exits 1.

## What it runs

`leak_scan.py` is standard-library Python. It reads what you point it at, prints findings and opens no network connection. `--ocr` runs your local `tesseract`. `publish_gate.sh` runs `git`, `python3` and the Betterleaks Docker image with networking disabled.

One option leaves your machine: `publish_gate.sh --codex` hands the files being checked to the OpenAI Codex CLI for a second read. It is off unless you pass it.

## Tests

```bash
python3 -m pytest skills/sanitize-public/tests
```

## Examples

- `/sanitize-public:sanitize-public plugins/my-plugin before I push it to a public repo.`
- `Run publish_gate.sh on the release branch I'm about to push, with my public email as the identity.`
- `Scan the unzipped download bundle in dist/bundle for credentials, internal hostnames and home paths.`

## Privacy

The scanner and the gate run on your machine and upload nothing, unless you pass `--codex`, which sends the checked files to OpenAI. Your private terms stay in a local file the plugin never copies. The plugin collects nothing and there is no telemetry. Your conversation with Claude is processed by Anthropic under its usual terms; that is separate from the plugin. The plugin's author never receives any of it.

## Support

Questions, bugs or a security concern: open an issue at https://github.com/imisic/claude-marketplace/issues, or email hello@ivanmisic.net.
