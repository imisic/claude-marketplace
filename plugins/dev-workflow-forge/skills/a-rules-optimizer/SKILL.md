---
name: a-rules-optimizer
description: Audit and update .claude/rules/ and CLAUDE.md to match the codebase; use --audit-only for a report without edits.
disable-model-invocation: true
---

# Rules optimizer

Makes a project's rules true, short and present where the mistake is made. A wrong rule is worse than none: agents follow it over the code in front of them. A rule nobody needs costs every session that loads it.

**Input:** the project in the current directory. `--audit-only` reports and changes nothing in the project. `--sync` does steps 1 to 3, then 6 and 7, and adds or cuts nothing.

**Open a run note first**, so a compaction in the middle doesn't lose the later steps. With `--audit-only` leave out every run note command, the `end` too: it may run inside another run. A subagent opens none either: it would write into the note of the session that started it, which keeps the note itself.

```bash
N="${CLAUDE_SKILL_DIR}/../a-review-core/scripts/skill-run.sh"
bash "$N" start a-rules-optimizer "${CLAUDE_SKILL_DIR}/SKILL.md"; bash "$N" scope "<repo, flags>"; bash "$N" phase "1 history"
```

Update `phase` at each step. Add `did` for each rule file finished, each snapshot folder, and each decision the user made; `open` for a question that waits.

**What must hold throughout**

- Read `git status` first. A rule file with someone else's uncommitted changes is not edited; hand over the change instead.
- The user wrote these rules from experience. Keep the wording, order and file names of everything that is right.
- Never remove or weaken a prohibition, an exception or a reason because the code violates it. Repeated code can be a repeated mistake.
- The global `~/.claude/CLAUDE.md` and files outside the repository need the user's yes first.

## 1. What happened since the last pass

The history shows which rules are wrong, ignored or missing. Read it before judging any rule.

- The last pass: the stamp at the end of a rule file, `<!-- rules-optimizer: audited YYYY-MM-DD -->`. No stamp: the last three months.
- `python3 "${CLAUDE_SKILL_DIR}/../a-review-core/scripts/review_loop_health.py" --repo . --clusters --json`: patterns that came back, and which of them already had a rule (`prevented`). Read the findings behind them in `.claude/reviews/`, and reports from the same period.
- `.claude/reviews/applied-learnings.md` and `rejected-proposals.md`: what was already decided. The review skill's exception list (`references/context.md`), its briefs and its preflight checks too: they hold decisions about the same subjects, and a rule must not contradict an accepted exception.
- Fix commits since then, `git log --since=<date> --grep='fix' --stat`, and commits that changed how something works: a renamed layer, a new subsystem, a removed feature.
- The project's memory: `feedback_*` files hold corrections the user gave.

Check each entry against today's code. Old findings describe old code. Note for every one that still holds: is there a rule, is it right, and does it load for the files involved?

## 2. Is every statement true?

Read every rule file and every `CLAUDE.md` that loads here, completely. For each statement about the code, look at the code:

- Does the file, class, function, command, flag, config key and number still exist and still say this?
- Does the code follow it? If not, find out which one is right: the commit that changed it, a comment, the newest siblings. A rule that the project deliberately left behind is wrong. A rule the code breaks by mistake is right, and the breach is a finding to report.
- Do two rules contradict each other? Does a rule contradict the global file or a skill?

With more than about eight rule files, give agents one or two files each (`sonnet`) to check statement by statement, returning the statement, the evidence as `file:line`, and true, false or can't tell. Decide yourself on everything that isn't plainly true.

Prefer a pointer to a fact that moves: a class name survives edits, a line number or a count doesn't.

## 3. Does it load where it is needed?

```bash
npm ci --prefix "${CLAUDE_SKILL_DIR}/scripts"              # once after installing or updating the plugin
S="${CLAUDE_SKILL_DIR}"
node $S/scripts/verify-rule-globs.js                       # every pattern, dead ones listed
node $S/scripts/verify-rule-globs.js --for <file>          # what one file loads, with total bytes
node $S/scripts/verify-rule-globs.js --files-from <list>   # the same for many files
node $S/scripts/verify-rule-globs.js --bridge              # the rule list in AGENTS.md
```

