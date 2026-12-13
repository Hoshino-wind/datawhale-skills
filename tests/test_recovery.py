"""Blocker-specific practice, safe material alternatives and the original acceptance test."""
import copy
import json
import unittest

from test_navigation import data, nav, submit
from test_plan import SCRIPTS, plan
from guide import render_guide
from recovery import diagnose, validate


def alternate(target):
    return dict(name="备课手册", section="实验记录", resource="https://example.org/labs",
                checkedOn="2025-01-23", requires="能读取日志", target=target)


def stuck(*notes, unit=1):
    return dict(feedbackHistory=[dict(action="blocked", note=note, unit=unit) for note in notes])


class Coaching(unittest.TestCase):
    def test_three_different_actions_without_repeating_a_resolved_symptom(self):
        d = plan.read_plan((SCRIPTS.parents[1]/"examples/通知问答.md").read_text(encoding="utf-8"))
        # The exercise must also work for old plans with no alternative textbook.
        d["stages"][1]["topics"][1].pop("alternate", None)
        original = copy.deepcopy(d)
        actions = []
        for n, (note, term) in enumerate([
                ("文件名和页码都没有保存", "页码"),
                ("文件名和页码都保留了，但两个片段编号一样，查回去总是第一个", "甲-1"),
                ("这一步已连续失败三次，检查过文件名、页码仍没有解决", "前置")], 1):
            d = submit(d, "blocked", note=note)
            current = nav(d)
            self.assertEqual(current["recovery"]["attempts"], n)
            self.assertIn(term, current["action"])
            self.assertNotIn(note, json.dumps(current, ensure_ascii=False))
            self.assertEqual(current["check"], nav(original)["check"])
            self.assertEqual(current["unit"], 2)
            self.assertEqual(d["routes"], original["routes"])
            actions.append(current["action"])
        self.assertEqual(len(set(actions)), 3)
        self.assertIn("编号", actions[-1])
        self.assertIn("复核", nav(submit(d, "blocked", note="换样例也失败"))["action"])

    def test_route_by_failure_not_just_by_topic(self):
        for note, term in (
            ("检索没有命中任何片段", "入库"),
            ("明明命中原句，模型输入却没有这段", "实际发给模型"),
            ("检索到了但是回答错了", "未知"),
            ("资料没写地点，模型却编了一个", "未知"),
            ("PyTorch 参数没有变化", "梯度"),
            ("Python 找不到模块", "解释器"),
            ("又报 KeyError", "字段名"),
            ("SQL 把两张表关联后订单编号重复了", "匹配次数"),
            ("原来的片段编号冲突解决了，但页码没保存", "页码"),
            ("只能照抄样例", "遮住"),
            ("没有设备", "权限"),
        ):
            with self.subTest(note=note):
                diagnosis = diagnose(stuck(note), 1)
                self.assertIn(term, diagnosis["action"])
                self.assertNotIn(note, json.dumps(diagnosis, ensure_ascii=False))

    def test_a_new_symptom_takes_priority_over_repeating_the_old_exercise(self):
        d = data()
        task = d["stages"][0]["topics"][0]
        task["alternate"] = alternate(task["check"])
        d = submit(d, "blocked", note="参数不更新")
        d = submit(d, "blocked", note="换了样例，参数还是没变")
        d = submit(d, "blocked", note="更新恢复正常，但现在导入模块报错")
        diagnosis = nav(d)["recovery"]
        self.assertEqual(diagnosis["attempts"], 3)
        self.assertIn("解释器", diagnosis["action"])
        self.assertNotIn("resource", diagnosis)

    def test_other_units_time_logs_and_preparation_never_count_as_failures_or_mastery(self):
        s = stuck("私密证据")
        s.update(rescue="分步核对输入", resume="换输入再做")
        s["feedbackHistory"].extend([
            dict(action="progress", note="仅花了十分钟", unit=1),
            dict(action="prepared", note="备好输入", unit=1),
            dict(action="blocked", note="检索未命中", unit=2),
        ])
        before = copy.deepcopy(s)
        result = diagnose(s, 1)
        self.assertEqual(s, before)
        self.assertEqual((result["attempts"], result["action"], result["resume"]), (1, s["rescue"], s["resume"]))
        self.assertIsNone(diagnose(s, None))
        s["feedbackHistory"].append(dict(action="mastered", note="已独立完成", unit=1))
        self.assertIsNone(diagnose(s, 1))
        s["feedbackHistory"].append(dict(action="blocked", note="再测失败", unit=1))
        self.assertEqual(diagnose(s, 1)["attempts"], 1)
        self.assertEqual(diagnose(s, 2)["category"], "检索未命中")

    def test_new_attempt_on_same_day_with_time_but_no_repeated_credit(self):
        d = submit(data(), "blocked", note="私密描述", spentMinutes=10)
        d = submit(d, "progress", note="保留半成品", spentMinutes=5)
        self.assertEqual(nav(d)["recovery"]["attempts"], 1)
        d = submit(d, "blocked", note="私密描述", spentMinutes=10)
        self.assertEqual(nav(d)["recovery"]["attempts"], 2)
        self.assertNotEqual(nav(d)["action"], "单测数据加载")
        self.assertEqual(d["stages"][0]["completedUnits"], 0)
        self.assertNotIn("recovery", nav(submit(d, "mastered")))


