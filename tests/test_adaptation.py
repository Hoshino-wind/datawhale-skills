"""L01 v1.2. All examples and imports run with disposable data."""
import copy
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_navigation import data, nav, submit
from test_plan import SCRIPTS, document, plan, schedule, stage


def experiments(slots=(60, 60)):
    obj = data()
    obj["weekSlots"] = list(slots)
    first = dict(obj["stages"][0]["topics"][0], requiresMinutes=50)
    obj["stages"][0]["topics"] = [first, dict(first, name="第二次实验")]
    return obj


class WeekLedger(unittest.TestCase):
    def test_notice_25_of_30_minutes_spent(self):
        d = plan.read_plan((SCRIPTS.parents[1] / "examples/通知问答.md").read_text())
        d["weeklyHours"] = 0.5
        self.assertEqual(nav(d)["minutes"], 25)
        d = submit(d, "mastered", spentMinutes=25)
        report = plan.estimate(d)
        self.assertEqual(report["time"]["remainingMinutes"], 5)
        self.assertEqual(report["navigation"]["focusMinutes"], 5)
        self.assertLessEqual(report["navigation"]["minutes"], 5)
        self.assertFalse(report["navigation"]["canMaster"])
        self.assertAlmostEqual(report["deadline"]["availableHours"], 65 / 60, places=6)
        self.assertEqual(d["stages"][1]["actualHours"], None)
        updated = plan.revised(d, stage="retrieve", hours=3)
        self.assertEqual(plan.estimate(updated)["time"], report["time"])

    def test_partial_work_changes_only_current_week_and_advances_once(self):
        d = dict(data(), weeklyBudgets=[1, 0, 2], weekSlots=[20, 40], deadlineWeeks=3)
        before = copy.deepcopy(d)
        p = submit(d, "progress", note="", spentMinutes=15)
        self.assertEqual(d, before)
        self.assertEqual(p["stages"][0]["completedUnits"], 0)
        self.assertEqual(nav(p)["focusMinutes"], 5)
        p = submit(p, "close-slot", note="")
        self.assertEqual(plan.estimate(p)["time"]["slots"], [40])
        self.assertEqual(plan.estimate(p)["time"]["spentMinutes"], 15)
        p = submit(p, "progress", spentMinutes=40)
        self.assertEqual(nav(p)["mode"], "rest")
        self.assertEqual(plan.estimate(p)["deadline"]["availableHours"], 2)
        self.assertIn("已学 55 分钟", plan.render(document(p), p))
        plan.set_calendar(p, advance=1)
        self.assertNotIn("weekSlots", p)
        self.assertEqual(plan.estimate(p)["time"]["spentMinutes"], 0)
        self.assertEqual(nav(p)["mode"], "rest")
        self.assertEqual(len(p["timeLog"]), 3)
        plan.set_calendar(p, advance=1)
        self.assertEqual(nav(p)["focusMinutes"], 60)
        self.assertEqual(plan.estimate(p)["time"]["remainingMinutes"], 120)

    def test_no_actual_claim_from_an_estimate_and_no_private_note_in_report(self):
        d = submit(data(), "blocked", note="一段个人说明")
        self.assertEqual(plan.estimate(d)["time"]["spentMinutes"], 0)
        p = submit(d, "progress", note="一段个人说明", spentMinutes=9)
        self.assertEqual(nav(p)["mode"], "practice")
        self.assertNotIn("一段个人说明", json.dumps(plan.estimate(p), ensure_ascii=False))
        p = submit(p, "blocked", note="一段个人说明", spentMinutes=11)
        self.assertEqual(nav(p)["recovery"]["attempts"], 2)
        self.assertEqual(plan.estimate(p)["time"]["spentMinutes"], 20)

    def test_resume_partial_work_and_recheck_deadline_after_a_block(self):
        p = submit(data(), "progress", note="个人笔记不公开", spentMinutes=10)
        self.assertIn("上次保存的位置", nav(p)["action"])
        self.assertNotIn("个人笔记", nav(p)["action"])
        p = submit(p, "blocked", note="任务卡住了")
        self.assertEqual(plan.estimate(p)["deadline"]["status"], "时间紧")
        p = plan.revised(p, weekly=5)
        self.assertEqual(plan.estimate(p)["deadline"]["status"], "待核对")

    def test_windows_whole_week_against_override_and_pause(self):
        d = dict(data(), weeklyBudgets=[1])
        updated = submit(d, "time", note="", weeklyHours=5, sessionMinutes=10, slots=[30, 20])
        p = submit(updated, "progress", spentMinutes=15)
        self.assertEqual(plan.estimate(p)["time"]["slots"], [15, 20])
        p = submit(p, "time", note="", weeklyHours=0, sessionMinutes=30)
        self.assertEqual(nav(p)["mode"], "paused")
        p = submit(p, "time", note="", weeklyHours=5, sessionMinutes=30, slots=[])
        self.assertEqual(plan.estimate(p)["time"]["remainingMinutes"], 45)
        self.assertEqual(plan.estimate(p)["time"]["slots"], [])
        with self.assertRaises(ValueError):
            submit(p, "time", note="", weeklyHours=5, sessionMinutes=60, slots=[60, 1])

    def test_strict_integers_and_action_boundaries(self):
        for value in (True, None, 0, 2.2, "2", 1441):
            with self.subTest(value=value), self.assertRaises(ValueError):
                submit(data(), "progress", spentMinutes=value)
            with self.assertRaises(ValueError):
                plan.validate(dict(data(), weekSlots=[value]))
            with self.assertRaises(ValueError):
                plan.validate(dict(data(), timeLog=[dict(week=0, kind="study", minutes=value)]))
        for op, fields in (("progress", {}), ("close-slot", {"note": ""}),
                           ("progress", {"spentMinutes": 5, "slots": []}),
                           ("time", {"note": "", "weeklyHours": 5, "sessionMinutes": 30, "spentMinutes": 9})):
            with self.assertRaises(ValueError):
                submit(data(), op, **fields)
        for bad in ({"weekIndex": True}, {"weekSlots": [1] * 169}, {"weekSlots": [1440] * 8},
                    {"timeLog": [{"week": 1, "minutes": 2, "kind": "study"}]}, {"timeLog": [1]}):
            with self.assertRaises(ValueError):
                plan.validate(dict(data(), **bad))

    def test_overrun_and_budget_changes_do_not_delete_history(self):
        d = submit(data(), "progress", spentMinutes=90)
        t = plan.revised(d, weekly=1)
        self.assertEqual(nav(t)["mode"], "rest")
        self.assertEqual(plan.estimate(t)["time"]["spentMinutes"], 90)
        t = plan.revised(t, weekly=2)
        self.assertEqual(nav(t)["minutes"], 10)
        self.assertEqual(nav(t)["focusMinutes"], 30)

    def test_random_time_balance(self):
        rng = random.Random(42)
        for _ in range(250):
            slots = [rng.randint(1, 60) for _ in range(rng.randint(1, 10))]
            n = rng.randint(1, sum(slots) + 20)
            d = dict(data(), weeklyHours=12, weekSlots=slots)
            r = plan.estimate(submit(d, "progress", spentMinutes=n))
            self.assertEqual(r["time"]["remainingMinutes"], max(0, sum(slots) - n))
            self.assertEqual(sum(r["time"]["slots"]), r["time"]["remainingMinutes"])
            self.assertLessEqual(r["navigation"]["minutes"] or 0, r["navigation"]["focusMinutes"])