Read `references/how-rules-load.md` before changing any `paths:`. In short: a rule without `paths:` loads every session. A rule with `paths:` loads after a matching file was read or written, so it comes too late for the first write of a new file and never for an action without a file. Reference material gets `paths:`; prohibitions, access facts and rules for work that mostly creates files stay always-on and are kept short.

Look for: patterns that match nothing; a rule that names a file it doesn't load for; findings from step 1 in files where their rule doesn't load; `@.claude/rules/…` in `CLAUDE.md`, which loads the file always; and a new folder no pattern covers.

Measure five or six typical files with `--for` and note the bytes. A file that loads several large rules at once is where a split pays.

## 4. What is missing?

Add a rule only for one of these, and name which one in the report:

1. A mistake that was made at least twice, or once with serious damage.
2. Something the user requires.
3. A fact that matters and that the code doesn't show: what a status value permits, an order that must hold, an outside system's behaviour, why the obvious way is wrong here.

A subject without a rule isn't a gap. A rule that says what any competent developer or the linter already does is cost without effect. If a script can detect the mistake, propose the check instead, or the check with one line of rule.

A pattern you only observed is a proposal for the user, not a rule.

**No rules yet:** read the code, `README`, configuration, history and any review log, then write only what passes the three tests. Expect a few short files. One about security that always loads is usual; the others follow the project's own subsystems. `references/review-dimensions.md` and `references/pattern-detection.md` help to look around; they are not a list to fill.

## 5. What can go?

Read `references/trim-and-verify.md` before cutting. It holds what may be cut, what must survive word for word, and the check that proves it did.

Candidates: what `ls`, a manifest or one well-known file answers; restated framework defaults; the same rule in two files (unless `paths:` hides one from where it is needed); a procedure that belongs in a skill; and history that no longer explains anything. `CLAUDE.md` should stay under 200 lines.

## 6. Write

Follow `references/rule-style-guide.md`. In `--audit-only`, stop at the report.

1. Save the files as they are: `bash "${CLAUDE_SKILL_DIR}/scripts/identifiers.sh" save <files>`; put the folder it prints in the run note.
2. Work in this order: wrong statements, load place, missing rules, cuts. Finish one file before the next.
3. Splitting a file: each new file gets only the paths its own text governs, and the original name stays on the largest part.
4. Changes to what a rule demands, a removed prohibition, and every rule under "requires" or "only observed" need the user's yes, unless they already gave it. With several, number them so each gets its own answer. Corrections of plain facts don't need one.
5. Update the rule table in `CLAUDE.md` if files changed. `AGENTS.md` stays as it is: report what `--bridge` prints.
6. End each audited rule file with the stamp, replacing the old one.

## 7. Check and report

```bash
S="${CLAUDE_SKILL_DIR}"
bash $S/scripts/identifiers.sh check <saved folder> <all files the text may have moved to>
node $S/scripts/verify-rule-globs.js                       # read the whole output, not only the exit code
node $S/scripts/verify-rule-globs.js --split HEAD:.claude/rules/<old>.md --into <new>.md …   # after a split
```

Read the diff once for what no script sees: a lost "not", a lost exception, a lost flag. Repeat the measurements from step 3 on the same files.

After more than a handful of corrections, let a reader with a fresh context read the finished files cold, ideally a different model (Codex, if you have it). It gets the paths and one question, which statements the code contradicts, and not what you changed. A second read like this finds wrong sentences the pass itself wrote. Check each of its findings in the code before you correct it. If you skip it, say so in the report.

Then ask what is still wrong in the rules after this pass. If something is, do it now or name it. The report is about the rules only:

- **Corrected:** each wrong statement, and what is true, with evidence
- **Moved or rescoped**, and for which files it now loads
- **Added:** each rule and which of the three tests it passed
- **Cut**, and why nothing is lost
- **Cost:** bytes always loaded, and bytes for the measured files, before and after
- **Your decision:** what waits for a yes
- **Left in the rules:** what remains to be done, or "nothing"

Bugs in the application found on the way go in one line each at the end; this skill doesn't fix them. Then `bash "$N" end`.
