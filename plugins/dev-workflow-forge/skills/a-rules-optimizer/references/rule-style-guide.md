# How to write a rule file

```markdown
---
paths:
  - "src/web/**/*.py"
  - "src/dashboard.py"
---

# Web layer

- Call `invalidate()` before every `st.rerun()`, or the page shows the old rows. Reference: `src/web/state.py`
```

Without `paths:` a file loads every session. Both `paths:` forms, the list above and one line with commas, are fine; keep the one the project uses. An entry can be a single file. `how-rules-load.md` says which files should have `paths:`.

## A rule

- One instruction per bullet, for the moment of writing: what to do, or what not to do and what to do instead.
- Specific enough to tell whether code breaks it, general enough for more than one line. "All YAML goes through ConfigManager, never `yaml.load()`", not "write secure code" and not "line 42 must be parameterized".
- A reason when it isn't obvious, in the same bullet. Text without a reason gets deleted by the next person who tidies up. An incident date stays when it is the reason.
- Plain words. Capitals and "critical" make every rule equally loud.
- No code block longer than one line; point to a file that does it right.
- About what is there now, not what the project hopes to become.

Two other forms are rules as well. Keep them:

- **Steps for something done again and again**, such as adding a content type: a numbered list at the end of the file, each step pointing to the file with the details.
- **Facts of the domain**: which status allows sending, what `NONE` means compared to `NULL`, what must be true across two tables. The code can't show these, and they are usually the most valuable rules. The list of values itself can go; what each one permits stays.

## Files

Group by subject (`security.md`, `database.md`), by layer if the layers really have different rules (`controllers.md`, `repositories.md`), or by platform in a shared repository (`be-security.md`, `mo-components.md`). Don't mix the three. Keep what the project has.

Scope to where source lives: `src/**/*.py`, not `**/*.py`. Scope a subsystem's rule to the files that implement it.

`CLAUDE.md` lists the files in a table: name, scope, one line on what it covers. Names only. `@.claude/rules/x.md` would load the file always, whatever its `paths:` say.

## Signs that something is wrong

- It explains the framework instead of this project.
- One file covers unrelated subjects, or two files always load together.
- The same rule in two files, without `paths:` hiding one of them.
- A list of files, classes, routes or tokens.
- A line number, a count or a name that no longer matches.
- A set of rules that somebody who never read this code could have written.
