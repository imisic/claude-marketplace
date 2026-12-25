// Runs review-workflow.js with stand-in agents: seats, batching, missing verdicts, failures. `node tests/test_review_workflow.js`
const fs = require('fs'), path = require('path'), assert = require('assert')
const source = fs.readFileSync(path.join(__dirname, '../../../workflows/project-review.js'), 'utf8').replace('export const meta', 'const meta')
const AsyncFunction = Object.getPrototypeOf(async () => {}).constructor

async function run(args, answer) {
  const calls = []
  const agent = async (prompt, opts) => { calls.push({ prompt, ...opts }); return answer(opts.label, prompt) }
  const parallel = thunks => Promise.all(thunks.map(t => Promise.resolve().then(t).catch(() => null)))
  const result = await new AsyncFunction('args', 'agent', 'parallel', 'phase', 'log', source)(args, agent, parallel, () => {}, () => {})
  return { result, calls }
}
const cand = (file, line, severity = 'medium') => ({ file, line, severity, summary: `s${line}`, kind: 'correctness', impact: 'i' })
const found = candidates => ({ candidates, preflight: [], files_read: ['/r/a.php'] })
const numbers = p => [...p.matchAll(/^(\d+)\. /gm)].map(m => +m[1])
const verdicts = (p, extra = {}) => ({ verdicts: numbers(p).map(n => ({ n, verdict: 'confirmed', severity: 'medium', evidence: 'e', intent_ruled_out: 'x', proposed_fix: 'f', ...extra })) })
const base = { refs: '/core/references', repo: '/r', scope: '/tmp/s.json', context: ['/r/c.md'], finders: [{ key: 'security', sensitive: true, brief: 'b' }, { key: 'quality', brief: 'b' }] }

const tests = {
  async 'every call names a model, finders sonnet on a diff'() {
    const { calls } = await run(base, (l, p) => l.startsWith('find') ? found([cand('a.php', 1)]) : verdicts(p))
    assert(calls.every(c => c.model && c.effort && c.schema))
    assert.deepStrictEqual(calls.filter(c => c.label.startsWith('find')).map(c => c.model), ['sonnet', 'sonnet'])
    assert(calls.filter(c => c.label.startsWith('verify')).every(c => c.model === 'sonnet'))
  },
  async 'whole tree keeps opus for sensitive finders only'() {
    const { calls } = await run({ ...base, wholeTree: true }, () => found([]))
    assert.deepStrictEqual(calls.map(c => c.model), ['opus', 'sonnet'])
  },
  async 'on a whole-tree run a diff finder, its verifier and its prover read the change, the slices the disk'() {
    const finders = [{ key: 'recent', diff: true, brief: 'b' }, { key: 'slice', brief: 'b' }]
    const { calls } = await run({ ...base, wholeTree: true, finders }, (l, p) => l.startsWith('find') ? found([cand('a.php', l === 'find:recent' ? 1 : 2)]) : l.startsWith('verify') ? verdicts(p, { severity: 'high' }) : { proofs: [] })
    const disk = calls.map(c => [c.label.split(':')[0], c.prompt.includes('as they are on disk')])
    assert.deepStrictEqual(disk.map(d => d[1]), [false, true, false, true, false, true])
    assert.strictEqual(calls[0].model, 'sonnet')
    assert(calls.filter(c => c.label.startsWith('prove')).every(c => c.prompt.includes('/r/c.md')))
  },
  async 'one file per verifier, five at most, every candidate once'() {
    const cs = [1, 2, 3, 4, 5, 6].map(i => cand('a.php', i)).concat(cand('b.php', 1))
    const { result, calls } = await run({ ...base, finders: [base.finders[0]] }, (l, p) => l.startsWith('find') ? found(cs) : verdicts(p))
    assert.deepStrictEqual(calls.filter(c => c.label.startsWith('verify')).map(c => numbers(c.prompt).length), [5, 1, 1])
    assert.strictEqual(result.counts.confirmed, 7)
  },
  async 'a missing verdict is unverified, a dead finder is named'() {
    const { result } = await run(base, l => l === 'find:security' ? found([cand('a.php', 1)]) : l === 'find:quality' ? null : { verdicts: [] })
    assert.strictEqual(result.counts.unverified, 1); assert.deepStrictEqual(result.failed, ['find:quality'])
    assert.deepStrictEqual(result.files_read, ['a.php'])
  },
  async 'an agent that throws does not end the run'() {
    const { result } = await run(base, l => { if (l === 'find:quality') throw new Error('x'); return l.startsWith('find') ? found([cand('a.php', 1)]) : { verdicts: [] } })
    assert.deepStrictEqual(result.failed, ['find:quality']); assert.strictEqual(result.counts.candidates, 1)
  },
  async 'only confirmed Critical and High are proven, at the verified severity'() {
    const answer = (l, p) => l.startsWith('find') ? found([cand('a.php', 1, 'low')]) : l.startsWith('verify') ? verdicts(p, { severity: 'high' }) : { proofs: [{ n: 1, result: 'reproduced', detail: 'd' }] }
    const { result } = await run({ ...base, finders: [base.finders[0]] }, answer)
    assert.strictEqual(result.confirmed[0].proof.result, 'reproduced')
    const low = await run({ ...base, finders: [base.finders[0]] }, (l, p) => l.startsWith('find') ? found([cand('a.php', 1, 'high')]) : verdicts(p, { severity: 'low' }))
    assert(!low.calls.some(c => c.label.startsWith('prove')))
  },
  async 'high adds variant hunts, max adds the sweep and the coverage check'() {
    const answer = (l, p) => l === 'coverage' ? { gaps: [{ what: 'cron', why: 'unread' }] } : l.startsWith('find:var') ? found([cand('z.php', 9)]) : l.startsWith('find:sweep') ? found([]) : l.startsWith('find') ? found([cand('a.php', 1)]) : l.startsWith('verify') ? verdicts(p, { severity: 'high' }) : { proofs: [] }
    const high = await run({ ...base, depth: 'high' }, answer), max = await run({ ...base, depth: 'max' }, answer)
    assert(high.calls.some(c => c.label === 'find:variants-1') && !high.calls.some(c => c.label === 'coverage'))
    assert(high.calls.find(c => c.label.startsWith('verify')).prompt.includes('recall-biased'))
    assert(max.calls.some(c => c.label === 'find:sweep') && max.result.gaps.length === 1)
    assert(new Set(max.result.confirmed.map(c => c.n)).size === max.result.confirmed.length)
    assert(max.result.confirmed.some(c => c.file === 'z.php'))
  },
  async 'bad input stops at once'() {
    await assert.rejects(run(JSON.stringify(base), () => null)); await assert.rejects(run({ ...base, depth: 'low' }, () => null))
  },
}
;(async () => {
  let bad = 0
  for (const [name, t] of Object.entries(tests)) await t().then(() => console.log('ok  ', name), e => { bad++; console.log('FAIL', name, e.message) })
  process.exit(bad ? 1 : 0)
})()
