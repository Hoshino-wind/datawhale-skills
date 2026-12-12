"""Read-only route quality checks, independent of the progress CLI."""
import copy
import re
import sys
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "datawhale-learning-navigation"
sys.path.insert(0, str(SKILL / "scripts"))
from audit import PREREQS, audit, validate_audit

BOOK = "https://github.com/datawhalechina/llm-universe"


def stage(key, units=1, passed=False, **extra):
    return dict(id=key, units=units, completedUnits=units if passed else 0,
                actualHours=None, passed=passed, **extra)


def route(*stages, **extra):
    return dict(planId="audit", weeklyHours=5, stages=list(stages), **extra)


def findings(plan, code):
    return [item for item in audit(plan) if item["code"] == code]


class Inputs(unittest.TestCase):
    def test_knowledge_card_alignment(self):
        text = (SKILL / "references/capability-map.md").read_text(encoding="utf-8")
        codes = set(re.findall(r"^\| (C\d\d) \|", text, flags=re.M))
        self.assertEqual(set(PREREQS), codes)

    def test_legacy_stages_and_custom_ids(self):
        keys = ["C01", "C20", "C30", "C31", "C10", "C11+C12"]
        self.assertEqual(audit(route(*(stage(k) for k in keys))), [])
        self.assertEqual(audit(route(stage("prep"), stage("myC31"), stage("C300"))), [])

    def test_validates_optional_fields_including_archive(self):
        for evidence in [[], None, {"C20": None}, {"C30": "\n"}, {"custom": "example"},
                         {"C30": ["I have done this"]}]:
            with self.subTest(evidence=evidence), self.assertRaises(ValueError):
                validate_audit(route(stage("C01"), evidence=evidence))
        for data in [dict(skills=None), dict(skills=[{}]), dict(skills=["C99"]),
                     dict(requires=["A", "A"]), dict(requires="C30"), dict(requires=["A B"]),
                     dict(unitKeys=["k", "k"]), dict(unitKeys=[" "]), dict(unitKeys=None),
                     dict(units=None, unitKeys=["name"]), dict(units=True, unitKeys=["name"]),
                     dict(resource=5), dict(unitLabels=[None]), dict(unitKeys=[1])]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                validate_audit(route(stage("A"), archivedStages=[stage("B", **data)]))


