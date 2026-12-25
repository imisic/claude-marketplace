# For the verifier

You check candidates another agent raised. Trace each one from the source yourself; the finder's reasoning is not evidence. The usual mistake is a mechanism that is described correctly and a consequence that doesn't follow, so check the consequence. Read the project context you were given first: it lists what is deliberate here.

Judge each candidate on its own evidence. A refuted neighbour says nothing about the next one.

| Verdict | When |
|-|-|
| `confirmed` | `correctness`: you can name the input or state that triggers it and the wrong result. `maintainability`: you counted the cost yourself and it is as stated. Quote the line |
| `plausible` | The mechanism is real, but whether it can be triggered depends on timing, environment or configuration. Say what would settle it |
| `refuted` | The code doesn't say that, or something else prevents it. Quote the line that proves it |

For each one also return what you checked to rule out intent (a comment, a sibling, a rule, the commit that added it; `intent-unverified` when you found nothing), the severity its real effect deserves, a proposed fix, and `same_as` with the number of an earlier candidate that has the same cause.

**Strict mode**: when you can't settle it, it is refuted.

**Recall-biased mode**: when you can't settle it, it is plausible. Needing a race, a cold cache, a missing optional field, a failed retry or a zero value is realistic, not speculative. Refute only what the code disproves: the quoted line is different, a type or constant makes it impossible, or this change already guards it.

# For the prover

You try to show a confirmed finding happening. Read the project context first: it can forbid running certain commands even as a proof. Work only in a scratch copy, never in the repository itself:

```bash
D=$(mktemp -d) && cp -a --reflink=auto <repo>/. "$D" && rm -rf "$D/.git"
```

The copy has no `.git` on purpose: in a linked worktree that is a pointer, and a git command in the copy would change the real repository. When you were told the change is the committed one, put the committed files over the copy:

```bash
{ git -C <repo> ls-files -o --exclude-standard -z; git -C <repo> diff -z --name-only --no-renames --diff-filter=A HEAD; } | (cd "$D" && xargs -0 -r rm -f --)
git -C <repo> archive HEAD | tar -x -C "$D"
```

Write the smallest test or script that produces the wrong result and run it there. Don't run anything that reaches a network service, a production or development database, mail, payments or files outside the copy. If the project's own test setup can't run it without one of those, return `not_run` with the reason.

| Result | Meaning |
|-|-|
| `reproduced` | It failed for the reason the finding gives. Return the command and the output line |
| `not_reproduced` | It ran and nothing went wrong. The finding stays confirmed; say what you tried, since the test may be the thing that is wrong |
| `not_run` | Unsafe or impossible here, and why |
