# dev-loop changelog

## 1.4.0

All three skills are rewritten and shorter.

- `/fix` shows the fault before changing anything, and checks every review finding against the code first. "Wrong" and "already fixed" are valid results. It keeps safe, confirmed, unsettled and refuted findings apart, and stops after the same fix fails twice. A confirmed finding with one right answer is applied whatever its severity: Critical fixes no longer wait for a yes unless the fix is a choice.
- `/commit` says what to do when something is already staged by someone else: look first, then commit by path. The table of commit types and the 50 character limit are gone.
- `/ship` no longer calls a review clean when a reviewer failed or a file wasn't read. An open Critical stops the commit, also with `--no-fix`. Fixes are checked again before the commit. It reads the fix and commit rules from the plugin folder. New flag: `--review-only`.

`/ship` still stops at a reviewed commit. Claude Code's own `/ship` pushes and opens a pull request; run this one as `/dev-loop:ship`.

## 1.3.2

Documentation only: full command names (`/dev-loop:fix`), plainer wording, and installation at the top of the README. No behaviour changes.

## 1.3.1

Clearer name, description and keywords for the plugin directory. The README now opens by saying plainly what the plugin does and for whom, and its privacy section separates what the plugin does from how Claude itself handles your conversation. Skill descriptions reworded for accuracy; no behaviour changes. `/ship` is now described correctly: it pauses once, after the review, not before every step.

## 1.3.0

`/fix` now runs a sanity check on every file it changed in a batch before calling it fixed, applies answers the review report already recorded instead of asking again, and ends with open questions as short choices with a recommendation rather than a list you have to answer in free text.

`/ship` no longer asks its own round of questions at the end. Review and fix already asked theirs, so it carries those answers into the final report and only asks when the commit step turns up something new.

## 1.2.0

The skills in this plugin now carry an `agents/openai.yaml` sidecar, so they show up in Codex's skill picker with a proper name and one-line description instead of a raw folder name. All three are explicit-only in Codex as well, matching `disable-model-invocation` on the Claude Code side.

## 1.1.0

`fix`, `commit`, and `ship` are now yours to invoke only. Each one commits, deploys, or rewrites code, and none of that should start because a model judged the moment right. Their descriptions are one line each, written to be read off the slash-command menu rather than to trigger anything.

## Earlier

1.0.0 and before predate this file. See the git history at https://github.com/imisic/claude-marketplace.
