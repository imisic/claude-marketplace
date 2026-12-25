export const meta = {
  name: 'project-review',
  description: 'Find problems with one agent per dimension, check every candidate with a second agent, prove the serious ones by running them',
  phases: [
    { title: 'Find' },
    { title: 'Verify', model: 'sonnet' },
    { title: 'Go deeper', detail: 'variants of serious findings, missed bugs, unread code' },
    { title: 'Prove', detail: 'run Critical and High findings in a scratch copy', model: 'sonnet' },
  ],
}

// Input and output are described in skills/a-review-core/SKILL.md §3. Models are named on every call: an unnamed one
// follows CLAUDE_CODE_SUBAGENT_MODEL, which can quietly put a whole review on the wrong model.
const { refs: REFS, repo, scope, depth = 'medium', wholeTree = false, finders = [], context = [], known = [] } = args || {}
if (!REFS || !repo || !scope || !finders.length) throw new Error('args needs refs, repo, scope and at least one finder, as a JSON object')
if (!['medium', 'high', 'max'].includes(depth)) throw new Error(`depth is medium, high or max, not ${depth}`)

const DEEP = depth !== 'medium'
const PER_VERIFIER = 5
// On a whole-tree run the slices read the disk; a finder marked `diff` reads the change, like a normal run.
const onDisk = f => wholeTree && !f.diff
const finderSeat = f => ({ model: onDisk(f) && f.sensitive ? 'opus' : 'sonnet', effort: 'high' })
const CHECKER = { model: 'sonnet', effort: 'medium' }
const SEVERITY = { enum: ['critical', 'high', 'medium', 'low'] }
const object = (properties, optional = []) => ({ type: 'object', properties, required: Object.keys(properties).filter(k => !optional.includes(k)) })
const text = { type: 'string' }

const FOUND = object({
  candidates: { type: 'array', items: object({ file: text, line: { type: 'integer' }, severity: SEVERITY, summary: text, kind: { enum: ['correctness', 'maintainability'] }, impact: text }) },
  preflight: { type: 'array', items: object({ check: text, confirmed: { type: 'boolean' }, reason: text }) },
  files_read: { type: 'array', items: text },
})
const VERDICTS = object({
  verdicts: {
    type: 'array',
    items: object({ n: { type: 'integer' }, verdict: { enum: ['confirmed', 'plausible', 'refuted'] }, severity: SEVERITY, evidence: text, intent_ruled_out: text, proposed_fix: text, same_as: { type: 'integer' } }, ['same_as']),
  },
})
const PROOFS = object({ proofs: { type: 'array', items: object({ n: { type: 'integer' }, result: { enum: ['reproduced', 'not_reproduced', 'not_run'] }, detail: text }) } })
const GAPS = object({ gaps: { type: 'array', items: object({ what: text, why: text }) } })

const list = paths => paths.map(p => `- ${p}`).join('\n')
const place = c => `${c.file}:${c.line}`
const numbered = cs => cs.map(c => `${c.n}. ${place(c)} [${c.severity}, ${c.kind}] ${c.summary}\n   Impact: ${c.impact}`).join('\n')
const where = disk => `Repository: ${repo}\nScope: ${scope} (JSON; "files" is the list, "diff" is the command that shows the change; a listed file missing from the diff is new).${disk ? ' This is a whole-tree run: read the files as they are on disk.' : ' When "at" is "HEAD", the change under review is the committed one: read a file that `git status` lists as modified with `git show HEAD:<path>`.'}`
const already = cs => cs.length ? `\n\nAlready reported, so don't report these again:\n${cs.map(c => `- ${typeof c === 'string' ? c : `${place(c)} ${c.summary}`}`).join('\n')}` : ''

const failed = []
const filesRead = new Set()
const preflight = []
let count = 0

async function find(f) {
  const seat = finderSeat(f)
  const prompt = `Review code as the "${f.key}" finder. Read ${REFS}/finder.md first and follow it.\n\n${where(onDisk(f))}\n\nRead these before the code:\n${list(f.read || context)}\n\nYour part:\n${f.brief}${already(f.known || known)}`
  const r = await agent(prompt, { label: `find:${f.key}`, phase: f.phase || 'Find', schema: FOUND, ...seat }).catch(e => { log(`find:${f.key} failed: ${e.message}`); return null })
  if (!r) { failed.push(`find:${f.key}`); return [] }
  r.files_read.forEach(p => filesRead.add(p.startsWith(`${repo}/`) ? p.slice(repo.length + 1) : p))
  preflight.push(...r.preflight.map(p => ({ ...p, finder: f.key })))
  return r.candidates.map(c => ({ ...c, finder: f.key, disk: onDisk(f) }))
}

/** Batches of one file in one state (disk or commit), so a verifier reads the file once and different files are checked at the same time. */
function byFile(items, size) {
  const groups = new Map()
  for (const c of items) { const key = `${c.disk} ${c.file}`; groups.set(key, [...(groups.get(key) || []), c]) }
  return [...groups.values()].flatMap(g => Array.from({ length: Math.ceil(g.length / size) }, (_, i) => g.slice(i * size, (i + 1) * size)))
}

