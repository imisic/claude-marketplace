# How rules load, and what follows from it

Measured on Claude Code 2.1.301 (16 October 2026) with one fresh session per action and an `InstructionsLoaded` hook. Measure again on a new major version.

| Action | What loads |
|-|-|
| Session start | Every rule file without `paths:`, every `CLAUDE.md` up the folder tree, and anything named with `@` |
| Read of a matching file, by the Read tool or a single `cat` | The scoped rule |
| Edit of a matching file | The rule, before the edit, because Edit needs a Read first |
| Write of a matching file | The rule, but after the file was written. It can't shape the first version |
| A subagent reads the file | The rule loads in that subagent, not in the main session |
| An action without a matching file: a push, a deploy, a shell command | Nothing |

- One value may hold several globs separated by commas, and braces are expanded first. Both forms, list and comma string, are correct; don't convert them.
- One matching pattern is enough. A dead pattern beside a live one is clutter; a file whose patterns all match nothing never loads.
- `alwaysApply:` is a Cursor key. Claude Code ignores it.
- A shell's `**` behaves differently from the real matcher. Trust only `verify-rule-globs.js` (needs `npm ci --prefix` on the skill's `scripts` folder once). If it suddenly calls most rules dead, suspect the script.

## Scoped or always on

| Give it `paths:` | Leave it always on, and keep it short |
|-|-|
| Reference material: an API shape, a schema, conventions of one layer | A prohibition |
| Without it the answer is a bit worse | Without it something breaks or leaks |
| The work is read, then edit | The work mostly creates files |
| | Access facts, whose absence leads to "I can't reach that host" |

Taking an `@` import out of `CLAUDE.md` drops the file back to its own `paths:`. Decide with this table first, or a prohibition silently stops loading.

A rule repeated in a second file is right when `paths:` hides the original from where the mistake happens. Example: "no inline event handlers" lived in a file for `public/js/**`, and every breach was in PHP views. The copy carries one line naming the original.

## Measure what one file costs

The cost is the sum of all rules one file loads, so measure with `--for`, not per rule file. Look at two numbers: the part every file pays, and the files that pay for several large rules at once. A rule scoped to `src/**/*.py` belongs to the first part. Ask whether a file in the project's simplest layer could break it at all.

Many rules at once are followed less well: in one study ([Prompt Design at Scale](https://arxiv.org/html/2607.19257v1)) the share of answers that satisfied every rule fell steeply between 10 and 40 simultaneous rules. That is a reason to cut dead rules or stop unrelated ones from loading. Shorter wording doesn't lower the number.

## Splitting

Split a file when groups of its sections govern different files. The sign is a long `paths:` list that no single file matches much of. Ask for each section: would somebody working on file X need this? One 62 KB rule with 28 paths became four files, and one adapter's load fell by 43%.

- Each part gets only the paths it governs. Copying the parent's list to every part makes things worse.
- Parts that always load together should be one file.
- Keep the old name on the largest part; `rg -l '<name>\.md'` shows who refers to it. Name the others `<name>-<topic>.md`, in the same folder.
- A prohibition doesn't split by path. Move the reference part out and leave the prohibition broad.
- Narrow paths need upkeep: a new file gets no rule until its path is added. Say so once in `CLAUDE.md`.
- A file whose cost goes up because it finally gets a rule that governs it is a correction, not a loss.
