"""Route changes use stable stage IDs and disposable Markdown plans."""
import copy
import hashlib
import itertools
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_plan import document, plan, schedule, stage


def original_plan():
    data = schedule(
        stage("C20", 2, 2, 8, passed=True),
        stage("C30", 4, 1, extraCompletedUnits=[3], sample={"units": 1, "hours": 6}),
        stage("C31", 1),
    )
    data.update(weekTasks=["t1", "t3"], weeklyBudgets=[2, 0, 4], deadlineWeeks=5)
    return data


class Reroute(unittest.TestCase):
    def test_progress_follows_id_across_every_reordering(self):
        data = original_plan()
        before = copy.deepcopy(data)
        for order in itertools.permutations(data["stages"]):
            route = ",".join(s["id"] for s in order)
            with self.subTest(route=route):
                new = plan.reroute(data, route)
                self.assertEqual(new["stages"], list(order))
                self.assertEqual(new["weekTasks"], data["weekTasks"] if route == "C20,C30,C31" else [])
                for k in ("planId", "weeklyHours", "weeklyBudgets", "deadlineWeeks"):
                    self.assertEqual(new[k], data[k])
                first = next(s for s in order if not s["passed"])
                self.assertEqual(plan.estimate(new)["nextStep"]["stage"], first["id"])
        self.assertEqual(data, before)

    def test_add_remove_and_restore_without_inheriting_other_progress(self):
        data = original_plan()
        changed = plan.reroute(data, "C20,C21=3,C51=?")
        self.assertEqual(changed["stages"], [data["stages"][0], stage("C21", 3), stage("C51", None)])
        self.assertEqual(changed["archivedStages"], data["stages"][1:])
        diff = plan.route_diff(data, changed)
        self.assertEqual(diff["added"], ["C21", "C51"])
        self.assertEqual(diff["archived"], ["C30", "C31"])
        self.assertEqual(diff["oldWeekTasks"], ["t1", "t3"])
        report = plan.estimate(changed)
        self.assertIsNone(report["scheduledWeeks"])
        self.assertEqual(report["unknown"], ["C51"])
        self.assertEqual(report["knownHours"], [9, 15])
        self.assertEqual(report["archivedIds"], ["C30", "C31"])
        with self.assertRaises(ValueError):
            plan.revised(changed, stage="C30", completed=2)
        changed = plan.revised(changed, stage="C21", completed=1, hours=5)
        restored = plan.reroute(changed, "C20,C30,C31")
        self.assertEqual(restored["stages"], data["stages"])
        self.assertEqual(restored["archivedStages"], changed["stages"][1:])
        self.assertEqual(plan.route_diff(changed, restored)["restored"], ["C30", "C31"])
        self.assertEqual(plan.estimate(restored)["nextStep"]["unit"], 2)
        again = plan.reroute(restored, "C20,C21,C51")
        self.assertEqual(again, changed)

    def test_archive_excludes_unknown_pending_and_calibration_samples(self):
        data = schedule(stage("A", None), stage("B", 2, 2, 16, paceKey="same"),
                        stage("C", 1, paceKey="same"))
        current = plan.reroute(data, "C")
        report = plan.estimate(current)
        self.assertEqual(report["unknown"], [])
        self.assertEqual(report["pending"], [])
        self.assertEqual(report["knownHours"], [3, 5])
        self.assertEqual(report["stages"][0]["measuredUnits"], 0)
        recovered = plan.reroute(current, "A,B,C")
        self.assertEqual(recovered["stages"], data["stages"])
        self.assertFalse(recovered.get("archivedStages"))

    def test_new_framework_goal_does_not_inherit_same_capability_pass(self):
        graph = stage("C31-graph", 1, 1, 5, passed=True)
        new = plan.reroute(schedule(graph), "C31-build=1")
        self.assertEqual(new["archivedStages"], [graph])
        self.assertEqual(new["stages"], [stage("C31-build", 1)])
        report = plan.estimate(new)
        self.assertEqual(report["nextStep"]["stage"], "C31-build")
        self.assertEqual(report["stages"][0]["measuredUnits"], 0)
        restored = plan.reroute(new, "C31-graph")
        self.assertEqual(restored["stages"], [graph])
        self.assertIsNone(plan.estimate(restored)["nextStep"])

    def test_resize_preserves_evidence_without_awarding_new_pass(self):
        data = original_plan()
        changed = plan.reroute(data, "C20=3,C30=3,C31")
        self.assertEqual(changed["stages"][0], stage("C20", 3, 2, 8))
        self.assertEqual(changed["stages"][1], dict(data["stages"][1], units=3))
        self.assertEqual(plan.route_diff(data, changed)["resized"], {"C20": [2, 3], "C30": [4, 3]})
        reduced = plan.reroute(changed, "C20=2,C30,C31")
        self.assertEqual(plan.estimate(reduced)["pending"], ["C20"])
        with self.assertRaises(ValueError):
            plan.reroute(data, "C20,C30=2,C31")
        with self.assertRaises(ValueError):
            plan.reroute(plan.reroute(data, "C20"), "C20,C30=2")

    def test_restoring_and_resizing_reports_both_operations(self):
        previous = plan.reroute(original_plan(), "C20")
        restored = plan.reroute(previous, "C20,C30=5")
        diff = plan.route_diff(previous, restored)
        self.assertEqual(diff["restored"], ["C30"])
        self.assertEqual(diff["resized"], {"C30": [4, 5]})
        self.assertEqual(restored["stages"][1]["extraCompletedUnits"], [3])

    def test_invalid_routes_do_not_mutate_the_source(self):
        data = original_plan()
        for route in ("", "C20,", "C20,C20=2", "B=1,B=1", "C20=1", "C30=?", "X",
                      "X=0", "X=-2", "X=2.5", "C/1=1", "A=1,B=1,C=1,D=1,E=1,F=1,G=1"):
            with self.subTest(route=route), self.assertRaises(ValueError):
                plan.reroute(data, route)
            self.assertEqual(data, original_plan())

    def test_archive_must_be_valid_and_disjoint_from_current_stages(self):
        data = original_plan()
        for archive in (None, {}, [stage("C30", 1)], [stage("A", 1), stage("A", 1)],
                        [stage("A", 1, 2)], [stage("A", 2, 1, passed=True)]):
            with self.subTest(archive=archive), self.assertRaises(ValueError):
                plan.reroute(dict(data, archivedStages=archive), "C20,C30,C31")

    def test_fixed_page_plan_cannot_be_rerouted_in_place(self):
        data = schedule(*(stage(key, units) for key, units in plan.SAMPLE))
        data["planId"] = "agent-algo-6"
        with self.assertRaises(ValueError):
            plan.reroute(data, "C01,C20,C21=3")


