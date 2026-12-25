# Shared Reference Files

The following files in this directory are **duplicated** from `a-review-optimizer/references/`:

- `review-dimensions.md`: taxonomy of review categories
- `pattern-detection.md`: detection script library by language

Both `a-review-optimizer` and `a-rules-optimizer` read these. They lived only in `a-review-optimizer` originally, creating a fragile cross-skill dependency. They are now duplicated here so each skill is self-contained.

## When editing one, update the other

If you change `review-dimensions.md` or `pattern-detection.md` in either skill, **update the copy in the other skill in the same commit**. The two copies must stay identical.

Quick parity check, run from this skill's directory:

```bash
diff -q references/review-dimensions.md ../a-review-optimizer/references/review-dimensions.md
diff -q references/pattern-detection.md ../a-review-optimizer/references/pattern-detection.md
```

Both should print nothing (identical). If they diverge, pick the authoritative version and sync.

## Why not a symlink?

Symlinks silently break on some filesystems (NTFS without Developer Mode, some synced drives) and hide the dependency; an editor sees one file and doesn't realize changes propagate. Explicit duplication with this note makes the coupling visible.

## Deliberately not shared: the project-profiling step

The project-profiling step is duplicated on purpose (`a-review-optimizer/SKILL.md` step 3 and its last section; `a-rules-optimizer/SKILL.md` steps 2 and 4). They look for different things, and a shared file would have to ship into both skills, so each skill keeps its own. Audited 2026-10-11 (decision D2); do not re-raise.
