import json
import tempfile
import unittest
from pathlib import Path

from buildsleuth.analyzer import Category, analyze_junit, analyze_text, render_sarif
from buildsleuth.cli import main


class AnalyzerTests(unittest.TestCase):
    def test_text_failures_are_classified_and_grouped(self):
        report = analyze_text("FAILED tests/test_api.py::test_a - AssertionError: expected 2 got 3\nFAILED tests/test_api.py::test_b - AssertionError: expected 4 got 5")
        self.assertEqual(2, len(report.failures))
        self.assertEqual(Category.TEST, report.failures[0].category)
        self.assertEqual(1, len(report.groups))
        self.assertEqual(2, len(report.groups[0].occurrences))

    def test_junit_failures_are_read(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.xml"
            path.write_text('<testsuites><testsuite><testcase classname="api" name="works"><failure message="assertion failed">trace</failure></testcase></testsuite></testsuites>', encoding="utf-8")
            result = analyze_junit(path)
        self.assertEqual(1, len(result.failures))
        self.assertEqual(Category.TEST, result.failures[0].category)

    def test_invalid_junit_is_a_user_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.xml"
            path.write_text("<broken", encoding="utf-8")
            with self.assertRaises(ValueError):
                analyze_junit(path)

    def test_junit_namespace_is_supported(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "namespaced.xml"
            path.write_text('<testsuites xmlns="urn:junit"><testsuite><testcase name="works"><error message="ModuleNotFoundError: package missing"/></testcase></testsuite></testsuites>', encoding="utf-8")
            self.assertEqual(Category.DEPENDENCY, analyze_junit(path).failures[0].category)

    def test_sarif_is_valid_json_and_has_version(self):
        output = json.loads(render_sarif([analyze_text("ERROR: connection timed out")]))
        self.assertEqual("2.1.0", output["version"])
        self.assertEqual("network", output["runs"][0]["results"][0]["ruleId"])

    def test_cli_empty_exit_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "clean.log"
            path.write_text("all good\n", encoding="utf-8")
            self.assertEqual(1, main(["--fail-on-empty", str(path)]))


if __name__ == "__main__":
    unittest.main()
