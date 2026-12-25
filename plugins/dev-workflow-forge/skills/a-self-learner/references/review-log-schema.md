# Review Log Schema

The `.claude/reviews/` directory holds per-project review history that `a-self-learner` consumes. Each project owns its own directory, no cross-project sharing.

## Directory layout

```
.claude/reviews/
├── review-issues.jsonl           Append-only log of findings and fixes.
├── review-issues-archive*.jsonl  Older rows, where a project moved them. Every count reads both.
├── applied-learnings.md          What was changed to stop a pattern.
├── rejected-proposals.md         What the user declined, with the reason.
├── unanswered-proposals.md       Proposals still waiting, same heading format. Keeps a pattern on the list.
└── slug-aliases.md               Optional. Approved merges and names to keep separate.
```

All of them are tracked in git. Rows are never edited or removed.

## Setting up capture in a project

1. Save the wrapper below as `.claude/scripts/capture-finding.sh` and make it executable.
2. Create `applied-learnings.md` and `rejected-proposals.md` with a heading line each.
3. The project's review skill calls it once per confirmed or dismissed finding (core §10) and holds a slug table in `references/capture-slugs.md`. The project's fix skill calls it with `--action fixed --resolves <finding_id>`.

```bash
#!/usr/bin/env bash
# Newest installed plugin first, then a standalone copy.
d=$(ls -d "$HOME"/.claude/plugins/cache/*/dev-workflow-forge/*/skills/a-self-learner 2>/dev/null | sort -V | tail -1)
exec bash "${d:-$HOME/.claude/skills/a-self-learner}/references/capture-finding.sh" "$@"
```

## Schema versions

Every row written now carries `"schema": 2`. A row with no `schema` key is v1 and stays readable: v1 is a strict subset of v2, so nothing needs rewriting to be parsed. Treat a missing `schema` as `1`.

v2 adds three things v1 could not express, each of which caused a real misreading:

| Added | Why |
|-|-|
| `type` (`finding` / `resolution`) | v1 had no row type, so fix rows were detected by the `FIXED:` message prefix on one project and by `skill` ending in `-fix` on another, while six projects wrote none at all. A line count was not a finding count, and both heuristics were wrong somewhere. |
| `disposition` (`confirmed` / `dismissed`) | v1 had only `whitelisted`, set solely when a caller passed `--whitelisted`, which almost nobody did. Every row read `false`, including dismissed ones. One project resorted to encoding the disposition in the slug itself (`xss-unescaped-output-false-positive`), which corrupts the clustering key. |
| `resolves` + `fix_commit` | v1 pairing was `(category, file)` guesswork. It mispairs when one file holds two findings of one category, and v1 rows had no id to match on, so a fixed finding could not be told from a recurring one. |

**Do not backfill by guessing.** The migration fills `resolves` only where the pairing is unambiguous, and leaves it absent otherwise. An absent `resolves` means unknown, never unfixed.

## Row types

### `type: "finding"` (the default)

What a review confirmed. Same shape as v1 plus `schema`, `type` and `disposition`. This is the row that clusters.

### `type: "resolution"`

A later statement *about* an earlier finding: it was fixed, dismissed, or is now covered by a check or rule. Resolution rows never cluster and never count toward recurrence. They carry:

| Field | Type | Meaning |
|-|-|-|
| `action` | enum | `fixed` / `dismissed` / `covered` / `wont-fix` |
| `resolves` | string | `finding_id` of the row being resolved. Absent when the pairing is unknown. |
| `fix_commit` | string | Commit SHA that carried the fix, when known |
| `covered_by` | string | Check ID or rule file that now prevents recurrence (`SEC-14`, `.claude/rules/security.md`) |
| `note` | string | One line of human context |

A resolution row repeats `category`, `category_hash` and `file` from its finding so that `(category, file)` pairing still works as a fallback where `resolves` is absent.

**The state of a finding is derived, never stored on the finding.** A finding is open unless a resolution row resolves it. Storing a mutable `status` on an append-only log would mean rewriting history in place, which is what made one project's rows ambiguous: the self-learner stamped `covered_by` onto the original finding, so the row simultaneously claimed to be evidence of a problem and a record of its fix.

A resolution with `resolves` closes exactly that finding. One without it closes the earlier findings with the same category and file. Only `action: covered` or an entry in `applied-learnings.md` says that something now prevents the pattern; a fix does not.

## review-issues.jsonl: one JSON per line

Every line is a complete JSON object. No arrays, no pretty-printing across lines. This makes `wc -l`, `grep`, `head`, and `jq -c` work naturally.

### Required fields

