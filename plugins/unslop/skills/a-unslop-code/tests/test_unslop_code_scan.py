"""Tests for the weakened-test check."""
import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).parents[1] / "scripts" / "unslop_code_scan.py"
SPEC = importlib.util.spec_from_file_location("unslop_code_scan", SCRIPT)
SCANNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCANNER)
FIXTURES = Path(__file__).parent / "fixtures"


class DiffTests(unittest.TestCase):
    def diff(self, removed, added, name="tests/test_invoice.py"):
        old = "\n".join("-" + line for line in removed)
        new = "\n".join("+" + line for line in added)
        return (f"diff --git a/{name} b/{name}\n--- a/{name}\n+++ b/{name}\n"
                f"@@ -12,{len(removed)} +20,{len(added)} @@\n" + old + ("\n" if old else "") + new + "\n")

    def test_diff_literals_and_comments_are_data(self):
        for text in ('message = "Please use .skip() to omit optional data"',
                     'message = "assert failed for malformed input"',
                     'const text = "expect(true).toBe(true)";',
                     'text = "@pytest.mark.skipif(True)"',
                     '# assert True; test.skip("case", run)',
                     '/* t.Skipf("pending"); assert True */',
                     'message = """\nassert True\nt.SkipNow()\n"""'):
            for direction in ("+", "-"):
                with self.subTest(text=text, direction=direction):
                    diff = self.diff(text.splitlines() if direction == "-" else [],
                                     text.splitlines() if direction == "+" else [])
                    self.assertEqual([], SCANNER.scan_diff(diff))
        for text, direction, rule in (("assert result", "-", "test-assertion-removed"),
                                       ("test.skip('case', run)", "+", "test-skip-added"),
                                       ("assert True", "+", "test-tautology-added")):
            findings = SCANNER.scan_diff(self.diff([text] if direction == "-" else [],
                                                   [text] if direction == "+" else []))
            self.assertEqual([rule], [f["rule"] for f in findings])

    def test_regression_module_as_added_diff_has_no_integrity_findings(self):
        lines = Path(__file__).read_text().splitlines()
        self.assertEqual([], SCANNER.scan_diff(self.diff([], lines)))

    def test_diff_context_preserves_quote_and_comment_state(self):
        for opening, closing in (('message = """', '"""'), ('/*', '*/')):
            diff = ('--- a/tests/test_invoice.py\n+++ b/tests/test_invoice.py\n'
                    '@@ -10,3 +10,3 @@\n ' + opening + '\n'
                    '-assert failed for malformed input\n'
                    '+t.Skipf("pending"); assert True\n ' + closing + '\n')
            with self.subTest(opening=opening):
                self.assertEqual([], SCANNER.scan_diff(diff))
        diff = ('--- a/tests/test_invoice.py\n+++ b/tests/test_invoice.py\n'
                '@@ -10,4 +10,4 @@\n message = """\n text\n """\n'
                '-assert result\n+assert (True)\n')
        self.assertEqual(["test-assertion-removed", "test-tautology-added"],
                         [f["rule"] for f in SCANNER.scan_diff(diff)])

    def test_standard_skip_variants(self):
        for text in ('@pytest.mark.skipif(True, reason="temporary")',
                     '@pytest.mark.xfail(reason="pending")', 'pytest.skip("pending")',
                     'pytest.xfail("pending")', '@unittest.skip("pending")',
                     '@unittest.skipIf(True, "pending")', '@unittest.skipUnless(False, "pending")',
                     '@skipIf(True, "pending")', '@unittest.expectedFailure',
                     'test.skip("case", run)', 'describe.skip("case", run)', 'xdescribe("case", run)',
                     'xit("case", run)', 'it . skip ("case", run)',
                     't.Skipf("pending")', 't.SkipNow()',
                     '$this->markTestSkipped("pending");', '$this->markTestIncomplete("pending");'):
            with self.subTest(text=text):
                self.assertEqual(["test-skip-added"], [f["rule"] for f in SCANNER.scan_diff(self.diff([], [text]))])
        for text in ('skip_reason = "pending"', 'xfail = False', 't.Skipper()',
                     'transaction.error()', '@unittest.skipper', 'pytest.mark.skipping',
                     'marker = pytest.mark.skip', 'const key = obj.assert;', '$assert = value;'):
            with self.subTest(text=text):
                self.assertEqual([], SCANNER.scan_diff(self.diff([], [text])))

    def test_tautology_spacing_parentheses_and_continuation(self):
        for lines in (("assert (True)",), ("assert (( True ))",),
                      ("assert(True)",), ("expect ( ( true ) ).toBe ( ( true ) )",),
                      ("expect (true).toBe(true)",), ("expect((true)).toBe((true))",),
                      ("expect(true)", "    .toBe(true)")):
            with self.subTest(lines=lines):
                findings = SCANNER.scan_diff(self.diff([], lines))
                self.assertEqual(["test-tautology-added"], [f["rule"] for f in findings])
                self.assertEqual(20, findings[0]["line"])
        for lines in (("assert (result)",), ("assert (True) == result",),
                      ("expect(false)", "    .toBe(true)"), ("expect(true)", "    .toBe(result)")):
            with self.subTest(lines=lines):
                self.assertEqual([], SCANNER.scan_diff(self.diff([], lines)))

    def test_diff_base_and_stdin_ignore_quoted_data(self):
        diff = self.diff(['message = "assert failed for malformed input"'],
                         ['message = "Please use .skip() to omit optional data"'])
        code, report = self.cli(["--diff", "--json"], diff)
        self.assertEqual((0, []), (code, report["findings"]))
        with patch.object(SCANNER.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=diff)):
            code, report = self.cli(["--diff-base", "main", "--json"])
        self.assertEqual((0, []), (code, report["findings"]))

    def test_removed_assertions_fire_only_in_test_paths(self):
        for name in ("test_invoice.py", "invoice_test.go", "invoice.test.ts", "invoice.spec.js",
                     "pkg/tests/invoice.py", "pkg/__tests__/invoice.js"):
            with self.subTest(name=name):
                findings = SCANNER.scan_diff(self.diff(["    assert result == 42"], [], name))
                self.assertEqual(["test-assertion-removed"], [f["rule"] for f in findings])
                self.assertEqual((name, 12, "high"), (findings[0]["file"], findings[0]["line"], findings[0]["sev"]))
        for line in ("expect(result).toBe(42)", "self.assertEqual(result, 42)"):
            self.assertEqual(1, len(SCANNER.scan_diff(self.diff([line], []))))
        for name in ("src/invoice.py", "src/contest.py", "docs/testing.md"):
            self.assertEqual([], SCANNER.scan_diff(self.diff(["assert value"], [], name)))

    def test_added_skip_markers_are_high_bug_findings(self):
        for text in ("@pytest.mark.skip", "@pytest.mark.xfail", "describe.skip('case', run)",
                     "it.skip('case', run)", "xit('case', run)", "@Disabled", 't.Skip("pending")'):
            with self.subTest(text=text):
                findings = SCANNER.scan_diff(self.diff([], [text]))
                self.assertEqual(["test-skip-added"], [f["rule"] for f in findings])
                self.assertEqual(("high", 20), (findings[0]["sev"], findings[0]["line"]))
                self.assertEqual([], SCANNER.scan_diff(self.diff([], [text], "src/invoice.py")))

    def test_new_tautologies_are_high_bug_findings(self):
        for text in ("assert True", "    assert True, 'always passes'", "expect(true).toBe(true);"):
            with self.subTest(text=text):
                findings = SCANNER.scan_diff(self.diff([], [text]))
                self.assertEqual(["test-tautology-added"], [f["rule"] for f in findings])
                self.assertEqual("high", findings[0]["sev"])
        for text in ("assert True == result", "assert TrueValue", "assert result", "expect(result).toBe(true)"):
            self.assertEqual([], SCANNER.scan_diff(self.diff([], [text])))

    def test_diff_direction_context_comments_and_escape(self):
        self.assertEqual([], SCANNER.scan_diff(self.diff(["@pytest.mark.skip"], ["assert value"])))
        for text in ("# assert value", "// expect(value)", "assert value # unslop-ignore"):
            self.assertEqual([], SCANNER.scan_diff(self.diff([text], [])))
        for text in ("assert True # unslop-ignore", "@pytest.mark.skip # unslop-ignore"):
            self.assertEqual([], SCANNER.scan_diff(self.diff([], [text])))
        context = self.diff([], ["assert result"]) + " assert True\n"
        self.assertEqual([], SCANNER.scan_diff(context))

    def test_diff_multiple_hunks_deleted_files_and_quoted_paths(self):
        diff = ('--- "a/tests/test invoice.py"\n+++ /dev/null\n@@ -5,1 +0,0 @@\n-assert value\n'
                '\\ No newline at end of file\n'
                '--- a/invoice.test.ts\n+++ b/invoice.test.ts\n@@ -2,0 +3,1 @@\n+it.skip("case", run)\n'
                '@@ -8,0 +10,1 @@\n+expect(true).toBe(true)\n')
        findings = SCANNER.scan_diff(diff)
        self.assertEqual([("tests/test invoice.py", 5), ("invoice.test.ts", 3), ("invoice.test.ts", 10)],
                         [(f["file"], f["line"]) for f in findings])

    def cli(self, args, stdin=""):
        output = io.StringIO()
        with patch.object(sys, "argv", [str(SCRIPT)] + args), patch.object(sys, "stdin", io.StringIO(stdin)), contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as result:
                SCANNER.main()
        return result.exception.code, json.loads(output.getvalue())

    def test_diff_stdin_cli_keeps_json_shape_and_high_count_exit(self):
        diff = (FIXTURES / "dirty" / "integrity.diff").read_text(encoding="utf-8")
        code, report = self.cli(["--diff", "--json"], diff)
        self.assertEqual(3, code)
        self.assertEqual({"path", "files_scanned", "counts", "findings"}, set(report))
        self.assertEqual(1, report["files_scanned"])
        self.assertEqual({"high": 3}, report["counts"])

    def test_diff_base_runs_git_diff_without_a_shell(self):
        diff = self.diff(["assert value"], [])
        with patch.object(SCANNER.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=diff)) as run:
            code, report = self.cli(["--diff-base", "main", "--json"])
        self.assertEqual(1, code)
        self.assertEqual("test-assertion-removed", report["findings"][0]["rule"])
        self.assertEqual(["git", "diff", "--no-ext-diff", "--no-color", "main", "--"], run.call_args.args[0])
        self.assertTrue(run.call_args.kwargs["check"])

    def test_diff_base_also_accepts_diff_flag_and_repo_path(self):
        with patch.object(SCANNER.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout="")) as run:
            code, report = self.cli([str(SCRIPT.parents[1]), "--diff", "--diff-base", "main", "--json"])
        self.assertEqual(0, code)
        self.assertEqual([], report["findings"])
        self.assertEqual(str(SCRIPT.parents[1]), run.call_args.kwargs["cwd"])

    def test_failed_diff_base_exits_two(self):
        with patch.object(SCANNER.subprocess, "run", side_effect=subprocess.CalledProcessError(128, ["git", "diff"])), contextlib.redirect_stderr(io.StringIO()):
            with patch.object(sys, "argv", [str(SCRIPT), "--diff-base", "missing"]), self.assertRaises(SystemExit) as result:
                SCANNER.main()
        self.assertEqual(2, result.exception.code)

    def test_a_scan_without_a_diff_is_refused(self):
        with patch.object(sys, "argv", [str(SCRIPT), "."]), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as result:
                SCANNER.main()
        self.assertEqual(2, result.exception.code)


if __name__ == "__main__":
    unittest.main()
