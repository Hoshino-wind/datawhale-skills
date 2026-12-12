"""Run with python3 -m unittest discover -s tests. All writes use disposable plans."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "datawhale-learning-navigation" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import plan


def stage(key, units, done=0, hours=None, passed=False, **extra):
    return dict(id=key, units=units, completedUnits=done, actualHours=hours, passed=passed, **extra)


def schedule(*items, weekly=4):
    return dict(planId="test", weeklyHours=weekly, stages=list(items), weekTasks=[])


def document(data):
    return ("# 示例计划\r\n\r\n手写备注，保留本地演示。\r\n" + plan.MARKER + "\r\n"
            + json.dumps(data) + "\r\n-->\r\n\r\n- [x] 周日练习\r\n")


class Estimates(unittest.TestCase):
    def test_skip_and_fill_holes(self):
        data = schedule(stage("C30", 4), weekly=3)
        skipped = plan.revised(data, stage="C30", done_units=[3, 1, 3])
        s = skipped["stages"][0]
        self.assertEqual((s["completedUnits"], s["extraCompletedUnits"]), (1, [3]))
        self.assertEqual(plan.revised(skipped, stage="C30", done_units=[1, 3]), skipped)
        report = plan.estimate(skipped)["stages"][0]
        self.assertEqual((report["doneUnits"], report["nextUnit"], report["weeks"]), (2, 2, [2, 4]))
        saved = plan.render(document(skipped), skipped)
        self.assertIn("已提前完成单元 3，从单元 2 继续", saved)
        filled = plan.revised(plan.read_plan(saved), stage="C30", done_units=[2])
        self.assertNotIn("extraCompletedUnits", filled["stages"][0])
        self.assertEqual(filled["stages"][0]["completedUnits"], 3)
        self.assertEqual(plan.estimate(filled)["stages"][0]["nextUnit"], 4)
        self.assertEqual(filled, plan.revised(skipped, stage="C30", completed=2))
        self.assertEqual(data["stages"][0]["completedUnits"], 0)

    def test_skip_and_preserve_samples(self):
        start = schedule(stage("C30", 5), weekly=4)
        a = plan.revised(start, stage="C30", done_units=[2, 4], hours=12)
        self.assertEqual(plan.estimate(a)["scheduledWeeks"], [5, 5])
        b = plan.revised(a, stage="C30", done_units=[1])
        self.assertEqual(b["stages"][0]["sample"], dict(units=2, hours=12))
        self.assertEqual(plan.estimate(b)["scheduledWeeks"], [3, 3])
        with self.assertRaises(ValueError):
            plan.revised(b, stage="C30", hours=10)
        c = plan.revised(b, stage="C30", done_units=[3, 5], hours=22)
        self.assertEqual(plan.estimate(c)["pending"], ["C30"])
        self.assertIn("实践待验收", plan.render(document(c), c))
        self.assertNotIn("还需 0 周", plan.render(document(c), c))
        self.assertIsNone(plan.estimate(c)["stages"][0]["nextUnit"])
        done = plan.revised(c, stage="C30", passed=True)
        self.assertIn("全部达标", plan.render(document(done), done))

    def test_sparse_units_are_unambiguous(self):
        for extra in (None, "3", [1], [2], [3, 3], [4, 3], [5], [True], [3.0]):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                plan.estimate(schedule(stage("C30", 4, 1, extraCompletedUnits=extra)))
        for args in (dict(done_units=[-1]), dict(done_units=[5]), dict(done_units=[3], passed=True),
                     dict(done_units=[3], completed=2)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                plan.revised(schedule(stage("C30", 4)), stage="C30", **args)

    def test_exhaustive_nonconsecutive_progress(self):
        for mask in range(256):
            indices = [i + 1 for i in range(8) if mask & (1 << i)]
            data = schedule(stage("S", 8))
            for n in reversed(indices):
                data = plan.revised(data, stage="S", done_units=[n])
            remaining = [n for n in range(1, 9) if n not in indices]
            row = plan.estimate(data)["stages"][0]
            self.assertEqual(row["remainingUnits"], len(remaining))
            self.assertEqual(row["nextUnit"], remaining[0] if remaining else None)

    def test_partial_and_repeated_reports(self):
        start = schedule(stage("C30", 4))
        one = plan.revised(start, stage="C30", completed=1, hours=4)
        result = plan.estimate(one)
        self.assertEqual(result["stages"][0]["status"], "进行中")
        self.assertEqual(result["scheduledWeeks"], [3, 3])
        two = plan.revised(one, stage="C30", completed=2, hours=10)
        self.assertEqual(plan.estimate(two)["scheduledWeeks"], [3, 3])
        self.assertEqual(plan.revised(two, stage="C30", completed=2, hours=10), two)
        self.assertEqual(start["stages"][0]["completedUnits"], 0)
        with self.assertRaises(ValueError):
            plan.revised(two, stage="C30", completed=1)

    def test_new_count_without_total_does_not_dilute_prior_hours(self):
        prior = schedule(stage("C30", 4, 1, 4))
        next_plan = plan.revised(prior, stage="C30", completed=2)
        self.assertIsNone(next_plan["stages"][0]["actualHours"])
        self.assertEqual(plan.estimate(next_plan)["scheduledWeeks"], [2, 2])
        self.assertEqual(plan.estimate(next_plan)["stages"][0]["measuredUnits"], 1)

    def test_old_sample_preserved_and_checked(self):
        data = schedule(stage("C30", 4, 1, 8))
        data["weekTasks"] = ["t1", "t3"]
        new = plan.revised(data, stage="C30", completed=2)
        self.assertEqual(plan.estimate(new)["scheduledWeeks"], [2, 4])
        text = plan.render(document(data), new)
        self.assertIn("已记录 1 个单元，共 8 小时", text)
        self.assertIn("t1、t3", text)
        self.assertEqual(plan.read_plan(text), new)
        for hours in (2, 8):
            with self.assertRaises(ValueError):
                plan.revised(data, stage="C30", completed=2, hours=hours)
        corrected = plan.revised(new, stage="C30", hours=12)
        self.assertEqual(plan.estimate(corrected)["scheduledWeeks"], [3, 3])
        self.assertEqual(plan.estimate(corrected)["stages"][0]["measuredUnits"], 2)

    def test_read_is_not_passed(self):
        data = schedule(stage("C30", 4, 4))
        self.assertEqual(plan.estimate(data)["pending"], ["C30"])
        self.assertEqual(plan.estimate(data)["stages"][0]["status"], "待验收")
        done = plan.revised(data, stage="C30", passed=True)
        self.assertEqual(plan.estimate(done)["stages"][0]["status"], "已达标")
        with self.assertRaises(ValueError):
            plan.revised(schedule(stage("C30", 4)), stage="C30", completed=3, passed=True)

    def test_many_stages_fixed_weekly_hours(self):
        data = schedule(stage("C30", 4), stage("C31", 3), weekly=5)
        report = plan.estimate(data)
        self.assertEqual([r["weeks"] for r in report["stages"]], [[3, 4], [2, 3]])
        self.assertEqual(report["scheduledWeeks"], [5, 7])
        self.assertEqual(plan.estimate(schedule(stage("C10", 10)))["scheduledWeeks"], [8, 13])

    def test_unknown_scope_is_not_zero(self):
        result = plan.estimate(schedule(stage("C50", 3), stage("C51", None), weekly=5))
        self.assertEqual(result["knownWeeks"], [2, 3])
        self.assertEqual(result["unknown"], ["C51"])
        self.assertIsNone(result["scheduledWeeks"])
        self.assertIsNone(plan.estimate(schedule(stage("C50", None)))["knownWeeks"])

    def test_calibration_follows_comparable_work_only(self):
        data = schedule(stage("C30", 4, 2, 16), stage("C40", 2))
        self.assertEqual(plan.estimate(data)["scheduledWeeks"], [6, 7])
        key = "hello-agents/reading"
        data = schedule(stage("A", 3, 1, 2, paceKey=key), stage("B", 4, 2, 10, paceKey=key),
                        stage("C", 3, paceKey="hello-agents/project"))
        self.assertEqual([r["weeks"] for r in plan.estimate(data)["stages"]], [[2, 2], [2, 2], [3, 4]])

    def test_pause_and_resume(self):
        data = schedule(stage("C30", 4, 2, 8))
        paused = plan.revised(data, weekly=0)
        result = plan.estimate(paused)
        self.assertTrue(result["paused"])
        self.assertIsNone(result["scheduledWeeks"])
        self.assertEqual(result["stages"][0]["remainingUnits"], 2)
        self.assertEqual(plan.estimate(plan.revised(paused, weekly=2.5))["scheduledWeeks"], [4, 4])

    def test_invalid_data(self):
        for item in [stage("bad", -1), stage("C30", 2, 3), stage("C30", 2, 0, 1),
                     stage("C30", 4, 1, -5), stage("C30", 4, True), stage("C30", 4, 1, float("nan")),
                     stage("C30", 4, 1, 5, "false")]:
            with self.subTest(item=item), self.assertRaises(ValueError):
                plan.estimate(schedule(item))
        for weekly in [-1, 169, True, float("inf")]:
            with self.assertRaises(ValueError):
                plan.estimate(schedule(stage("A", 1), weekly=weekly))
        with self.assertRaises(ValueError):
            plan.estimate(schedule(stage("C30", 1), stage("C30", 1)))

    def test_page_initial_totals_and_identity(self):
        data = schedule(*(stage(key, units) for key, units in plan.SAMPLE))
        data["planId"] = "agent-algo-6"
        self.assertEqual(plan.estimate(data)["scheduledWeeks"], [35, 58])
        data["stages"][0]["units"] = 8
        with self.assertRaises(ValueError):
            plan.validate(data)


class PlanFiles(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "my-learning-plan.md"
        self.data = schedule(stage("C30", 4), stage("C31", 3))
        self.text = document(self.data)
        self.path.write_bytes(self.text.encode())

    def run_cli(self, *args, success=True):
        run = subprocess.run([sys.executable, str(SCRIPTS / "plan.py"), str(self.path), *args],
                             capture_output=True, encoding="utf-8")
        self.assertEqual(run.returncode == 0, success, run.stderr)
        return json.loads(run.stdout) if success else None

    def test_preview_backup_and_noop(self):
        flags = ("--stage", "C30", "--completed", "1", "--hours", "4")
        self.assertFalse(self.run_cli(*flags)["saved"])
        self.assertEqual(self.path.read_bytes(), self.text.encode())
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        saved = self.run_cli(*flags, "--save")
        self.assertEqual(Path(saved["backup"]).read_bytes(), self.text.encode())
        updated = self.path.read_bytes().decode()
        self.assertIn("手写备注，保留本地演示。\r\n", updated)
        self.assertIn("- [x] 周日练习", updated)
        self.assertNotIn("\n", updated.replace("\r\n", ""))
        self.assertFalse(self.run_cli(*flags, "--save")["saved"])
        self.run_cli("--weekly", "0", "--save")
        self.assertEqual(self.path.read_text().count("<!-- datawhale-snapshot -->"), 1)
        self.assertEqual(plan.read_plan(self.path.read_text())["stages"][0]["completedUnits"], 1)

    def test_mark_nonconsecutive_units_cli(self):
        args = ("--stage", "C30", "--done-units", "1,3", "--save")
        self.assertEqual(self.run_cli(*args)["stages"][0]["remainingUnits"], 2)
        self.assertFalse(self.run_cli(*args)["saved"])
        self.assertEqual(len(list(self.path.parent.glob("*.bak"))), 1)
        before = self.path.read_bytes()
        for text in ("0", "0,1", "1,,2", "3.1", "5"):
            self.run_cli("--stage", "C30", "--done-units", text, "--save", success=False)
            self.assertEqual(before, self.path.read_bytes())
        result = self.run_cli("--stage", "C30", "--done-units", "2", "--save")
        self.assertEqual(result["stages"][0]["nextUnit"], 4)

    def test_fill_unknown_scope(self):
        data = schedule(stage("C51", None), weekly=5)
        self.path.write_bytes(document(data).encode())
        self.run_cli("--stage", "C51", "--done-units", "3", "--save")
        self.run_cli("--stage", "C51", "--units", "2", "--save", success=False)
        self.assertIsNone(self.run_cli()["scheduledWeeks"])
        self.assertEqual(self.run_cli("--stage", "C51", "--units", "3", "--save")["scheduledWeeks"], [2, 2])
        self.run_cli("--stage", "C51", "--units", "4", "--save", success=False)

    def test_commit_body_and_progress_together(self):
        source = self.run_cli()["sourceSha256"]
        draft = self.path.with_name("draft.md")
        params = ("--draft", str(draft), "--stage", "C30", "--done-units", "1,3")
        draft.write_bytes(self.text.replace("示例计划", "新标题").encode())
        self.run_cli(*params, "--save", success=False)
        self.assertFalse(self.run_cli(*params, "--expect-sha256", source)["saved"])
        self.assertEqual(self.path.read_bytes(), self.text.encode())
        result = self.run_cli(*params, "--expect-sha256", source, "--save")
        self.assertEqual(result["savedSha256"], self.run_cli()["sourceSha256"])
        self.assertEqual(Path(result["backup"]).read_bytes(), self.text.encode())
        self.assertIn("新标题", self.path.read_text())
        self.assertIn("手写备注", self.path.read_text())
        self.assertEqual(self.run_cli()["stages"][0]["nextUnit"], 2)
        self.run_cli(*params, "--expect-sha256", source, "--save", success=False)
        self.run_cli("--draft", str(draft), "--expect-sha256", result["savedSha256"], "--save", success=False)

    def test_bad_or_ambiguous_input_never_overwrites(self):
        for text in ("# old plan", self.text * 2, self.text.replace('"units": 4', '"units": false')):
            self.path.write_bytes(text.encode())
            self.run_cli("--weekly", "3", "--save", success=False)
            self.assertEqual(self.path.read_bytes(), text.encode())
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_concurrent_edit_and_failed_replace(self):
        updated = plan.render(self.text, self.data)
        with self.assertRaises(ValueError):
            plan.save(self.path, b"old", updated)
        with patch.object(plan.os, "replace", side_effect=OSError("cannot write")), self.assertRaises(OSError):
            plan.save(self.path, self.text.encode(), updated)
        self.assertEqual(self.path.read_bytes(), self.text.encode())


if __name__ == "__main__":
    unittest.main()
