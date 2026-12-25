---
name: ship
description: Review changed files with your project's review skill, fix what you approve, and commit; deploy with --deploy.
disable-model-invocation: true
---

# Ship

$ARGUMENTS

Review, fix, commit. The project's own instructions name its review command, tests and deploy step, and where they differ, the project wins. This is not Claude Code's built-in `/ship`, which pushes and opens a pull request: this one stops at a reviewed commit.

It needs a review skill in the project (`a-review-optimizer`, in the dev-workflow-forge plugin, generates one). If there is none, say so and stop.

The fix and commit rules live in two files next to this one. You can't invoke those two skills yourself, so read the files when you reach their step and follow them:

- `${CLAUDE_SKILL_DIR}/../fix/SKILL.md`
- `${CLAUDE_SKILL_DIR}/../commit/SKILL.md`

If a file can't be read, stop and say so. Don't fix or commit from memory.

1. **Review** what changed, with the project's review skill. Pass it the flags not listed below. If you aren't allowed to invoke it either, read its `SKILL.md` and follow that.
2. **Is the review complete?** A failed reviewer, an unread file or a broken check means incomplete, even with no findings. Finish the missing part, or say what is missing and ask. Only a complete review without findings is clean. Then skip step 3.
3. **Show the findings and ask which to fix.** Safe automatic fixes don't need the question. Accepted findings are fixed the way the fix file says.
4. **Check.** Run the project's tests, also after a clean review. If something was fixed, review only the files the fixes touched. New findings go back to step 3, at most twice. What the user already decided stays decided.
5. **Commit** the way the commit file says. An open Critical stops here. Open High and Medium findings are named in the message.
6. **Deploy** only with `--deploy` and only after the commit. If the project has no deploy step, say so; don't invent one.

| Flag | Meaning |
|-|-|
| `--review-only` | Stop after step 2 |
| `--no-fix` | Fix nothing. The tests still run, and step 5 still stops for an open Critical |
| `--no-commit` | Stop after step 4, so no deploy either |
| `--deploy` | Run the project's deploy step after the commit |

A step that fails stops the chain. No second round of questions at the end: the review and the fix each asked theirs. Report what was found, fixed and left open, the checks with their results, and the commit.