async function verify(candidates) {
  // Sorted by place so that two reports of one cause land in the same batch, where same_as can name them.
  const all = candidates.map(c => ({ ...c, n: ++count })).sort((a, b) => a.file.localeCompare(b.file) || a.line - b.line)
  const mode = DEEP ? 'recall-biased' : 'strict'
  const done = await parallel(byFile(all, PER_VERIFIER).map(batch => async () => {
    const label = `verify:${batch[0].file.split('/').pop()}`
    const r = await agent(`Check these candidates from a code review. Read "For the verifier" in ${REFS}/verifier.md first and follow it in ${mode} mode.\n\n${where(batch[0].disk)}\n\nProject context:\n${list(context)}\n\nCandidates:\n${numbered(batch)}`,
      { label, phase: 'Verify', schema: VERDICTS, ...CHECKER }).catch(e => { log(`${label} failed: ${e.message}`); return null })
    if (!r) failed.push(label)
    return batch.map(c => ({ ...c, verdict: 'unverified', ...((r && r.verdicts.find(v => v.n === c.n)) || {}) }))
  }))
  return done.filter(Boolean).flat()
}

const serious = c => c.verdict === 'confirmed' && ['critical', 'high'].includes(c.severity) && !c.same_as

// All finders finish before verification: candidates from different finders are checked together, one file at a time.
phase('Find')
const first = (await parallel(finders.map(f => () => find(f)))).filter(Boolean).flat()
log(`${first.length} candidates from ${finders.length} finders`)
let results = await verify(first)

let gaps = []
if (DEEP) {
  const more = []
  const roots = results.filter(serious)
  // One hunter per file with serious findings; related causes sit together and the hunter sees them all.
  byFile(roots, 3).forEach((batch, i) => more.push({
    key: `variants-${i + 1}`, phase: 'Go deeper', sensitive: true, read: context, known: results.filter(c => c.verdict !== 'unverified'),
    diff: !batch[0].disk,
    brief: `These findings are confirmed:\n${numbered(batch)}\nSearch the whole repository for the same cause elsewhere. For this cause the rule about code the change did not touch does not apply: the same call with other arguments, a sibling written the same way, the same assumption in another module. Skip a cause that can only exist in one place. At most 6 candidates for each.`,
  }))
  if (depth === 'max') more.push({
    key: 'sweep', phase: 'Go deeper', sensitive: true, read: context, known: results,
    brief: 'The first pass is done. Report only what it missed, at most 8 candidates, and nothing if there is nothing. Look at moved code that lost a guard, defaults evaluated once, a lock that covers less than before, checks with side effects, tests whose setup and cleanup differ, and changed config defaults.',
  })
  const [extra, critic] = await parallel([
    async () => (await parallel(more.map(f => () => find(f)))).filter(Boolean).flat(),
    async () => depth !== 'max' ? null : agent(`Name code in scope that this review did not read. Report gaps, not bugs.\n\n${where(wholeTree)}\n\nThe finders covered:\n${finders.map(f => `- ${f.key}: ${f.brief.slice(0, 400)}`).join('\n')}\n\nFiles read in full:\n${list([...filesRead])}\n\nLook for an entry point, route, job or command nobody opened; a second path to the same effect (batch, import, export, retry, migration, admin) when only the main one was read; a delete, restore, revoke or expiry nobody traced.`,
      { label: 'coverage', phase: 'Go deeper', schema: GAPS, model: 'sonnet', effort: 'high' }),
  ])
  if (depth === 'max' && !critic) failed.push('coverage')
  gaps = critic ? critic.gaps : []
  if (extra && extra.length) results = results.concat(await verify(extra))
}

await parallel(byFile(results.filter(serious), 3).map(batch => async () => {
  const label = `prove:${batch[0].file.split('/').pop()}`
  const r = await agent(`Try to show these confirmed findings happening. Read "For the prover" in ${REFS}/verifier.md first and follow it.\n\n${where(batch[0].disk)}\n\nProject context, with what must not be run here:\n${list(context)}\n\nFindings:\n${numbered(batch)}`,
    { label, phase: 'Prove', schema: PROOFS, ...CHECKER }).catch(() => null)
  if (!r) failed.push(label)
  for (const c of batch) c.proof = (r && r.proofs.find(p => p.n === c.n)) || { result: 'not_run', detail: 'the prover returned nothing for it' }
}))

const pick = verdict => results.filter(c => c.verdict === verdict)
return {
  counts: { candidates: results.length, confirmed: pick('confirmed').length, plausible: pick('plausible').length, refuted: pick('refuted').length, unverified: pick('unverified').length },
  confirmed: pick('confirmed'), plausible: pick('plausible'), refuted: pick('refuted'), unverified: pick('unverified'),
  preflight, files_read: [...filesRead].sort(), gaps, failed,
}
