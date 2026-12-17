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

    def test_shard_demo(self):
        paths = ("examples/shards/base", "examples/shards/head")
        result = self.run_cli(*paths, "--require-shards", "--json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["absent_shards"], ["windows/results.xml"])
        self.assertEqual(self.run_cli(*paths, "--require-complete").returncode, 0)

    def test_duplicate_ids_cannot_mask_a_missing_shard(self):
        base, head = self.folder / "base", self.folder / "head"
        report = '<testsuite name="suite"><testcase name="same"/></testsuite>'
        for run in (base, head):
            (run / "parallel").mkdir(parents=True)
            (run / "parallel" / "a.xml").write_text(report)
        (base / "parallel" / "b.xml").write_text(report)
        (base / "c.xml").write_text(report)
        (head / "c.xml").write_text("<testsuite/>")
        # IDs alone cannot distinguish these three copies of the same test.
        normal = self.run_cli(base, head, "--require-complete", "--json")
        self.assertEqual(normal.returncode, 0)
        self.assertNotIn("absent_shards", json.loads(normal.stdout))
        strict = self.run_cli(base, head, "--require-complete", "--require-shards", "--json")
        self.assertEqual(strict.returncode, 1)
        groups = json.loads(strict.stdout)
        self.assertEqual(groups["absent"], [])
        self.assertEqual(groups["absent_shards"], ["c.xml", "parallel/b.xml"])
        text = self.run_cli(base, head, "--require-shards")
        self.assertEqual(text.returncode, 1)
        self.assertIn('absent_shards: 2\n  "c.xml"\n  "parallel/b.xml"', text.stdout)

    def test_shard_check_ignores_empty_baseline_and_extra_reports(self):
        base, head = self.folder / "base", self.folder / "head"
        for run in (base, head):
            run.mkdir()
            (run / "common.xml").write_text('<testsuite><testcase name="x"/></testsuite>')
        (base / "empty.xml").write_text("<testsuite/>")
        (head / "extra.xml").write_text('<testsuite><testcase name="y"/></testsuite>')
        result = self.run_cli(base, head, "--require-shards", "--json")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["absent_shards"], [])

    def test_shard_check_requires_two_directories_and_valid_runs(self):
        for inputs in [("before.xml", self.folder), (self.folder, "after.xml")]:
            result = self.run_cli(*inputs, "--require-shards")
            self.assertEqual(result.returncode, 2)
            self.assertIn("requires two report directories", result.stderr)
        (self.folder / "nothing.xml").write_text("<testsuite/>")
        result = self.run_cli(self.folder, self.folder, "--require-shards", "--json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no test cases", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_new_skip_demo_preserves_legacy_groups(self):
        paths = ("examples/skips/base", "examples/skips/head")
        gates = ("--fail-on-new", "--require-complete", "--require-shards")
        normal = self.run_cli(*paths, *gates, "--json")
        self.assertEqual(normal.returncode, 0)
        legacy = json.loads(normal.stdout)
        self.assertNotIn("newly_skipped", legacy)
        self.assertTrue(all(not ids for ids in legacy.values()))
        strict = self.run_cli(*paths, *gates, "--no-new-skips", "--json")
        self.assertEqual(strict.returncode, 1)
        groups = json.loads(strict.stdout)
        self.assertEqual(groups.pop("newly_skipped"), [["checkout", "Card", "refund"]])
        self.assertEqual(groups, legacy)
        self.assertNotIn("Fixtures unavailable", strict.stdout + strict.stderr)

    def test_only_previously_executed_ids_now_always_skipped_trigger(self):
        base, head = self.folder / "base.xml", self.folder / "head.xml"
        base.write_text(
            '<testsuite><testcase name="z"/><testcase name="a"><error/></testcase>'
            '<testcase name="lost"/><testcase name="retry"/><testcase name="retry">'
            '<skipped/></testcase><testcase name="retry-fail"/></testsuite>'
        )
        head.write_text(
            '<testsuite><testcase name="z"><skipped/></testcase>'
            '<testcase name="z"><skipped/></testcase><testcase name="a"><skipped/></testcase>'
            '<testcase name="added"><skipped/></testcase>'
            '<testcase name="retry"><skipped/></testcase><testcase name="retry"/>'
            '<testcase name="retry-fail"><skipped/></testcase>'
            '<testcase name="retry-fail"><failure/></testcase></testsuite>'
        )
        result = self.run_cli(base, head, "--no-new-skips", "--json")
        self.assertEqual(result.returncode, 1)
        groups = json.loads(result.stdout)
        self.assertEqual(groups["newly_skipped"], [["", "", "a"], ["", "", "z"]])
        self.assertEqual(groups["skipped"], [["", "", "a"]])
        self.assertEqual(groups["new"], [["", "", "retry-fail"]])
        text = self.run_cli(base, head, "--no-new-skips")
        self.assertEqual(text.returncode, 1)
        self.assertIn('newly_skipped: 2\n  ["", "", "a"]\n  ["", "", "z"]', text.stdout)

    def test_skip_gate_does_not_mask_input_errors_or_fail_on_old_skips(self):
        head = "examples/skips/head/report.xml"
        same = self.run_cli(head, head, "--no-new-skips", "--json")
        self.assertEqual(same.returncode, 0)
        self.assertEqual(json.loads(same.stdout)["newly_skipped"], [])
        broken = self.folder / "broken.xml"
        broken.write_text("<testsuite>")
        invalid = self.run_cli(head, broken, "--no-new-skips", "--json")
        self.assertEqual(invalid.returncode, 2)
        self.assertEqual(invalid.stdout, "")

    def test_bad_inputs(self):
        for xml in ["<broken", "<root/>", "<testsuite/>",
                    "<testsuite><testcase/></testsuite>"]:
            file = self.folder / "bad.xml"
            file.write_text(xml)
            with self.subTest(xml=xml):
                self.assertEqual(self.run_cli(file, "after.xml").returncode, 2)


if __name__ == "__main__":
    unittest.main()
