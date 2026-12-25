---
name: dev-loop
tagline: Fix bugs, review changes and prepare commits with Claude Code commands that use your project conventions.
kind: plugins
repo_url: https://github.com/imisic/claude-marketplace
install_cmd: /plugin install dev-loop@imisic
tags: workflow-automation, claude-code, developers
---

Three commands for work every project does regularly: fix a bug, commit the change, ship the batch. They work across languages and frameworks, so they behave the same on a Rust CLI as on a PHP app, and they add your project's own sensitive paths and conventions on top of a general baseline.

**What you get**

- `/dev-loop:fix`: shows the bug before fixing it, or takes a review report and checks every finding against the code. "That finding is wrong" is a valid answer.
- `/dev-loop:commit`: stops on secrets and unwanted files, stages files by name, leaves changes from other sessions alone and writes a Conventional Commits message.
- `/dev-loop:ship`: review, fix, commit in one flow. It asks which findings to fix, and an incomplete review or an open Critical doesn't pass. Unlike Claude Code's own `/ship`, it doesn't push or open a pull request.

`fix` and `commit` stand on their own: install this plugin and they work as-is. `ship` needs a review skill in your project to call. You get one by running [`a-review-optimizer`](/toolshed/plugins/dev-workflow-forge) from the companion dev-workflow-forge plugin. So the order is: install both, run `a-review-optimizer` once against your repo, and the full review, fix, commit pipeline is live.