class OrderedWindows(unittest.TestCase):
    def test_same_total_same_maximum_distinct_feasibility(self):
        ok = plan.estimate(experiments())
        self.assertEqual(ok["deadline"]["status"], "已排单元可按期完成")
        self.assertEqual([r["slot"] for r in ok["time"]["reservations"]], [1, 2])
        d = experiments((60, 20, 20, 20))
        bad = plan.estimate(d)
        self.assertEqual(bad["deadline"]["status"], "待核对")
        self.assertEqual(bad["timingGuard"]["unit"], 2)
        self.assertEqual(len(bad["time"]["reservations"]), 1)
        self.assertIsNone(bad["scheduledWeeks"])
        self.assertTrue(bad["navigation"]["canMaster"])
        p = submit(d, "mastered", spentMinutes=50)
        self.assertFalse(nav(p)["canMaster"])
        self.assertEqual(nav(p)["focusMinutes"], 10)
        self.assertNotIn("第二次实验", nav(p)["action"])

    def test_no_double_booking_without_windows(self):
        d = experiments()
        del d["weekSlots"]
        self.assertEqual(plan.estimate(d)["deadline"]["status"], "待核对")
        self.assertTrue(nav(d)["canMaster"])
        with self.assertRaises(ValueError):
            submit(d, "mastered", spentMinutes=10)

    def test_earlier_gap_cannot_pay_for_followup_work(self):
        d = experiments((30, 50))
        d["stages"][0]["hoursPerUnit"] = [.5, .5]
        d["stages"][0]["topics"][1].pop("requiresMinutes")
        r = plan.estimate(d)
        self.assertEqual(r["deadline"]["status"], "待核对")
        self.assertEqual(r["navigation"]["focusMinutes"], 30)
        self.assertFalse(r["navigation"]["canMaster"])
        self.assertIn("第 2 段", r["navigation"]["load"])
        r = plan.estimate(submit(d, "close-slot", note=""))
        self.assertEqual(r["deadline"]["status"], "时间不足")
        self.assertTrue(r["navigation"]["canMaster"])

    def test_mixed_minima_and_early_completion(self):
        d = experiments((30, 55))
        d["stages"][0]["hoursPerUnit"] = [.5, .5]
        t = d["stages"][0]["topics"]
        t[0]["requiresMinutes"] = 20
        t[1].update(minutes=55, requiresMinutes=55)
        r = plan.estimate(d)
        self.assertIsNone(r["timingGuard"])
        self.assertAlmostEqual(r["knownHours"][0], 85 / 60, places=6)
        p = plan.revised(d, stage="run", done_units=[2])
        self.assertEqual(len(plan.estimate(p)["time"]["reservations"]), 1)

    def test_rounding_does_not_invent_a_missing_minute(self):
        d = experiments((10, 40))
        d = plan.reroute(d, "run=1")
        d["stages"][0]["topics"][0]["requiresMinutes"] = 40
        d["stages"][0]["hoursPerUnit"] = [.5, .5]
        self.assertIsNone(plan.estimate(d)["timingGuard"])
        d.update(weeklyBudgets=[0], weekSlots=[])
        self.assertIn("增加 40 分钟", plan.estimate(d)["adaptation"]["options"][2]["detail"])

    def test_consumed_window_does_not_keep_an_unavailable_route_open(self):
        d = dict(data(), weekSlots=[60, 20])
        d["routes"][0]["requiresMinutes"] = 50
        p = submit(d, "progress", spentMinutes=60)
        self.assertEqual(nav(p)["route"], "读实验结果")
        self.assertFalse(nav(p)["canMaster"])