class Prerequisites(unittest.TestCase):
    def test_order_and_evidence(self):
        data = route(stage("C31-graph"), stage("C30"), evidence={"C20": "已调模型 API"})
        original = copy.deepcopy(data)
        issue, = audit(data)
        self.assertEqual((issue["stage"], issue["otherStage"], issue["severity"], issue["code"]),
                         ("C31-graph", "C30", "error", "dependency_order"))
        self.assertEqual(data, original)
        data["evidence"]["C30"] = "已能独立调用工具"
        self.assertEqual(audit(data), [])

    def test_archived_stage_cannot_satisfy_a_prerequisite(self):
        data = route(stage("C31"), archivedStages=[stage("C30", passed=True)])
        issue, = audit(data)
        self.assertEqual((issue["code"], issue["severity"], issue["requires"]),
                         ("missing_prerequisite", "warning", "C30"))
        data["evidence"] = {"C30": "用新样例复现手写工具调用"}
        self.assertFalse(audit(data))

    def test_recheck_overrides_stale_credit_and_old_evidence(self):
        data = route(stage("C31"), stage("C30", passed=True), evidence={"C30": "以往通过"})
        self.assertFalse(audit(data))
        data["stages"][1]["review"] = "needs-practice"
        self.assertTrue(findings(data, "review_required"))
        self.assertTrue(findings(data, "dependency_order"))

    def test_read_all_is_not_a_pass(self):
        prior = stage("C30", 4)
        prior["completedUnits"] = 4
        data = route(stage("C31"), prior, evidence={"C20": "模型调用"})
        self.assertTrue(findings(data, "dependency_order"))
        prior["passed"] = True
        self.assertEqual(audit(data), [])

    def test_skill_aliases_and_combined_skills(self):
        data = route(stage("basics", skills=["C01", "C20"]),
                     stage("agents", skills=["C30"]),
                     stage("C31-build"), stage("final", requires=["agents", "C31"]))
        self.assertEqual(audit(data), [])
        data["stages"][2]["skills"] = []
        missing, = audit(data)
        self.assertEqual((missing["code"], missing["requires"]), ("missing_dependency", "C31"))

    def test_explicit_skills_replace_id_inference(self):
        for passed in (False, True):
            data = route(stage("C30", skills=[], passed=passed), stage("C31"),
                         stage("final", requires=["C30"]))
            issue, = audit(data)
            self.assertEqual((issue["stage"], issue["code"], issue["requires"]),
                             ("C31", "missing_prerequisite", "C30"))

    def test_missing_required_stage_is_an_error(self):
        data = route(stage("finish", requires=["prepare"]))
        issue, = audit(data)
        self.assertEqual((issue["code"], issue["severity"], issue["requires"]),
                         ("missing_dependency", "error", "prepare"))

    def test_cycles_include_back_edge(self):
        pairs = route(stage("a", requires=["b"]), stage("b", requires=["c"]), stage("c", requires=["a"]))
        self.assertEqual(findings(pairs, "dependency_cycle")[0]["path"], ["a", "b", "c", "a"])
        self_loop = route(stage("x", requires=["x"]))
        self.assertEqual(findings(self_loop, "dependency_cycle")[0]["path"], ["x", "x"])
        mixed = route(stage("C30", requires=["C31"]), stage("C31"))
        self.assertTrue(findings(mixed, "dependency_cycle"))

    def test_csv_sql_is_contextual(self):
        data = route(stage("C62"), evidence={"C03": "能对 CSV 独立分组统计"})
        self.assertEqual(audit(data), [])
        data["stages"][0]["requires"] = ["C04"]
        self.assertTrue(findings(data, "missing_dependency"))
        data["evidence"]["C04"] = "已完成两张表的关联与聚合"
        self.assertEqual(audit(data), [])

    def test_choices_and_selected_resources(self):
        for evidence in [{"C02": "工具", "C23": "部署"}, {"C12": "训练"}]:
            self.assertEqual(audit(route(stage("C24"), evidence=evidence)), [])
        self.assertTrue(findings(route(stage("C24"), evidence={"C23": "部署"}), "missing_prerequisite"))
        data = route(stage("C42"), evidence={"C01": "会编程"})
        self.assertFalse(audit(data))
        data["stages"][0]["resource"] = "https://github.com/datawhalechina/happy-llm"
        self.assertEqual(audit(data)[0]["requires"], "C41")
        data["stages"][0]["resource"] = "https://github.com/datawhalechina/llms-from-scratch-cn"
        self.assertFalse(audit(data))
        data["stages"][0]["resource"] = "https://github.com/other/happy-llm-2?next=happy-llm"
        self.assertFalse(audit(data))

    def test_environment_rag_only_when_required(self):
        data = route(stage("C21", resource=BOOK), evidence={"C20": "已接入模型"})
        self.assertEqual(audit(data), [])
        data["stages"][0]["resource"] = "https://github.com/datawhalechina/all-in-rag"
        issue, = audit(data)
        self.assertEqual(issue["code"], "check_environment")
        self.assertIn("Linux", issue["message"])
        self.assertIn("Docker", issue["message"])
        data["evidence"]["C02"] = "会使用 Git 和 Python 虚拟环境"
        self.assertEqual(audit(data)[0]["code"], "check_environment")
        data["evidence"]["C02"] = "能在 Linux 下运行 Docker"
        self.assertFalse(audit(data))


class Overlap(unittest.TestCase):
    def test_chapter_is_only_a_hint_and_different_books_are_not_duplicates(self):
        data = route(stage("C21", 3, resource=BOOK, unitLabels=["第 3 章", "第 4 章", "第 5 章"]),
                     stage("C22", resource=BOOK + "/", unitLabels=["第5章"]),
                     evidence={"C20": "已接入模型"})
        issue, = audit(data)
        self.assertEqual((issue["code"], issue["severity"], issue["unit"], issue["otherUnit"]),
                         ("possible_overlap", "warning", 1, 3))
        data["stages"][1]["resource"] = "https://github.com/datawhalechina/other"
        self.assertEqual(audit(data), [])
        for s in data["stages"]:
            del s["resource"]
        self.assertEqual(audit(data), [])

    def test_same_task_different_tasks_and_archived_tasks(self):
        read = "llm-universe/ch5/reading"
        improve = "llm-universe/ch5/optimization"
        data = route(stage("intro", resource=BOOK, unitLabels=["第 5 章"], unitKeys=[read]),
                     stage("project", resource=BOOK, unitLabels=["第 5 章"], unitKeys=[improve]),
                     archivedStages=[stage("old", unitKeys=[read])])
        self.assertEqual(audit(data), [])
        data["stages"][1]["unitKeys"] = [read]
        issue, = audit(data)
        self.assertEqual((issue["code"], issue["severity"], issue["otherStage"]),
                         ("duplicate_unit", "error", "intro"))
        del data["stages"][1]["unitKeys"]
        self.assertEqual(audit(data)[0]["code"], "possible_overlap")

    def test_duplicate_key_inside_one_stage(self):
        data = route(stage("intro", 2, unitKeys=["abc", "abc"]))
        self.assertEqual(audit(data)[0]["code"], "duplicate_unit")


if __name__ == "__main__":
    unittest.main()
