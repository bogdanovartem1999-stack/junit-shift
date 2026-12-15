import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from junit_shift import compare, load_run

ROOT = Path(__file__).parent


class ShiftTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, ROOT / "junit_shift.py", *args],
            cwd=ROOT, capture_output=True, text=True,
        )

    def test_lost_id_quickstart(self):
        base = "examples/lost-id/base.xml"
        head = "examples/lost-id/head.xml"
        self.assertEqual(self.run_cli(base, head, "--fail-on-new").returncode, 0)
        diff = self.run_cli(base, head, "--require-complete")
        self.assertEqual(diff.returncode, 1)
        self.assertIn("new: 0", diff.stdout)
        self.assertIn("missing: 0", diff.stdout)
        self.assertIn('absent: 1\n  ["checkout", "Card", "refund"]', diff.stdout)
        restored = self.run_cli(base, base, "--require-complete")
        self.assertEqual(restored.returncode, 0)
        self.assertIn("absent: 0", restored.stdout)

    def test_disabled_googletest_is_not_a_fix(self):
        base, head = self.folder / "base.xml", self.folder / "head.xml"
        report = '<testsuite name="Math"><testcase name="DISABLED_Add" {}>{}</testcase></testsuite>'
        base.write_text(report.format('status="run"', '<failure/>'))
        head.write_text(report.format('status="notrun" result="suppressed"', ''))
        diff = self.run_cli(base, head)
        self.assertEqual(diff.returncode, 0)
        self.assertIn("fixed: 0", diff.stdout)
        self.assertIn("skipped: 1", diff.stdout)

    def test_xml_named_directory(self):
        report_dir = self.folder / "report.xml"
        report_dir.mkdir()
        (report_dir / "results.xml").write_bytes((ROOT / "before.xml").read_bytes())
        result = self.run_cli("before.xml", self.folder, "--require-complete")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("absent: 0", result.stdout)

    def test_example(self):
        result = self.run_cli("before.xml", "after.xml", "--json", "--fail-on-new")
        self.assertEqual(result.returncode, 1)
        groups = json.loads(result.stdout)
        expected = {"new": "discount", "persistent": "refund", "fixed": "receipt",
                    "missing": "delivery", "skipped": "tax"}
        for label, name in expected.items():
            self.assertEqual(groups[label], [["checkout", "", name]])
        self.assertEqual(groups["mixed"], [])

    def test_same_run(self):
        result = self.run_cli("before.xml", "before.xml", "--fail-on-new")
        self.assertEqual(result.returncode, 0)
        self.assertIn("persistent: 4", result.stdout)

    def test_missing_passing_test(self):
        baseline = self.folder / "base.xml"
        baseline.write_text('<testsuite name="checkout"><testcase name="lost"/>'
                            '<testcase name="tax"/></testsuite>')
        normal = self.run_cli(baseline, "after.xml", "--json")
        self.assertEqual(normal.returncode, 0)
        self.assertNotIn("absent", json.loads(normal.stdout))
        strict = self.run_cli(baseline, "after.xml", "--json", "--require-complete")
        self.assertEqual(strict.returncode, 1)
        self.assertEqual(json.loads(strict.stdout)["absent"], [["checkout", "", "lost"]])

    def test_complete_with_persistent_failures(self):
        result = self.run_cli("before.xml", "before.xml", "--require-complete", "--fail-on-new")
        self.assertEqual(result.returncode, 0)

    def test_mixed_shards(self):
        shard = self.folder / "nested"
        shard.mkdir()
        for file, mark in [(self.folder / "a.xml", ""), (shard / "b.xml", "<error/>")]:
            file.write_text(
                f'<testsuite xmlns="urn:junit"><testsuite name="s">'
                f'<testcase classname="C" name="x">{mark}</testcase>'
                '</testsuite></testsuite>', encoding="utf-8",
            )
        groups = compare({}, load_run(self.folder))
        self.assertEqual(groups["mixed"], [("s", "C", "x")])
        self.assertEqual(groups["new"], groups["mixed"])

    def test_bad_inputs(self):
        for xml in ["<broken", "<root/>", "<testsuite/>",
                    "<testsuite><testcase/></testsuite>"]:
            file = self.folder / "bad.xml"
            file.write_text(xml)
            with self.subTest(xml=xml):
                self.assertEqual(self.run_cli(file, "after.xml").returncode, 2)


if __name__ == "__main__":
    unittest.main()
