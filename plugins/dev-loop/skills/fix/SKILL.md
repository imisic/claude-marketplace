---
name: fix
description: Diagnose and fix a bug, or check review findings against the code and fix the real ones.
disable-model-invocation: true
---

# Fix

$ARGUMENTS

A review report (severity markers, or a table of files and lines) means **A review report** below. Anything else is **One bug**. The project's own instructions say where things are and which rules bind. Where they differ from this page, the project wins.

## Before you change anything

- Run `git status --short` and `git diff --cached --name-only`. Changes you didn't make belong to someone else, unless the user gave you exactly those to repair. Don't edit, stage, stash, reset or reformat them. No "checkpoint" with `git stash` or `git add -A`.
- **See the fault first.** Find one command, request or click path that shows the reported symptom, and run it again after the fix. If you can't show it, say so and say what would. Don't patch a guess.
- A check must not write more than it tests. Read what a flag does before running it on real data. A "batch size" is often not a limit.

## One bug

Follow the data from where it enters to where it goes wrong, reading each step. Name the cause in one sentence before editing. Fix it there, not where it shows. Then search for the same mistake nearby, usually a caller that skipped the way its neighbours do it. Reuse what they use.

If the code is right and the report is wrong, "nothing to change" is a good result.

## A review report

Read all of it, then check each finding against the code as it is now. Reviewers are wrong regularly, and a fix for correct code breaks it.

| The finding | What to do |
|-|-|
| The report calls it a safe automatic fix | Apply |
| Confirmed, and the code should already work that way (its own description, a test, the way its neighbours do it, or a decision says so) | Apply, whatever the severity and also when it is about money |
| Confirmed, but the fix is a choice: more than one sensible answer, a changed rule or promise, who may do what, existing data, the database structure, an interface others use | Get a yes before that edit |
| Not settled, plausible, unverified | Prove it first. Without proof it stays open |
| Left on purpose, or refuted | Leave alone |
| The report records the user's decision beside it | Do what was decided, don't ask again |

A question that blocks one edit doesn't block the rest: go on with the others and ask when only those are left. Critical ones first and one at a time. The same mistake in several places can go together. Medium when the change stays small. Low only in files you are changing anyway. Check after each cause, not once at the end.

## Proof

- Run the check that showed the fault, then the project's checks for what you touched. Give the command and its result. What you didn't run isn't done.
- A regression test is worth it when shared logic could silently lose data or money, open access or break an interface. It has to fail without the fix. The project's own rule on tests comes first.
- Never make a check pass by weakening it.
- The same fix failing twice means the idea is wrong. Try another. After that, stop and report what you know.

## Report

One line for every finding you were given, none dropped:

```
Fixed:          file:line, what changed, check and result
Already fixed:  file:line, by which commit
Wrong:          file:line, why the code is right
Open:           file:line, what would settle it
Your decision:  the question, your recommendation, what each choice costs
```

For a bug: the cause, what changed, the check, and where else it may sit. Ask everything still open in one round, as short choices with your recommendation first. If nothing is open, say so. If the project records what happened to review findings, record it the way the project says.