class Materials(unittest.TestCase):
    def test_alternative_is_suggested_once_with_prerequisites_and_same_test(self):
        d = data()
        task = d["stages"][0]["topics"][0]
        alt = task["alternate"] = alternate(task["check"])
        for n in range(1, 4):
            d = submit(d, "blocked", note=f"私密内容 {n}")
            if n < 3:
                self.assertNotIn("resource", nav(d)["recovery"])
        diagnosis = nav(d)["recovery"]
        self.assertEqual(diagnosis["resource"], alt["resource"])
        self.assertIn(task["check"], diagnosis["resume"])
        for field in ("name", "section", "checkedOn", "requires"):
            self.assertIn(alt[field], diagnosis["action"])
        page = render_guide(d, plan.estimate(d), "sha")
        self.assertIn(alt["resource"], page)
        self.assertNotIn("私密内容", page)
        self.assertNotIn("resource", d["stages"][0])
        self.assertFalse(d["stages"][0]["passed"])

    def test_broken_link_does_not_offer_broken_alternative_again(self):
        d = data()
        task = d["stages"][0]["topics"][0]
        task["alternate"] = alternate(task["check"])
        d = submit(d, "blocked", note="教程链接失效了")
        self.assertIn("resource", nav(d)["recovery"])
        d = submit(d, "blocked", note="备选教材也打不开")
        self.assertNotIn("resource", nav(d)["recovery"])
        d = submit(d, "blocked", note="还是不行")
        self.assertNotIn("resource", nav(d)["recovery"])

    def test_stage_option_does_not_replace_a_different_unit_target(self):
        d = data()
        s = d["stages"][0]
        s["alternate"] = alternate(s["outcome"])
        validate(d)
        s.update(stuck("教材打不开"))
        self.assertNotIn("resource", diagnose(s, 1))
        s.update(stuck("教材打不开", unit=None))
        self.assertIn("resource", diagnose(s, None))

    def test_missing_unsafe_or_mismatched_alternatives_are_rejected(self):
        d = data()
        s = d["stages"][0]
        s["resource"] = "https://example.org/current"
        alt = alternate(s["outcome"])
        for bad in (None, {}, dict(alt, resource=s["resource"] + "/"),
                    dict(alt, resource="https://account@example.org/"),
                    dict(alt, resource="javascript:alert(1)"), dict(alt, hidden="secret"),
                    dict(alt, section=""), dict(alt, requires="\n"), dict(alt, checkedOn="2025-02-30"),
                    dict(alt, checkedOn="9999-12-31"), dict(alt, target="读完即可")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                s["alternate"] = bad
                plan.validate(d)
        del s["alternate"]
        s["topics"][0]["alternate"] = alt
        with self.assertRaises(ValueError):
            validate(d)
        d["stages"] = []
        d["archivedStages"] = [s]
        with self.assertRaises(ValueError):
            validate(d)