| Field | Type | Meaning |
|-|-|-|
| `schema` | integer | Schema version, `2` for anything written now. Absent means v1. |
| `type` | enum | `finding` or `resolution`. Absent means `finding` (v1 rows). |
| `disposition` | enum | `confirmed` or `dismissed`, on `finding` rows. Only `confirmed` rows cluster. |
| `dismiss_reason` | string | Why a `dismissed` finding was dismissed, from `--dismissed "<reason>"`. This is what a false-positive proposal is built from, so a dismissal without one teaches nothing. |
| `date` | ISO 8601 date (YYYY-MM-DD) | When the finding was produced |
| `project` | string | Project name (e.g. `myapp`, `otherapp`) |
| `skill` | string | Which review skill produced it (e.g. `myapp-review`, `otherapp-review`) |
| `run_id` | UUID or timestamp | Groups findings from the same review run |
| `finding_id` | UUID | Unique per finding |
| `dimension` | enum | `security` / `architecture` / `quality` (wrong results included) / `performance` / `other` |
| `severity` | enum | `critical` / `high` / `medium` / `low` / `info` |
| `category` | string | Short slug: the pattern class (e.g. `subprocess-without-timeout`, `st-rerun-without-invalidate`, `raw-sql-with-interpolation`). **Stable across runs**, this is the clustering key. |
| `file` | string | Repo-relative path |
| `line` | integer | Line number (1-based); use 0 if file-level without a line |
| `message` | string | Human-readable description of the issue |
| `category_hash` | string (sha256 hex, 16 chars) | Pre-computed `sha256(category)[:16]`, a pure function of the `category` slug, for fast grouping. The capture helper fills this. |

### Optional fields

| Field | Type | Meaning |
|-|-|-|
| `fix_proposed` | string | The proposed fix shown to the user |
| `agent` | string | Which review agent flagged it (e.g. `security`, `architecture`) |
| `check_id` | string | Preflight check that surfaced it (e.g. `SEC-14`, `SUB-01`) |
| `whitelisted` | boolean | **Superseded by `disposition`.** Kept so v1 rows still parse and so a v2 writer can set it alongside `disposition: dismissed`. Never read it alone: on most v1 logs it is `false` on almost every row regardless of what actually happened. |
| `confirmed_by_user` | boolean | True if the user explicitly acknowledged the finding during review |
| `evidence` | string | The command run or the file:line read that supports the claim, e.g. `build check -> exit 1` or `read OrderRepository.php:79-95, no $afterId param` |

`evidence` exists because two passes over one method can reach opposite verdicts, and without the read behind each claim the log can't settle it. Fill it whenever a finding rests on a judgement rather than on a preflight hit (a preflight hit already has `check_id`).

### Example lines

```json
{"date":"2026-04-19","project":"myapp","skill":"myapp-review","run_id":"r-20260419-1","finding_id":"f-9a2c","dimension":"security","severity":"high","category":"subprocess-without-timeout","file":"src/core/backup_engine.py","line":142,"message":"subprocess.run() without timeout=","fix_proposed":"add timeout=30","category_hash":"a3f1c2b4d5e6f789","agent":"security","check_id":"SUB-01"}
{"date":"2026-04-19","project":"myapp","skill":"myapp-review","run_id":"r-20260419-1","finding_id":"f-9a2d","dimension":"architecture","severity":"medium","category":"st-rerun-without-invalidate","file":"src/web/views/dashboard.py","line":88,"message":"st.rerun() without preceding invalidate()","fix_proposed":"invalidate() then st.rerun()","category_hash":"b7e2f3a4c5d6e890","agent":"architecture","check_id":"WEB-03"}
```

## `category_hash` computation

The capture helper computes `category_hash = sha256(category.lower())[:16]`, a pure function of the lowercased `category` slug, nothing else:

```bash
HASH=$(printf '%s' "$CATEGORY" | tr '[:upper:]' '[:lower:]' | sha256sum | cut -c1-16)
```

Lowercasing is so `Dead-Code` and `dead-code` co-cluster (case is not semantic in a slug). `category` is the **load-bearing clustering key**, so the hash deliberately excludes:

- **The free-text `message`**: it carries method names, file paths, and identifiers that vary per finding. Hashing it fragmented a single pattern class into dozens of hashes (e.g. `method-over-30-lines` → 71 hashes), defeating grouping. This was an earlier bug.
- **The `dimension`**: the same pattern is tagged `architecture` by one agent and `quality` by another (~4% of categories drift this way), which would re-split the cluster.

When this definition changes, recompute the hash for old rows so old and new captures still group together.

**Cross-implementation invariant.** Any code that recomputes the hash (the python backfill, an alternate capture path) MUST produce byte-identical output: `hashlib.sha256(category.lower().encode("utf-8")).hexdigest()[:16]`. The shell `printf '%s'` emits no trailing newline, so the hashed bytes are exactly the lowercased category string, no separator, no newline.

**The capture helper enforces slug hygiene at write time, when a project opts in.** Drop a `capture-slugs.md` at `.claude/skills/<skill>/references/` with a `| Slug | Pattern | Usual agent |` table, and every capture whose `--category` is absent from it prints a warning naming the closest existing slugs and appends the slug to `.claude/reviews/unknown-slugs.txt`. It never blocks, because refusing a finding mid-review costs more than a drifted slug, and `--new-slug` silences it when the new slug is deliberate. A project with no such file gets no check.

**One pattern, one slug.** Near-duplicates (`inline-event-handler` and `inline-event-handler-in-view`) split a pattern into groups that each stay under the bar. The learning pass proposes merges; approved ones go here:

```markdown
## Merged
- `inline-event-handler-in-view` <- `inline-event-handler`, `inline-event-handler-js` (2026-08-29, approved)

## Keep separate
- `method-over-30-lines` vs `method-over-50-lines` (different limits, deliberate)
```

## Ledgers

Append only. The heading is what `review_loop_health.py` reads: a date and `[cluster <slug>]`, or `[clusters a, b]`. The format is in `../SKILL.md` step 5.