class Replanning(unittest.TestCase):
    def test_advice_has_actual_numbers_and_does_not_authorize_changes(self):
        d = dict(schedule(stage("core", 3), stage("extra", 1, optional=True), weekly=4), deadlineWeeks=2)
        before = copy.deepcopy(d)
        r = plan.estimate(d)["adaptation"]
        self.assertEqual(d, before)
        self.assertIn("4–12 小时", r["reasons"][0])
        self.assertEqual(len(r["options"]), 3)
        self.assertIn("多 3 周", r["options"][0]["detail"])
        self.assertIn("extra", r["options"][1]["detail"])
        self.assertIn("仍差 7 小时", r["options"][1]["detail"])
        self.assertIn("每周约加 360 分钟", r["options"][2]["detail"])

    def test_do_not_drop_prerequisites_or_shared_work(self):
        d = dict(schedule(stage("intro", 1, optional=True), stage("core", 3, requires=["intro"]),
                          stage("shared", 1, optional=True, targets=["甲", "乙"])), deadlineWeeks=1)
        r = plan.estimate(d)["adaptation"]["options"][1]
        self.assertIn("没有可直接推迟", r["detail"])

    def test_do_not_offer_to_remove_the_only_shared_pace_sample(self):
        d = dict(schedule(stage("intro", 3, 2, 2, optional=True, paceKey="same"),
                          stage("core", 2, hoursPerUnit=[10, 10], paceKey="same"), weekly=2), deadlineWeeks=1)
        self.assertIn("没有可直接推迟", plan.estimate(d)["adaptation"]["options"][1]["detail"])

    def test_no_added_hours_in_an_unavailable_week(self):
        d = dict(schedule(stage("core", 3), weekly=4), deadlineWeeks=3, weeklyBudgets=[2, 0, 6])
        choice = plan.estimate(d)["adaptation"]["options"][2]
        self.assertIn("2 个可用周", choice["detail"])
        self.assertIn("加 210 分钟", choice["detail"])

    def test_no_change_without_cause_and_no_pressure_on_pause(self):
        self.assertEqual(plan.estimate(data())["adaptation"]["options"], [])
        self.assertEqual(plan.estimate(dict(data(), weeklyHours=0))["adaptation"]["options"], [])
        r = plan.estimate(dict(data(), deadlineWeeks=0))["adaptation"]
        self.assertIn("期限已到", r["options"][2]["detail"])


