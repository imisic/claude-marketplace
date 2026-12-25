---
name: a-self-learner
description: Turn recurring review findings into proposed checks, rules and exceptions, and apply only what you approve.
disable-model-invocation: true
---

# Self-learner

Reviews find problems; this skill stops the same kind from coming back. It reads what reviews recorded, picks the patterns that returned, and proposes one prevention for each. Nothing is written until the user has answered.

**Input:** a project (default: the current repository). `--since YYYY-MM-DD` limits the evidence; pass it to the script in step 1.

**Open a run note first**, so a compaction in the middle keeps the approvals and the phase. A subagent opens none: it would write into the note of the session that started it, which keeps the note itself.

```bash
N="${CLAUDE_SKILL_DIR}/../a-review-core/scripts/skill-run.sh"
bash "$N" start a-self-learner "${CLAUDE_SKILL_DIR}/SKILL.md"; bash "$N" scope "<repo, --since>"; bash "$N" phase "1 what came back"
```

Update `phase` at each step, add `open` with the proposals file's path while the answers are outstanding, and `did` for each approval applied and each ledger entry written.

## 1. What came back

```bash
python3 "${CLAUDE_SKILL_DIR}/../a-review-core/scripts/review_loop_health.py" --repo <path, or . for this one>
python3 "${CLAUDE_SKILL_DIR}/../a-review-core/scripts/review_loop_health.py" --repo <path, or . for this one> --clusters --json
python3 "${CLAUDE_SKILL_DIR}/../a-review-core/scripts/review_loop_health.py" --repo <path, or . for this one> --loose --json
```

The script does the counting over the active log and the archive; don't regroup rows by hand.

- `recurring`: at least 3 confirmed cases on at least 2 dates. A fixed case still counts, because the question is whether the kind of mistake returns. `fresh` is the number since the last learning.
- `noisy`: the same bar for dismissed findings. The check or the finder's instructions are wrong there, not the code.
- `prevented`: the date of the rule or check that was meant to stop it. With `fresh` above 0, it didn't.
- `open` is repair work. Mention the number; it isn't this skill's job.

Verdict OK without noisy checks in its line means nothing new came back. Before you stop there, look at two things the script can't count: `--loose`, once, for one pattern under several names; and the project's memory files `feedback_fp_*` and `feedback_review_*`, where the user has called the same thing a false alarm. Twice is enough for a proposal. With neither, say so and stop, unless the user wants the pass anyway. UNKNOWN is a log without dates: offer `python3 "${CLAUDE_SKILL_DIR}/scripts/migrate-review-log-v2.py" <log>` (it prints a plan first) and stop. NO-CAPTURE: offer to set up capture as in `references/review-log-schema.md`, and stop. Each of these three stops ends the run: `bash "$N" end`.

**One pattern under several names.** `--loose` lists the categories under the bar. Give each a parent: `missing-guard`, `wrong-result`, `stale-state`, `lost-or-partial-write`, `concurrency`, `boundary-input`, `error-hidden`, `leftover-code`, `duplicate-logic`, `text-disagrees-with-code`, `deploy-or-config`, `unknown`. Categories with one parent and the same cause may be one pattern: propose the merge with the other proposals, never merge by yourself. The log keeps its original category. An approved merge goes into `.claude/reviews/slug-aliases.md`, which the script reads.

## 2. Read the evidence

For each pattern open the rows by their `finding_ids`, then the code and the fix commits behind the newest ones. Settle four things:

1. **Is it one cause?** Five findings with the same slug and five causes are not a pattern.
2. **Is it over?** Cases that all predate a refactor or a removed module need nothing.
3. **What exists already?** Search the preflight script, `.claude/rules/`, the review skill, `applied-learnings.md` and `rejected-proposals.md`. A rejected pattern comes back only with new evidence.
4. **Which files are involved?** Ask which rules load for them: `node "${CLAUDE_SKILL_DIR}/../a-rules-optimizer/scripts/verify-rule-globs.js" --for <file>`.

Read those memory files here as well; they hold decisions the user already made.

## 3. Choose one prevention

Start with patterns that have `prevented` set and new cases. Their defence was tried and failed, so another rule isn't the answer:

- The rule exists but doesn't load for the files involved: fix its `paths:`.
- The rule loads and is ignored: add a check, and one line in the rule naming it.
- A check exists and misses the cases: fix its pattern, naming each missed `file:line` and why it slipped through.
- A check exists and does catch them: nobody runs it or acts on it. That is a question for the user, not a third defence.

For the others, ask one question: **can a script tell the bad code from good code here?**

- **Yes: a check.** Run it before proposing. On the code from before a fix it must fire, on today's code it must stay quiet or hit only real cases. State both results. Prefer an existing linter or type checker rule over a new script. Add a rule line only when the check's own message can't say what to write instead.
- **No: a rule**, one or two sentences, in a file that loads where the mistake is made.
- **The code itself invites it** (every caller must remember a second step): propose the code change as a board task. One shared function that clears the cache beats a rule telling ten callers to.
- **Noisy**: narrow the check, or add an exception with its reason. Never a rule.

Leave out what you would not defend. Three good proposals beat fifteen; list the rest in one line each, with the reason.

## 4. One list, one answer

Write all proposals as numbered items to `.claude/reviews/proposals-<date>.md` and show them. Each item has:

- what keeps going wrong, in plain words, with counts, dates and two or three `file:line` examples
- the earlier defence, if one failed
- the exact change as a diff, with its file
- for a check: what it found on the old code and on today's code
- what it costs: a rule's size and where it loads, a check's run time

Failed defences come first, then by number of new cases, then noisy checks, then name merges. The user answers per number: agree applies the change, a comment changes it, disagree rejects it with the reason. Ask and stop. An item without an answer is not approved.

## 5. Apply and record

Apply only what was approved, exactly as shown or as the comment changed it. Rules follow `a-rules-optimizer/references/rule-style-guide.md`; checks and exceptions follow the conventions of the project's review skill. Prove each new check once more after writing it, then run the project's preflight.

Record in `.claude/reviews/`. The script finds an entry by its date and slug, so keep this heading:

```markdown
### 2026-04-19: [cluster subprocess-without-timeout] Timeout required on every subprocess call
Evidence: 10 cases, 2026-01-15 to 2026-04-19, 4 files.
Change: `.claude/scripts/preflight.sh` SUB-01 now covers check_output and Popen.
```

- `applied-learnings.md` for what was applied. A code change goes there with its task ID.
- `rejected-proposals.md` for what was declined, with the user's reason. The script stays quiet about it until 3 new cases appear.
- `unanswered-proposals.md` for what got no answer, with the proposals file's path. It keeps the pattern on the list for the next pass; remove the entry once it is answered.
- Changed your mind about an old entry: add a new one, don't edit history.

Close with: what was applied, what was declined, what is unanswered, how many findings are still open for repair. Committing follows the user's normal rules. Then `bash "$N" end`.
