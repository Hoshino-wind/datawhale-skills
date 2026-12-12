"""Cross-check route audit, task budgets and evidence through real plan files."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_plan import SCRIPTS, document, plan, schedule, stage
from roadmap import render_map


class Learning(unittest.TestCase):
    def test_single_sample_is_provisional(self):
        for spent, interval in [(0.5, [9, 15]), (4, [12, 12]), (6, [9, 18])]:
            data = schedule(stage("reading-practice", 4, 1, spent))
            report = plan.estimate(data)
            self.assertEqual(report["knownHours"], interval)
            self.assertIn("1 个样本", report["stages"][0]["basis"])
            self.assertEqual(data["stages"][0]["actualHours"], spent)
        measured = plan.revised(data, stage="reading-practice", completed=2, hours=13)
        self.assertEqual(plan.estimate(measured)["knownHours"], [13, 13])

    def test_multi_sample_outlier_does_not_apply_single_sample_rule(self):
        data = schedule(stage("agents", 4, 2, 16), stage("llm", 2))
        result = plan.estimate(data)
        self.assertEqual(result["knownHours"], [22, 26])
        self.assertEqual(result["scheduledWeeks"], [6, 7])

    def test_optional_prerequisites_never_force_a_new_route(self):
        for skill in ("C60", "C61", "C63"):
            data = schedule(stage(skill, 1), stage("C11", 1))
            result = plan.estimate(data)
            self.assertTrue(result["routeValid"])
            self.assertIn("conditional_prerequisite", [f["code"] for f in result["audit"]])
            data["stages"][0]["requires"] = ["C11"]
            self.assertFalse(plan.estimate(data)["routeValid"])

    def test_kinds_never_cross_calibrate(self):
        data = schedule(stage("a", 3, 2, 1, kind="reading", paceKey="book"),
                        stage("b", 1, kind="coding", paceKey="book", hoursPerUnit=[2, 3]),
                        stage("c", 2, kind="setup", paceKey="book"),
                        stage("d", 1, kind="reading", paceKey="book"))
        report = plan.estimate(data)
        self.assertEqual(report["knownHours"], [3, 4])
        self.assertEqual(report["unknown"], ["c"])
        self.assertEqual([s["measuredUnits"] for s in report["stages"]], [2, 0, 0, 2])
        self.assertIsNone(report["scheduledWeeks"])
        self.assertIsNone(report["stages"][-1]["endWeek"])

    def test_unpriced_experiment_needs_two_samples(self):
        data = schedule(stage("test", 3, 1, 2, kind="experiment"))
        data["deadlineWeeks"] = 2
        report = plan.estimate(data)
        self.assertIsNone(report["knownHours"])
        self.assertEqual(report["nextStep"]["action"], "核对任务工时")
        self.assertEqual(report["deadline"]["status"], "待核对")
        self.assertIn("先试做", render_map(data, report))
        measured = plan.revised(data, stage="test", completed=2, hours=5)
        self.assertEqual(plan.estimate(measured)["knownHours"], [2.5, 2.5])

    def test_shared_goals_and_overlap_are_not_the_same(self):
        data = schedule(stage("api", 1, targets=["问答", "余位"]),
                        stage("schema", 1, targets=["余位", "问答"]),
                        stage("retrieve", 1, targets=["问答"], kind="project"),
                        stage("tool", 1, targets=["余位"], kind="coding", hoursPerUnit=[2, 2]),
                        stage("other", 1))
        report = plan.estimate(data)
        shared, rag, agent, unassigned = report["targetGroups"]
        self.assertEqual(shared["stageIds"], ["api", "schema"])
        self.assertEqual(shared["hours"], [6, 10])
        self.assertEqual(rag["unknown"], ["retrieve"])
        self.assertEqual(agent["hours"], [2, 2])
        self.assertEqual(unassigned["targets"], [])
        self.assertEqual(report["knownHours"], [11, 17])
        self.assertIsNone(report["scheduledWeeks"])
        self.assertIn("共用只计一次", render_map(data, report))

    def test_invalid_workload_and_review_metadata(self):
        for extra in [dict(targets=["a", "a"]), dict(targets=[""]), dict(kind=[]),
                      dict(kind="custom"), dict(hoursPerUnit=[1]), dict(hoursPerUnit=[2, 0.1]),
                      dict(hoursPerUnit=[True, 3]), dict(review="verified"),
                      dict(reviewHistory=[dict(date="2026-02-31", result="seen", note="已阅读")])]:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                plan.validate(schedule(stage("a", 1, **extra)))

    def test_recheck_retains_history_and_resumes(self):
        data = schedule(stage("C21", 2, 2, 7), stage("C22", 1))
        data["deadlineWeeks"] = 5
        first = plan.revised(data, stage="C21", review="verified", note="独立核对通过")
        args = dict(stage="C21", review="needs-practice", note="原始记录不应进地图")
        again = plan.revised(first, **args)
        self.assertEqual(again, plan.revised(again, **args))
        self.assertTrue(again["stages"][0]["passed"])
        report = plan.estimate(again)
        self.assertEqual(report["nextStep"], dict(stage="C21", action="针对性补练", unit=None))
        self.assertEqual(report["pending"], ["C21"])
        self.assertEqual(report["deadline"]["status"], "待核对")
        self.assertIsNone(report["stages"][1]["endWeek"])
        self.assertEqual(report["knownHours"], [3, 5])
        html = render_map(again, report)
        self.assertIn("补练卡点", html)
        self.assertNotIn(args["note"], html)
        self.assertIn("0 / 2", html)
        with self.assertRaises(ValueError):
            plan.revised(again, stage="C21", passed=True)
        restored = plan.reroute(plan.reroute(again, "C20=2"), "C21,C22")
        self.assertEqual(restored["stages"], again["stages"])
        final = plan.revised(restored, stage="C21", review="transferred", note="新通知和缺字段都通过")
        self.assertEqual(len(final["stages"][0]["reviewHistory"]), 3)
        self.assertEqual(plan.estimate(final)["nextStep"]["stage"], "C22")
        self.assertEqual(plan.estimate(final)["stages"][0]["mastery"], "能迁移")
        extended = plan.reroute(final, "C21=3,C22")
        self.assertFalse(extended["stages"][0]["passed"])
        self.assertIsNone(plan.estimate(extended)["stages"][0]["mastery"])
        self.assertEqual(len(extended["stages"][0]["reviewHistory"]), 3)

    def test_progress_and_evidence_are_distinct(self):
        data = schedule(stage("demo", 2, 1))
        for args in [dict(review="verified", note="还差一章"), dict(review="seen"),
                     dict(note="无结果"), dict(review="verified", note=""), dict(review="other", note="x")]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                plan.revised(data, stage="demo", **args)
        for result in ("seen", "understood", "reproduced"):
            data = plan.revised(data, stage="demo", review=result, note="已看示例")
            self.assertFalse(data["stages"][0]["passed"])
        self.assertEqual(len(data["stages"][0]["reviewHistory"]), 3)
        finished = plan.revised(data, stage="demo", completed=2, passed=True)
        self.assertTrue(finished["stages"][0]["passed"])
        self.assertNotIn("review", finished["stages"][0])

    def test_keyed_scope_resize_preserves_task_identity(self):
        data = schedule(stage("s", 2, 1, unitKeys=["a", "b"]))
        self.assertEqual(plan.reroute(data, "s=1")["stages"][0]["unitKeys"], ["a"])
        with self.assertRaises(ValueError):
            plan.reroute(data, "s=3")


class Commands(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "plan.md"

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "plan.py"), str(self.path), *map(str, args)],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return json.loads(result.stdout) if result.stdout else None

    def test_duplicate_key_cannot_generate_map_or_save(self):
        data = schedule(stage("A", 1, unitKeys=["chapter-5"]), stage("B", 1, unitKeys=["chapter-5"]))
        before = document(data).encode()
        self.path.write_bytes(before)
        report = self.cli("--audit", ok=False)
        self.assertFalse(report["routeValid"])
        self.assertEqual(report["audit"][0]["code"], "duplicate_unit")
        self.assertIsNone(report["knownHours"])
        self.assertEqual(report["nextStep"]["action"], "先修正学习路线")
        self.assertIsNone(report["scheduledWeeks"])
        self.cli("--weekly", 3, "--save", ok=False)
        self.cli("--map", self.root / "new.html", ok=False)
        self.cli("--audit", "--save", ok=False)
        self.assertEqual(list(self.root.iterdir()), [self.path])
        self.assertEqual(self.path.read_bytes(), before)

    def test_read_only_warning_and_draft_guard(self):
        data = schedule(stage("C21", 1, 1, unitKeys=["doc-qa"]))
        self.path.write_bytes(document(data).encode())
        report = self.cli("--audit")
        self.assertTrue(report["routeValid"])
        self.assertEqual(report["audit"][0]["code"], "missing_prerequisite")
        sha = hashlib.sha256(self.path.read_bytes()).hexdigest()
        draft_path = self.root / "draft.md"
        bad = copy.deepcopy(data)
        bad["stages"][0]["unitKeys"] = ["something-else"]
        draft_path.write_text(document(bad))
        args = ("--draft", draft_path, "--expect-sha256", sha, "--save")
        self.cli(*args, ok=False)
        data["evidence"] = {"C20": "模型调用已独立完成"}
        data["stages"][0].update(targets=["目标<x>"], requires=["C20"])
        draft_path.write_text(document(data))
        result = self.cli(*args)
        self.assertTrue(result["saved"])
        self.assertEqual(result["audit"], [])
        result = self.cli("--stage", "C21", "--review", "verified", "--note", "独立验收通过", "--save")
        self.assertTrue(result["saved"])
        self.assertEqual(result["stages"][0]["mastery"], "独立完成")
        self.assertIsNone(result["nextStep"])
        self.cli("--map", self.root / "map.html")
        html = (self.root / "map.html").read_text()
        self.assertIn("目标&lt;x&gt;", html)
        self.assertNotIn("独立验收通过", html)
        self.assertNotIn("模型调用已独立完成", html)
        self.assertIn("手写备注", self.path.read_text())