class OfflineCLI(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.source = Path(td.name) / "plan.md"
        self.source.write_text(document(data()))

    def run_cli(self, *flags, ok=True):
        r = subprocess.run([sys.executable, "-B", str(SCRIPTS / "plan.py"), str(self.source), *flags],
                           text=True, capture_output=True, timeout=8)
        self.assertEqual(r.returncode == 0, ok, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        if ok:
            return json.loads(r.stdout)

    def test_delta_replay_guards(self):
        args = ("--slots", "60,60", "--spent-minutes", "25")
        preview = self.run_cli(*args)
        self.assertFalse(preview["saved"])
        self.run_cli(*args, "--save", ok=False)
        flags = (*args, "--expect-sha256", preview["sourceSha256"], "--save")
        self.assertTrue(self.run_cli(*flags)["saved"])
        self.run_cli(*flags, ok=False)
        current = self.run_cli()
        self.assertEqual(current["time"]["slots"], [35, 60])
        self.assertEqual(self.run_cli("--close-slot")["time"]["slots"], [60])
        self.assertEqual(self.run_cli("--slots", "default")["time"]["remainingMinutes"], 95)

    def test_profile_is_separate_non_overwriting_and_local(self):
        d = plan.revised(data(), stage="run", completed=2, review="verified", note="私人记录")
        d["stages"][0]["skills"] = ["C01"]
        self.source.write_text(document(d))
        target = self.source.with_suffix(".json")
        self.run_cli("--export-profile", target)
        self.assertNotIn("私人记录", target.read_text())
        self.run_cli("--export-profile", target, ok=False)
        self.run_cli("--export-profile", target.with_suffix(".txt"), ok=False)
        self.source.write_text(document(data()))
        before = self.source.read_bytes()
        preview = self.run_cli("--import-profile", target)
        self.assertEqual(preview["profileChanges"]["added"], ["C01"])
        self.assertEqual(before, self.source.read_bytes())
        self.run_cli("--import-profile", target, "--weekly", "2", ok=False)
        saved = self.run_cli("--import-profile", target, "--save")
        self.assertTrue(saved["saved"])
        self.assertFalse(self.run_cli("--import-profile", target, "--save")["saved"])
        self.assertEqual(saved["navigation"]["unit"], 1)
        target.write_text('{"schema":"l01-profile-v1","skills":{"C01":"verified","C01":"self"}}')
        self.run_cli("--import-profile", target, ok=False)
