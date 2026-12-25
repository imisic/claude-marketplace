---
name: sanitize-public
tagline: Scan a repository or bundle for credentials and private details before publishing, then review what the scanner cannot detect.
kind: plugins
repo_url: https://github.com/imisic/claude-marketplace
install_cmd: /plugin install sanitize-public@imisic
tags: developers, security, claude-code, privacy
---

Before you publish a repository, plugin or bundle, check it for credentials and private details.

Installing a Claude Code plugin copies the plugin directory onto the installer's machine, and relative-path plugins pull in the whole marketplace repo. A public repo, gist, or downloadable bundle works the same way. Once it's out, there's no "delete it later."

**What you get**

- `/sanitize-public:sanitize-public`: scan a target and walk the manual-review checklist before you publish it.
- `leak_scan.py`: a scanner for files, folders, archives, Office files and Git history.
- `publish_gate.sh`: one command for the commit you are about to push: its files, every commit behind it, the email on each commit, and a second-opinion secret scan with Betterleaks (needs Docker).

In our own test, built from the kind of leak this is for, the scanner found 42 of 45 planted leaks with no false alarms on 16 harmless lines. On the same set Gitleaks found 15 and Betterleaks 21. It is our test, not an independent benchmark.

It looks for keys, tokens and passwords, internal hostnames, private IP addresses, home-folder paths, bank account numbers, files that shouldn't ship such as `.env`, and photos that store a location. Secrets are never printed whole. With `--ocr` it also reads text in screenshots, though it misses a lot there.

The history scan matters because a name deleted last month still sits in every clone if an old commit carries it. The gate checks what Git would really push, including files marked `export-ignore`.

You keep a local list of your private names (employer, clients, internal projects); it stays on your machine, and the scan refuses to pass without it. Then a short checklist covers what no pattern sees: unreleased plans, a client described but not named, your network explained in words.
