# The parts of a project review skill

Formats for what `a-review-core/references/adopting.md` lists. Leave out what the project doesn't need and say why in one line.

## Flags

| Flag | What it does | Core depth |
|-|-|-|
| `--changed` (default) | Changes since the last review, or uncommitted | medium |
| `--full` | The whole tree in slices, plus the diff angles on recent changes | high |
| `--security-only` | The security finder alone | medium |
| `--debt` | Adds the debt score and stricter thresholds; doesn't change the scope | as the other flag |
| `--all` | `--full` with `--debt`, when the user wants everything | max |

Use the same names in every project. A small codebase where every run is a full run needs no `--full`.

## Scope

The core's scope script serves most projects. Two need their own under the skill's `scripts/` or the project's `.claude/scripts/`: one whose changes are mostly files nobody reviews (uploads, vendored code), and one whose code sits in more than one repository. Its output has the core script's fields, and the list the finders get is in `files`, because the core's scripts read that key.

## Finders

| Finder | Owns | Does NOT check |
|-|-|-|
| Security | injection, who may do what, secrets, uploads, outgoing requests | how errors are structured, types, dead code |
| Architecture | layers, registration, error structure, resource cleanup, migrations | injection, types |
| Quality | wrong results, types, duplication, dead code | anything the other two own |

Two or three; four only with a reason. No finding may have two owners. Mark security and data finders `sensitive: true` for the core's script. Assign each diff angle to one finder.

A brief (`references/agent-<name>.md`) names what this codebase gets wrong, with real places as examples, and which other files show it done right.

## Preflight

One script, one table: check prefix, owner. Every prefix the script emits is in the table and the other way round. A count above zero that is accepted has a baseline with its date and reason.

## Exceptions (do not flag)

One list, in the shared context file that finders and verifiers both get:

```markdown
- Models build SQL through `Model::query()`, which binds every value. Reaches: every call of it, not raw `Database::` calls. See `app/src/Core/Model.php`.
```

Each has its reason, how far it reaches and a place to look. Add one only for something shown to be safe. "Not enough evidence", "not in scope" and "debt we accept" are dismissals for the log, not exceptions. An exception that is too wide hides real bugs; when a bug was found behind one, narrow it.

## Stack references

`references/stack-<name>.md`, loaded when changed paths match:

| Changed paths | Reference | For |
|-|-|-|
| `**/*.php` | `stack-php.md` | all |
| `public/assets/js/**` | `stack-browser-js.md` | Quality, Security |
| `database/migrations/*.sql` | `stack-sql-migrations.md` | Architecture |

Each entry is a trap with a way to see it: a command and what its output means, or one file to compare with. They belong to the project; a shared one would be too general to help.

## Rules by subject

If the project's rules are split by subsystem, a table says which finder gets which rule file. Hand over the file, never a summary.

## Slices for `--full`

| Slice | Paths | Finders | Rules | References |
|-|-|-|-|-|

Each at most about 100 files or 11,000 lines, together every tracked source file. See `a-review-core/references/whole-tree.md`.

## Thresholds

What counts as Critical, High, Medium and Low here, by effect on this project's users and data. File and function limits, and the stricter ones for `--debt`.

## Slugs (`references/capture-slugs.md`)

`| Slug | Checks | Meaning |`, slug in backticks. One pattern, one slug, lowercase with dashes, naming the defect and not the file. Everything in backticks in a table row counts as a slug for the capture script's spelling check, so write file names and values there without them. Two slugs that turn out to be one pattern are joined in `.claude/reviews/slug-aliases.md`, never by editing the log. Start with the ones that fit and add the project's own:

`sql-injection-string-concat`, `xss-unescaped-output`, `missing-csrf-validation`, `missing-authorization-check`, `hardcoded-secret`, `non-constant-time-compare`, `missing-url-protocol-validation`, `unsafe-deserialization`, `subprocess-without-timeout`, `command-injection-interpolation`, `path-traversal-unchecked`, `swallowed-exception`, `missing-cache-invalidation`, `split-transaction-orphaned-state`, `lost-update`, `data-access-outside-layer`, `missing-registration`, `toctou-filesystem`, `missing-null-check`, `value-exceeds-column`, `unbounded-query-no-limit`, `n-plus-one-query`, `duplicate-logic`, `dead-code`, `stale-doc-comment`, `stringly-typed-value`.

## Architecture diagrams

Only for a project with real layers, only on `--full`: a Mermaid graph of the edges between layers with violations in red, and a score with weights the project chose. The session running the review draws both after the workflow, from the code and the confirmed findings: the workflow returns findings only, so a graph made by a finder is lost.