class ReplanFiles(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "plan.md"
        self.draft = self.path.with_name("draft.md")
        self.data = original_plan()
        self.source = document(self.data).encode("utf-8")
        self.path.write_bytes(self.source)
        self.route = ("--replan", "C20,C21=3")
        self.version = ("--expect-sha256", hashlib.sha256(self.source).hexdigest())

    def run_cli(self, *options, success=True):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", plan.__file__, str(self.path), *map(str, options)],
            capture_output=True, encoding="utf-8", timeout=10,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return json.loads(result.stdout) if success else None

    def test_preview_commit_and_reload_complete_markdown(self):
        preview = self.run_cli(*self.route)
        self.assertFalse(preview["saved"])
        self.assertEqual(preview["sourceSha256"], self.version[1])
        self.assertEqual(preview["routeChange"]["oldWeekTasks"], ["t1", "t3"])
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        updated = document(self.data).replace("示例计划", "文档问答计划")
        self.draft.write_bytes((updated + "\r\n- [ ] 本周练习引用原文\r\n").encode("utf-8"))
        saved = self.run_cli(*self.route, *self.version, "--draft", self.draft, "--save")
        self.assertTrue(saved["saved"])
        self.assertEqual(saved["routeChange"], preview["routeChange"])
        self.assertEqual(saved["savedSha256"], self.run_cli()["sourceSha256"])
        self.assertEqual(Path(saved["backup"]).read_bytes(), self.source)
        text = self.path.read_text(encoding="utf-8")
        self.assertIn("手写备注", text)
        self.assertIn("- [x] 周日练习", text)
        self.assertIn("- [ ] 本周练习引用原文", text)
        self.assertIn("文档问答计划", text)
        data = plan.read_plan(text)
        self.assertEqual(data["weekTasks"], [])
        self.assertEqual(data["archivedStages"], self.data["stages"][1:])
        self.assertEqual(data["stages"][1], stage("C21", 3))
        self.assertFalse(self.run_cli(*self.route, "--save")["saved"])
        self.assertEqual(len(list(self.path.parent.glob("*.bak"))), 1)

    def test_reject_missing_or_unchanged_draft_and_mixed_progress(self):
        self.draft.write_bytes(self.source)
        for options in (self.version, ("--draft", self.draft), (*self.version, "--draft", self.path),
                        (*self.version, "--draft", self.draft)):
            with self.subTest(options=options):
                self.run_cli(*self.route, *options, "--save", success=False)
        self.run_cli(*self.route, "--stage", "C21", "--completed", 1, success=False)
        self.assertEqual(self.path.read_bytes(), self.source)
        self.assertFalse(list(self.path.parent.glob("*.bak")))

    def test_progress_and_snapshot_changes_alone_do_not_count_as_new_body(self):
        expected = plan.reroute(self.data, self.route[1])
        for text in (document(expected), plan.render(document(self.data), expected)):
            with self.subTest(snapshot=bool(plan.SNAPSHOT.search(text))):
                self.draft.write_bytes(text.encode("utf-8"))
                self.run_cli(*self.route, *self.version, "--draft", self.draft, "--save", success=False)
                self.assertEqual(self.path.read_bytes(), self.source)
                self.assertFalse(list(self.path.parent.glob("*.bak")))

    def test_replan_and_advance_with_updated_draft_in_one_save(self):
        expected = plan.reroute(self.data, self.route[1])
        expected.update(weeklyBudgets=[0, 4], deadlineWeeks=4)
        self.draft.write_text(document(expected) + "\n新计划暂缓一周，恢复后做文档问答。", encoding="utf-8")
        result = self.run_cli(*self.route, "--advance-weeks", 1, *self.version,
                              "--draft", self.draft, "--save")
        self.assertEqual(result["thisWeekHours"], 0)
        self.assertEqual(result["deadline"]["weeks"], 4)
        self.assertEqual(result["routeChange"]["oldWeekTasks"], ["t1", "t3"])
        self.assertEqual(plan.read_plan(self.path.read_text(encoding="utf-8")), expected)
        self.assertEqual(Path(result["backup"]).read_bytes(), self.source)

    def test_reject_copied_credit_lost_archive_and_stale_source(self):
        flags = (*self.route, *self.version, "--draft", self.draft, "--save")
        expected = plan.reroute(self.data, self.route[1])
        invented = plan.revised(expected, stage="C21", completed=3, passed=True)
        for state in (invented, dict(expected, archivedStages=[])):
            self.draft.write_text(document(state) + "改为文档问答", encoding="utf-8")
            self.run_cli(*flags, success=False)
            self.assertEqual(self.path.read_bytes(), self.source)
        self.draft.write_text(document(expected) + "改为文档问答", encoding="utf-8")
        modified = self.source + "刚刚补的笔记".encode("utf-8")
        self.path.write_bytes(modified)
        self.run_cli(*flags, success=False)
        self.assertEqual(self.path.read_bytes(), modified)
        self.assertFalse(list(self.path.parent.glob("*.bak")))

    def test_noop_with_empty_archive_preserves_checkmarks_and_file(self):
        data = dict(self.data, archivedStages=[])
        original = document(data).encode("utf-8")
        self.path.write_bytes(original)
        result = self.run_cli("--replan", "C20=2,C30,C31", "--save")
        self.assertFalse(result["saved"])
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])


if __name__ == "__main__":
    unittest.main()
