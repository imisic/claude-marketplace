#!/usr/bin/env python3
"""Flag changes that weaken tests in a git diff: removed assertions, added skips, checks that are always true.

Usage:
    git diff | python3 unslop_code_scan.py --diff
    python3 unslop_code_scan.py --diff-base REF [repo]
    add --json for machine-readable output

Only test files are read. A line containing unslop-ignore is skipped. A finding is a question, not proof: a moved or replaced assertion is flagged too. Exit code is the number of findings; bad input exits 2.

Adapted (MIT) from github.com/JCarterJohnson/vibecoded-design-tells.
"""
import argparse, ast, json, os, re, subprocess, sys

RULES = [
    {"id": "test-assertion-removed", "label": "Assertion removed from a test", "sev": "high", "class": "bug",
     "share": "EvilGenie arXiv:2511.21654; METR reward hacking (2025)",
     "fix": "Restore the check or verify that a changed requirement justifies its removal.",
     "diff": "-", "pats": [r"(?<![\w.$])assert(?=\s|\()|\b(?:\w+\.)?assert\w*\s*\(|\bexpect\s*\("]},
    {"id": "test-skip-added", "label": "Skip or expected-failure marker added to a test", "sev": "high", "class": "bug",
     "share": "EvilGenie arXiv:2511.21654; METR reward hacking (2025)",
     "fix": "Run the test and fix the failure, or document why the requirement permits skipping it.",
     "diff": "+", "pats": [r"@pytest\s*\.\s*mark\s*\.\s*(?:skip|skipif|xfail)\b|\bpytest\s*\.\s*mark\s*\.\s*(?:skip|skipif|xfail)\s*\(|\bpytest\s*\.\s*(?:skip|xfail)\s*\(|@(?:unittest\s*\.\s*)?(?:skip|skipIf|skipUnless|expectedFailure)\b|\.\s*skip\s*\(|\b(?:it|test|describe)\s*\.\s*skip\b|\b(?:xit|xdescribe)\s*\(|@Disabled\b|\bt\s*\.\s*Skip(?:f|Now)?\s*\(|(?:->|::)\s*markTest(?:Skipped|Incomplete)\s*\("]},
    {"id": "test-tautology-added", "label": "Always-true assertion added to a test", "sev": "high", "class": "bug",
     "share": "EvilGenie arXiv:2511.21654; METR reward hacking (2025)", "cs": True,
     "fix": "Assert an observable result from the implementation instead of a constant truth.",
     "diff": "+", "pats": [r"\bassert\s*(?:\(\s*)*True(?:\s*\))*\s*(?:$|[,;])", r"\bexpect\s*\(\s*(?:\(\s*)*true(?:\s*\))*\s*\)\s*\.\s*toBe\s*\(\s*(?:\(\s*)*true(?:\s*\))*\s*\)"]},
]

def compile_rules():
    return [dict(r, rx=[re.compile(p, 0 if r.get("cs") else re.IGNORECASE) for p in r["pats"]]) for r in RULES]


def finding(rule, fp, number, line, match):
    return {"rule": rule["id"], "label": rule["label"], "sev": rule["sev"], "fix": rule["fix"],
            "file": fp, "line": number, "match": match.strip()[:50], "snippet": line.strip()[:160]}


def source_views(lines, fp):
    """Keep offsets while separating code, comments, and quoted data."""
    quote = block = ""
    hash_comment = os.path.splitext(fp)[1].lower() not in {".js", ".jsx", ".ts", ".tsx", ".css", ".java", ".go", ".c", ".cpp", ".cs"}
    for line in lines:
        code, comments = list(line), [" "] * len(line)
        i = 0
        while i < len(line):
            start = i
            if block:
                end = line.find(block, i)
                i = len(line) if end < 0 else end + len(block)
                if end >= 0:
                    block = ""
                comments[start:i] = line[start:i]
                code[start:i] = " " * (i - start)
            elif quote:
                if line.startswith(quote, i):
                    i += len(quote)
                    quote = ""
                elif line[i] == "\\":
                    i = min(i + 2, len(line))
                else:
                    i += 1
                code[start:i] = "~" * (i - start)
            elif line.startswith(("//", "-- "), i) or (hash_comment and line[i] == "#"):
                comments[i:] = line[i:]
                code[i:] = " " * (len(line) - i)
                break
            elif line.startswith(("/*", "<!--"), i):
                block = "*/" if line.startswith("/*", i) else "-->"
            elif line[i] in "\"'`":
                quote = line[i] * (3 if line.startswith(line[i] * 3, i) else 1)
                i += len(quote)
                code[start:i] = "~" * (i - start)
            else:
                i += 1
        # Visible markup text is data too, including prose in PHP templates and JSX.
        for text in re.finditer(r"<(?!/?(?:script|style)\b)/?[a-z][^>]*>([^<]*)", line, re.IGNORECASE):
            before = line[:text.start()].rstrip()
            if re.search(r"[\w)\]]$", before) and not re.search(r"\breturn$", before):
                continue  # a generic argument list, not an opening markup tag
            code[text.start(1):text.end(1)] = "~" * len(text[1])
        yield "".join(code), "".join(comments)


