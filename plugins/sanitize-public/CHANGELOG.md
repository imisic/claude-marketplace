# sanitize-public changelog

## 1.3.0

The scanner is rewritten. In our own test of 45 planted leaks and 16 harmless lines it finds 42 and raises no false alarms; 1.2.2 found 6 and raised 7. It now reads inside archives and Office files, flags photos that store a location and risky file names such as `.env`, scans Git history itself (`--history REF`), and reads text in pictures with `--ocr`. Secrets are never printed whole.

The gate checks the files a push would really send, including those marked `export-ignore`. Betterleaks 2.0.3 in Docker replaces Gitleaks, so a local `gitleaks` binary is no longer used. `--codex` adds an optional second reader, which sends the files to OpenAI.

Two changes can affect a script or CI job: a scan with no private list now exits 3 instead of passing (`--allow-no-private` for the scanner, `--no-private` for the gate), and `--require-private` is now the default.

The skill text is about a third of its old length.

## 1.2.2

The skill now calls its scanner through `${CLAUDE_SKILL_DIR}`, so it runs from your project directory. The history section of `references/patterns.md` points at `publish_gate.sh` instead of a per-term `git log -S` loop, matching the skill itself. The README and storefront open with installation and requirements and separate the file scan from the history scan.

## 1.2.1

Clearer name, description and keywords for the plugin directory. The README now opens by saying plainly what the plugin does and for whom, and its privacy section separates what the plugin does from how Claude itself handles your conversation. Skill descriptions reworded for accuracy; no behaviour changes.

## 1.2.0

A new `publish_gate.sh` runs every mechanical check in one command: the tree you are about to push, every blob and commit message reachable from it, the author email on each commit, gitleaks as a second opinion, and a list of binaries to open by hand. Use `--also` for anything else that ships, such as an unzipped download bundle.

Private terms now match inside code. The scanner splits `BenchFooPanel` and `foo_bar` into words before applying your private rules, and the docs show how to write a rule that matches every spelling of a name.

The history sweep extracts every blob once instead of running `git log -S` per term, which never finished against a large private layer. The method also gained the author-identity check and the binary review.

## 1.1.2

The public guidance now makes the artifact-first gate and the history sweep clearer.

## 1.1.1

The README now says which command you get after installing.

## 1.1.0

The skills in this plugin now carry an `agents/openai.yaml` sidecar, so they show up in Codex's skill picker with a proper name and one-line description instead of a raw folder name. It stays implicitly invocable, so Codex can reach for it when a publish is near.

## Earlier

Versions before this predate this file. See the git history at https://github.com/imisic/claude-marketplace.
