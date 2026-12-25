# Report template

```markdown
# Code review: <project>, <date>
Scope: <mode>, since <base commit or "working tree">
Coverage: X of Y changed files read in full, A of B KB of diff
Preflight: X checks run, Y with hits, Z broken
Verify: X candidates, Y confirmed (Z proven by running), P plausible, N refuted, U unverified; strict | recall-biased

## Summary                counts by severity
## Critical, High, Medium the six fields of core §7 for each finding
## Low                    one line each: place, what goes wrong, fix
## Not settled          each plausible or unverified candidate: where, what, what would settle it
## Not read             each gap the coverage check or `files_read` shows, and each failed agent
## Left on purpose        confirmed, not acted on: what, why, when to look again
## Refuted                what verification threw out, and why
## Preflight              every hit: confirmed or dismissed with a reason
## Safe automatic fixes   no change in behaviour; everything else needs a decision
## Fix order
```

`Y`, `B` and `base` come from the scope script. "Safe" is applied by a fix skill without asking, so a fix that could change behaviour never goes there.

End by naming any pattern that probably exists elsewhere in the codebase.

## Debt score, only with the project's debt flag

Critical 8, High 4, Medium 2, Low 1; add up, cap at 100, lower is better. 0 pristine, 25 healthy, 50 needs attention, 75 and above stop and fix. Give it per dimension too. The flag tightens thresholds and turns on noisy checks; it doesn't change the scope. The project skill sets the numbers.
