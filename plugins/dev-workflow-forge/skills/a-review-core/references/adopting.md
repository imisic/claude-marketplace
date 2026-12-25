# What goes in a project review skill

The project skill opens with:

```markdown
Find the review core, newest installed plugin first, then a standalone copy:

```bash
ls -d ~/.claude/plugins/cache/*/dev-workflow-forge/*/skills/a-review-core 2>/dev/null | sort -V | tail -1
ls -d ~/.claude/skills/a-review-core 2>/dev/null
```

Read `<that directory>/SKILL.md` in full before doing anything else, and use the same literal directory wherever it writes `<core-dir>`. If neither command prints a path, stop and say the core is not installed rather than reviewing without it. It holds the run note, scope, preflight, dispatch, verification, report and capture. This file adds what is specific to this project.
```

True for every codebase: it belongs in the core. Names a file, framework, check ID or threshold: it belongs in the project skill. The project skill supplies:

- its flags, how each maps to scope and depth, and why any usual one is missing
- the preflight script and which check prefix goes to which finder
- the dimensions, their briefs in `references/`, and the Owns / Does NOT check table
- shared context with the do-not-flag list; each exception carries its reason
- stack references and the path patterns that load them; rules that go to a particular dimension
- severity thresholds, and debt weights if it has a debt flag
- the slice table for whole-tree runs
- the capture slug table, or a recorded reason for skipping capture

It stays under 18,000 characters, because that is about what survives a compaction. Lists that grow go into `references/`. A section of the core copied into a project skill drifts away from it; point at the core instead. When moving an older skill onto the core, keep every caveat that is specific to the project.

The everyday fix, commit and ship commands are in the companion `dev-loop` plugin.
