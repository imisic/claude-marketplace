---
name: commit
description: Check for secrets and unwanted files, then commit only your own changes with a Conventional Commits message.
disable-model-invocation: true
---

# Commit

$ARGUMENTS

You already know how to write a commit. This page holds what goes wrong anyway. The project's own instructions add their checks, and where they differ, the project wins.

1. **Only your own changes.** Other sessions and people may work in the same folder. Look at `git status --short` and `git diff --cached --name-only` before you stage anything. If something is staged that isn't yours, leave it staged and commit by path: `git add -- <new files>`, then `git commit -F <message file> -- <your paths>`. A plain `git commit` would take theirs along. A commit by path takes the file as it is on disk now, not as it was staged. If one file holds your changes and someone else's, stop and say so.
2. **Name every file.** Never `git add .`, `-A` or `git commit -a`.
3. **Read what goes in,** right before the commit: `git diff HEAD -- <your paths>`. Stop for a password, key or token, an `.env` the repo doesn't track on purpose, debug output, scratch folders, and built files whose source didn't change. Show what you found.
4. **One reason per commit.** Two unrelated fixes are two commits.
5. **The message** is a Conventional Commit (`type(scope): subject`) unless the project does it differently. It starts with what someone notices, not which file changed. Add why when it isn't obvious. One paragraph is one line, never wrapped at a column. If your session was given attribution lines, end with them. Never copy a model name from an example. If the user supplied a message, use it in this format.
6. **Findings left open** from a review at High or Medium are named in the message. A Critical one isn't committed.
7. A hook that fails: fix the cause, stage again, make a new commit. No `--no-verify`, and no amending what is pushed.
8. **Never push** unless the user explicitly asked for it.

Report in one line what was committed, and which changed files you left because they aren't yours.