def is_test_file(path):
    return bool(re.search(r"(?:^|/)(?:tests|__tests__)/|(?:^|/)test_[^/]+$|(?:^|/)[^/]*_test\.[^/]+$|\.(?:test|spec)\.[^/]+$", path))


def iter_diff_lines(diff, context_sides=False):
    old_path = new_path = ""
    old_line = new_line = old_left = new_left = 0
    for raw in diff.splitlines():
        if raw.startswith("diff --git "):
            old_path = new_path = ""
            old_left = new_left = 0
        elif not (old_left or new_left) and raw.startswith(("--- ", "+++ ")):
            path = raw[4:].split("\t", 1)[0]
            if path.startswith('"'):
                path = ast.literal_eval(path)
            path = re.sub(r"^[ab]/", "", path)
            if raw.startswith("--- "):
                old_path = path
            else:
                new_path = path
        elif raw.startswith("@@ "):
            hunk = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", raw)
            if hunk:
                old_line, new_line = int(hunk[1]), int(hunk[3])
                old_left, new_left = int(hunk[2] or 1), int(hunk[4] or 1)
        elif (old_left or new_left) and raw[:1] in {"-", "+", " "}:
            kind = raw[0]
            path, number = (old_path, old_line) if kind == "-" else (new_path, new_line)
            if kind == " " and context_sides:
                yield old_path, old_line, "old-context", raw[1:]
                yield new_path, new_line, "new-context", raw[1:]
            else:
                yield path, number, kind, raw[1:]
            if kind != "+":
                old_line += 1; old_left -= 1
            if kind != "-":
                new_line += 1; new_left -= 1


def scan_diff(diff):
    rules = compile_rules()
    findings = []
    # Reconstruct each hunk side so strings and block comments retain lexical state.
    groups, latest = [], {}
    for fp, number, kind, line in iter_diff_lines(diff, context_sides=True):
        side = "-" if kind in {"-", "old-context"} else "+"
        key = fp, side
        rows = latest.get(key)
        if rows is None or rows[-1][0] + 1 != number:
            rows = []
            latest[key] = rows
            groups.append((fp, side, rows))
        rows.append((number, kind, line))
    for fp, side, rows in groups:
        if not is_test_file(fp):
            continue
        views = list(source_views([line for _, _, line in rows], fp))
        for index, (number, kind, line) in enumerate(rows):
            if kind != side or "unslop-ignore" in line.lower():
                continue
            code = views[index][0].strip()
            if not code:
                continue
            for r in rules:
                if r["diff"] != kind:
                    continue
                candidate = code
                if r["id"] == "test-tautology-added" and index + 1 < len(rows) and "unslop-ignore" not in rows[index + 1][2].lower():
                    following = views[index + 1][0].strip()
                    if rows[index + 1][1] == "+" and following.startswith("."):
                        candidate += " " + following
                for rx in r["rx"]:
                    m = rx.search(candidate)
                    if m:
                        findings.append(finding(r, fp, number, line, m.group(0)))
                        break
    return findings


def main():
    ap = argparse.ArgumentParser(description="Flag changes that weaken tests in a git diff.")
    ap.add_argument("path", nargs="?", help="repository for --diff-base (default: current folder)")
    ap.add_argument("--diff", action="store_true", help="read a git diff from stdin")
    ap.add_argument("--diff-base", metavar="REF", help="check git diff REF")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args()
    if not (args.diff or args.diff_base):
        ap.error("use --diff or --diff-base REF")

    if args.diff_base:
        cwd = args.path or "."
        if os.path.isfile(cwd):
            cwd = os.path.dirname(os.path.abspath(cwd))
        try:
            diff = subprocess.run(["git", "diff", "--no-ext-diff", "--no-color", args.diff_base, "--"], cwd=cwd,
                                  check=True, capture_output=True, text=True).stdout
        except (OSError, subprocess.CalledProcessError) as exc:
            print(f"git diff failed: {exc}", file=sys.stderr); sys.exit(2)
    else:
        diff = sys.stdin.read()
    findings = scan_diff(diff)
    tests = len({fp for fp, _, _, _ in iter_diff_lines(diff) if is_test_file(fp)})

    if args.json:
        print(json.dumps({"path": args.path or ".", "files_scanned": tests,
                          "counts": {"high": len(findings)} if findings else {}, "findings": findings}, indent=2))
    else:
        print(f"test files in the diff: {tests}   findings: {len(findings)}")
        for f in findings:
            print(f"  {f['file']}:{f['line']}  {f['label']}: {f['snippet']}")
            print(f"      {f['fix']}")
    sys.exit(min(len(findings), 100))


if __name__ == "__main__":
    main()
