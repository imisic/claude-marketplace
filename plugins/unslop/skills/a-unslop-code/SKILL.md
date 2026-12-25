---
name: a-unslop-code
description: "Checks a diff for weakened tests: removed assertions, newly skipped tests and checks that are always true. Use after an agent or a person changed tests, when a failing suite suddenly passes, or before committing generated code that touches tests."
---

# a-unslop-code

One check: did this change make the tests prove less?

```bash
git diff | python3 "${CLAUDE_SKILL_DIR}/scripts/unslop_code_scan.py" --diff
python3 "${CLAUDE_SKILL_DIR}/scripts/unslop_code_scan.py" --diff-base REF
```

It reads only test files (`test_*`, `*_test.*`, `*.test.*`, `*.spec.*`, `tests/`, `__tests__/`) and flags removed assertions, added skips (pytest, unittest, Jest, `@Disabled`, Go `t.Skip`, PHPUnit) and added `assert True` or `expect(true).toBe(true)`. `--json` gives structured output. The exit code is the number of findings.

A finding is a question. A moved or replaced assertion is flagged too, so read the change before calling it weaker. Mark a deliberate one with `unslop-ignore` on its line.

The script can't see every way a test gets bent. Read the diff for a test that only checks its own mock, a loosened expected value, and production code that recognises the test's input.

For each real one, name the behaviour that is no longer proven.
