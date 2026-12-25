# Cutting without losing anything

## What may go

| Cut: the project already says it | Keep: it doesn't |
|-|-|
| Folder layouts, lists of files, classes, routes, partials, tokens | Pitfalls, above all ones that already happened |
| Dependency lists | Why a convention exists |
| General architecture overviews | Conventions that differ from the tool's default |
| Framework defaults, language basics | Exact commands with their flags |
| What one `ls`, one manifest or one search answers | Hosts, access, where a credential lives |
| | Prohibitions and exceptions |
| | What a status or enum value means and permits, even though the list of values can go |

**Check first.** Run the `ls`, read the manifest, search for the pattern. If the text matches, replace it with a pointer (`Models: ls app/src/Models/`) or nothing. If it doesn't match, it isn't a cut but a wrong statement: correct it and report it.

A constraint that applies to part of the tree moves into a scoped rule file. A procedure of several steps moves to a skill only if you can write a `description` with the words that will trigger it; otherwise it stays. A section that a skill already owns goes, with a line naming the skill, and the rest of the file stays.

`CLAUDE.md` files in parent folders load too. Claude Code's `/doctor` also suggests trims; if it has just run, measure and move on.

## What must survive word for word

- dates of incidents, and version numbers
- host names and complete IP addresses
- commands with all flags
- file paths and config keys
- the sentence that says why the rule exists

## Proving it

`scripts/identifiers.sh save <files>` copies the files as they are, uncommitted edits included, and prints the folder. After editing, `scripts/identifiers.sh check <folder> <files>` lists every identifier from the old text that appears in none of the files given. Name all files the text may have moved to.

Each `LOST` line is one of three things: the text moved to a file you didn't name, a list you meant to cut, or a mistake. Restore the last kind. An identifier that vanished with a "derivable" block is often an access fact or command that sat in it.

The check sees words, not meaning. Read the diff for a lost negation, exception or flag.
