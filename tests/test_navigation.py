"""Current step, continuity, schedule feasibility and scoped feedback invariants."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_plan import SCRIPTS, document, plan, schedule, stage
from guide import render_guide


def data():
    task = dict(name="跑实验", minutes=50, action="运行实验", check="保留参数和日志", why="检验改动",
                rescue="单测数据加载", resume="数据正确再跑", shortMinutes=10, shortAction="整理记录表",
                shortCheck="表头完整")
    later = dict(task, name="核对结果", minutes=20, action="核对日志和指标", check="数据来自本次实验")
    item = stage("run", 2, topics=[task, later], title="训练实验", kind="experiment",
                 hoursPerUnit=[0.5, 1], outcome="换输入重新验证")
    return dict(schedule(item, weekly=2), sessionMinutes=60, goal="训练一个模型", deadlineWeeks=1,
                startingPoint="数据已准备好", success="独立解释验证结果",
                routes=[dict(name="实验", reason="有可用设备", switchWhen="无设备时换路"),
                        dict(name="读实验结果", reason="可以先比较日志", switchWhen="有设备时跑实验")])


def nav(d):
    return plan.estimate(d)["navigation"]


def event(d, action, note="完成一组实验"):
    current = nav(d)
    return dict(schema="l01-feedback-v1", sourceSha256="sha", action=action, note=note,
                stage=current["stage"], unit=current["unit"])


def submit(d, action, **kwargs):
    obj = event(d, action)
    obj.update(kwargs)
    return plan.apply_feedback(d, obj, "sha")


class NextAction(unittest.TestCase):
    def test_five_questions(self):
        d = data()
        curr = nav(d)
        self.assertIn("数据已准备好", curr["position"])
        self.assertEqual(curr["success"], d["success"])
        self.assertEqual(curr["reason"], "有可用设备")
        self.assertEqual(curr["action"], "运行实验")
        self.assertEqual(curr["check"], "保留参数和日志")
        self.assertEqual((curr["rescue"], curr["resume"]), ("单测数据加载", "数据正确再跑"))
        self.assertEqual(curr["minutes"], 50)

    def test_same_total_different_uninterrupted_windows(self):
        d = data()
        d["stages"][0]["topics"][0]["requiresMinutes"] = 50
        for slot in (20, 60, None):
            if slot:
                d["sessionMinutes"] = slot
            else:
                d.pop("sessionMinutes")
            report = plan.estimate(d)
            if slot == 60:
                self.assertIsNone(report["timingGuard"])
                self.assertEqual(report["scheduledWeeks"], [1, 1])
                self.assertTrue(nav(d)["canMaster"])
                self.assertEqual(nav(d)["action"], "运行实验")
            else:
                self.assertIn("50 分钟", report["timingGuard"]["reason"])
                self.assertIsNone(report["scheduledWeeks"])
                self.assertEqual(report["deadline"]["status"], "待核对")
                self.assertFalse(nav(d)["canMaster"])
                self.assertEqual(nav(d)["action"], "整理记录表")
                prepared = submit(d, "prepared")
                self.assertFalse(nav(prepared)["canMaster"])
                self.assertNotEqual(nav(prepared)["action"], "整理记录表")
                with self.assertRaises(ValueError):
                    submit(prepared, "mastered")

    def test_short_prep_and_full_task_do_not_share_credit(self):
        d = dict(data(), sessionMinutes=15)
        self.assertEqual(nav(d)["minutes"], 10)
        self.assertFalse(nav(d)["canMaster"])
        with self.assertRaises(ValueError):
            submit(d, "mastered")
        prepared = submit(d, "prepared")
        self.assertEqual(nav(prepared)["unit"], 1)
        self.assertEqual(prepared["stages"][0]["completedUnits"], 0)
        self.assertTrue(nav(prepared)["canMaster"])
        self.assertIn("运行实验", nav(prepared)["action"])
        self.assertEqual(nav(prepared)["check"], "保留参数和日志")
        self.assertEqual(nav(prepared)["minutes"], 15)
        completed = submit(prepared, "mastered")
        self.assertEqual(nav(completed)["unit"], 2)
        self.assertFalse(nav(completed)["canMaster"])

    def test_unavailable_path_is_not_automatically_swapped(self):
        d = data()
        d["routes"][0]["blockedBy"] = "实验室维护"
        r = plan.estimate(d)
        self.assertEqual(r["navigation"]["route"], "读实验结果")
        self.assertIn("实验室维护", r["navigation"]["reason"])
        self.assertEqual(d["routes"][0]["name"], "实验")
        self.assertIsNone(r["scheduledWeeks"])
        self.assertIn("总周数待核对", plan.render(document(d), d))
        self.assertFalse(r["navigation"]["canMaster"])
        d["routes"][1]["confirm"] = "核对日志权限"
        self.assertEqual(nav(d)["route"], "先核对学习条件")

    def test_automatic_time_change_preserves_override_and_pause(self):
        d = dict(data(), weeklyBudgets=[0.25, 0])
        self.assertEqual(nav(d)["focusMinutes"], 15)
        t = submit(d, "time", note="", weeklyHours=4, sessionMinutes=90)
        self.assertEqual(t["weeklyBudgets"], d["weeklyBudgets"])
        self.assertEqual(nav(t)["focusMinutes"], 15)
        plan.set_calendar(t, advance=1)
        self.assertEqual(nav(t)["mode"], "rest")
        self.assertIsNone(nav(t)["minutes"])
        self.assertFalse(nav(t)["canBlock"])
        plan.set_calendar(t, advance=1)
        self.assertEqual(nav(t)["focusMinutes"], 90)
        paused = submit(t, "time", note="", weeklyHours=0, sessionMinutes=60)
        self.assertEqual(nav(paused)["mode"], "paused")
        self.assertFalse(nav(paused)["canMaster"])
        self.assertEqual(nav(paused)["unit"], 1)

    def test_stuck_recovery_and_final_self_check(self):
        d = data()
        blocked = submit(d, "blocked", note="本地私密说明")
        self.assertEqual(nav(blocked)["action"], "单测数据加载")
        self.assertEqual(nav(blocked)["check"], "保留参数和日志")
        self.assertEqual(blocked, submit(blocked, "blocked", note="本地私密说明"))
        self.assertNotIn("本地私密说明", render_guide(blocked, plan.estimate(blocked), "sha"))
        self.assertEqual(plan.estimate(blocked)["knownHours"], plan.estimate(d)["knownHours"])
        one = submit(blocked, "mastered")
        self.assertEqual(nav(one)["action"], "核对日志和指标")
        two = submit(one, "mastered")
        self.assertEqual(nav(two)["mode"], "check")
        self.assertFalse(two["stages"][0]["passed"])
        three = submit(two, "mastered")
        three["weeklyHours"] = 0
        self.assertEqual(nav(three)["mode"], "done")
        self.assertFalse(nav(three)["canMaster"])
        self.assertIn("已排阶段全部达标", plan.render(document(three), three))

    def test_unknown_scope_and_recheck(self):
        d = schedule(stage("unknown", None))
        self.assertEqual(nav(d)["mode"], "scope")
        self.assertFalse(nav(d)["canMaster"])
        d = plan.revised(data(), stage="run", completed=2, passed=True)
        failed = plan.revised(d, stage="run", review="needs-practice", note="不能独立复现")
        self.assertEqual(nav(failed)["mode"], "practice")
        self.assertTrue(failed["stages"][0]["passed"])
        self.assertEqual(nav(submit(failed, "mastered"))["mode"], "done")

    def test_feedback_cannot_fill_extra_holes(self):
        d = data()
        d = plan.revised(d, stage="run", done_units=[2])
        self.assertEqual(nav(d)["unit"], 1)
        self.assertEqual(nav(submit(d, "mastered"))["mode"], "check")

    def test_input_validation_before_saving(self):
        for update in ({"sessionMinutes": True}, {"sessionMinutes": 0}, {"routes": [{}]},
                       {"startingPoint": ""}, {"routes": [data()['routes'][0]]*2}):
            with self.subTest(update=update), self.assertRaises(ValueError):
                plan.validate(dict(data(), **update))
        for extra in ({"requiresMinutes": 51}, {"shortAction": ""}, {"minutes": 0}, {"shortMinutes": 50}):
            d = data()
            d["stages"][0]["topics"][0].update(extra)
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                plan.validate(d)
        with self.assertRaises(ValueError):
            plan.reroute(data(), "run=3")
        self.assertEqual(len(plan.reroute(data(), "run=1")["stages"][0]["topics"]), 1)

    def test_corrupt_or_cross_stage_feedback(self):
        d = data()
        before = copy.deepcopy(d)
        for patch in ({"note": " "}, {"note": "x"*241}, {"note": "a\nb"}, {"note": "\ud800"},
                      {"stage": "future"}, {"unit": True}, {"unit": 2}, {"passed": True},
                      {"sourceSha256": "old"}, {"action": "overwrite"}, {"action": "prepared"},
                      {"action": "time", "sessionMinutes": 60, "weeklyHours": -1, "note": ""}):
            bad = dict(event(d, "mastered"), **patch)
            with self.subTest(fields=list(patch)), self.assertRaises(ValueError):
                plan.apply_feedback(d, bad, "sha")
        self.assertEqual(d, before)


class RoundTrip(unittest.TestCase):
    def test_valid_preview_and_invalid_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "original.md"
            feedback = root / "feedback.json"
            before = document(data()).encode()
            source.write_bytes(before)
            def cli(*args):
                return subprocess.run([sys.executable, "-B", str(SCRIPTS / "plan.py"), str(source), *map(str, args)],
                                      capture_output=True, text=True, timeout=8)
            valid = dict(event(data(), "mastered"), sourceSha256=hashlib.sha256(before).hexdigest())
            payload = json.dumps(valid)
            for broken in (payload[:-1]+',"unit":1}', payload+" "*8193, "not json"):
                feedback.write_text(broken)
                proc = cli("--feedback", feedback, "--save")
                self.assertNotEqual(proc.returncode, 0)
                self.assertNotIn("Traceback", proc.stderr)
            feedback.write_text(payload)
            preview = cli("--feedback", feedback)
            self.assertEqual(json.loads(preview.stdout)["navigation"]["unit"], 2)
            for args in (("--weekly", 5), ("--guide", root/"test.html"), ("--stage", "run", "--passed")):
                self.assertNotEqual(cli("--feedback", feedback, *args).returncode, 0)
            self.assertEqual(source.read_bytes(), before)
            self.assertEqual(set(root.iterdir()), {source, feedback})
            self.assertEqual(cli("--session-minutes", 0).returncode, 1)

    def test_example_and_all_topics_end_to_end(self):
        d = plan.read_plan((SCRIPTS.parents[1]/"examples/通知问答.md").read_text(encoding="utf-8"))
        self.assertTrue(plan.estimate(d)["routeValid"])
        self.assertEqual(nav(d)["current"], "给每个片段标出来源")
        for _ in range(20):
            now = nav(d)
            if now["mode"] == "done":
                break
            self.assertLessEqual(now["minutes"], d["sessionMinutes"])
            d = submit(d, "prepared" if now["canPrepare"] else "mastered")
        self.assertEqual(nav(d)["mode"], "done")
