---
name: a-review-optimizer
description: Create or improve a project-specific code review skill and its automated checks.
disable-model-invocation: true
---

# Review skill optimizer

Makes a project's review skill find more real problems and raise fewer false ones. It edits the skill in place; git keeps the history.

**Input:** a path to the review skill, or none. Without one, take the skill in `.claude/skills/` whose name ends in `review`; ask if there are several. If there is none, build one (last section).

**Open a run note first**, so a compaction in the middle doesn't lose the later steps. A subagent opens none: it would write into the note of the session that started it, which keeps the note itself.

```bash
N="${CLAUDE_SKILL_DIR}/../a-review-core/scripts/skill-run.sh"
bash "$N" start a-review-optimizer "${CLAUDE_SKILL_DIR}/SKILL.md" "${CLAUDE_SKILL_DIR}/../a-review-core/SKILL.md"
bash "$N" scope "<project skill>"; bash "$N" phase "1 read"
```

Update `phase` at each step, add `did` for each file finished and each decision the user made, `open` for a question that waits.

**How the parts divide.** `a-review-core` is the engine: scope, dispatch, models, verification, report, capture. The project skill holds only what names something real. Read `${CLAUDE_SKILL_DIR}/../a-review-core/SKILL.md` and its `references/adopting.md` before anything else, so you can tell the two apart. A skill that restates the engine drifts from it; one that lacks an engine section isn't missing anything.

## 1. Read what exists

Read the project skill, all its references, its preflight script and the sibling skills that touch the same ground (`*-fix`, `*-perf`, `*-seo`). Check `git status`; files with someone else's changes are not edited.

## 2. Learn from its own runs

This is the best evidence there is. Read it before looking for gaps in the code:

- `python3 "${CLAUDE_SKILL_DIR}/../a-review-core/scripts/review_loop_health.py" --repo . --clusters --json`: patterns that return, and checks that are mostly dismissed.
- Fix commits of the last months whose bug a review had passed over. `git log --grep='fix'`, then `git blame` on the lines the fix replaced, shows the change that introduced it and whether a review ran in between. Ask for each: which angle, file or rule would have caught it?
- The last few reports: findings refuted again and again, preflight checks that never hit, ground reported as not read.
- `applied-learnings.md`, `rejected-proposals.md`, and the user's `feedback_*` memory files. A decision there stands.

## 3. Compare with the code

- Does each path, name, command and count in the skill still exist and still match? Run the commands.
- Does every changed-path pattern match files? Does every folder with code belong to a slice, a stack reference or a dimension?
- Which languages and frameworks does the project ship that the skill doesn't know?
- Review three to five recently changed files with the skill's own instructions. Note what it would miss and what it would wrongly raise.
- Does another skill claim the same findings? Split by consequence: this skill keeps what gives a wrong result, a `*-perf` skill keeps "could be faster". Write the border here and leave the other skill alone.

`references/review-dimensions.md` and `references/pattern-detection.md` are places to look around, not lists to complete.

## 4. Decide each change

A change needs one of: a missed bug, a repeated false alarm, a statement that is no longer true, two finders with the same job, or a project rule nobody checks. Without one of these, leave the text alone, also if you would have written it differently.

| Problem | Change |
|-|-|
| A script can tell good from bad | A preflight check. Prefer a linter rule or type checker level the project already has |
| It needs judgement | One line in the brief of the finder that owns the subject, with a real example from this code |
| A false alarm | The narrowest exception with its reason and how far it reaches, or a narrower check |
| A check that never fires and guards nothing | Remove it |
| Text the core has | Remove it, keep any sentence that is only true here |
| Text for one kind of file | Move it to a reference that loads on matching paths |
| Notes on when and by whom something was added | Merge the content where it belongs, drop the note. A date stays beside an exception or baseline that has to be looked at again |

`references/skill-parts.md` describes the parts of a project skill with formats. A part that is missing with a recorded reason is fine.

## 5. Write

Edit sections where they are. Don't append "added by" blocks, don't reword what works, don't rename finders. Never drop an exception without checking that its reason is gone.

- **SKILL.md stays under 18,000 characters.** What grows goes into `references/`.
- **Preflight:** follow `references/preflight-template.md`. Each check has an ID, one owner, places as `file:line`, and a self-test that shows it fires. A search that couldn't run is `error`, never a pass. Then prove it on real code: it fires on the version before the fix, and on today's tree it finds only what is real. When a rewrite of the skill also touches the script, first show that the output is unchanged, then fix its defects as a second step, each with a self-test that fails on the old script. A baseline only goes down; what is above it is reported.
- **Exceptions, thresholds, severity and removed checks** change what the user hears about. Show those as before and after, and get a yes, unless they already asked for exactly that. With several, number them so each gets its own answer.
- **Capture:** `.claude/scripts/capture-finding.sh` is the short wrapper from `${CLAUDE_SKILL_DIR}/../a-self-learner/references/review-log-schema.md`, and the slug table is `references/capture-slugs.md`.

Write for the current models: say what is wanted and why, once, in plain words. Capitals, repeated warnings, "think carefully" and "double-check" make results worse. Give a finder its subject and examples, not a script of steps.

## 6. Check

1. Run the preflight and its self-test. Its output is valid JSON and every check prefix has an owner.
2. `wc -c` of the skill; every file it names exists; every command in it runs. Search the repository for places that cite the skill by line, heading or check ID (memory, READMEs, sibling skills) and correct them.
3. Run the project's review on a change with a known bug from step 2. Check that commit out in a scratch clone, copy today's skill folder, scripts and rules over the ones it had, and review with `--base <commit>~1`. It should find the bug. If it doesn't, the change to the skill didn't work.
4. After a large rewrite, or before claiming that a skill got better, measure it: `references/benchmark.md`.

Report what changed and which evidence it came from, what you left alone on purpose, what waits for the user, and the result of the known-bug run. Then `bash "$N" end`.

## Building a review skill from nothing

Read the code first: how it is layered, where outside input enters, how errors, data access, configuration and registration work, what its state values mean. Read the fix history the same way as in step 2; the bugs it had are the bugs it will have.

The new skill opens with the lines in `a-review-core/references/adopting.md`, which find the core wherever the plugin is installed. Then write, following `references/skill-parts.md`: two or three finders with clear borders, briefs with examples from this code, a preflight with only the checks this project can fail, a first list of exceptions, stack references, severity thresholds and a slug table. Leave out modes nobody will use. If a sentence would fit any project, it belongs in the core or nowhere.
