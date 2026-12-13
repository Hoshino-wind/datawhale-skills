"""Capability profiles carry no personal prose or completion credit."""
import copy
import unittest

from test_plan import document, plan, schedule, stage
import portfolio


def reviewed(key, level="verified", **kwargs):
    entry = dict(date="2026-12-12", result=level, note="私人复检记录")
    passed = level in ("verified", "transferred", "needs-practice")
    return stage(key, 1, 1, passed=passed, review=level, reviewHistory=[entry], **kwargs)


def profile(**skills):
    return {"schema": "l01-profile-v1", "skills": skills}


class Export(unittest.TestCase):
    def test_export_uses_only_codes_and_evidence_levels(self):
        data = schedule(reviewed("my-private-id", skills=["C01"], title="私人标题"),
                        reviewed("C11+C12", "transferred"), reviewed("C11-other"),
                        reviewed("C30", skills=[]), stage("C20", 1, 1, passed=True),
                        reviewed("C04", "reproduced"))
        data.update(goal="私人目标", evidence={"C01": "旧记录", "C02": "私人经历"},
                    archivedStages=[reviewed("C03")])
        original = copy.deepcopy(data)
        self.assertEqual(portfolio.export_profile(data), profile(
            C01="verified", C02="self", C11="transferred", C12="transferred"))
        self.assertEqual(data, original)

    def test_current_gap_overrides_older_credit_regardless_of_order(self):
        passed = reviewed("C21-work", "transferred")
        gap = reviewed("C21-new", "needs-practice")
        for stages in ((gap, passed), (passed, gap)):
            data = dict(schedule(*stages), evidence={"C21": "以前做过"})
            self.assertEqual(portfolio.export_profile(data), profile())
            self.assertEqual(portfolio.preview(data, profile(C21="verified"))["conflicts"], ["C21"])
            restored = plan.revised(data, stage="C21-new", review="verified", note="新输入重试成功")
            self.assertEqual(portfolio.export_profile(restored), profile(C21="transferred"))

    def test_inconsistent_credit_is_rejected(self):
        for change in (dict(units=2), dict(passed=False), dict(reviewHistory=[]),
                       dict(completedUnits=True), dict(extraCompletedUnits=[3])):
            item = dict(reviewed("C01"), **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                portfolio.export_profile(schedule(item))


class Import(unittest.TestCase):
    def test_prior_achievement_can_supply_prerequisite_but_not_new_stage_credit(self):
        data = schedule(stage("C31-build", 2, 1, 3, requires=["C30"]))
        incoming = profile(C30="verified", C31="transferred")
        original = copy.deepcopy(data)
        self.assertFalse(plan.estimate(data)["routeValid"])
        updated = portfolio.apply_profile(data, incoming)
        report = plan.estimate(updated)
        self.assertTrue(report["routeValid"])
        self.assertEqual(report["nextStep"]["unit"], 2)
        self.assertEqual(updated["stages"], data["stages"])
        self.assertIn("独立完成", updated["evidence"]["C30"])
        self.assertIn("能迁移", updated["evidence"]["C31"])
        self.assertEqual(updated, plan.read_plan(plan.render(document(data), updated)))
        self.assertEqual(portfolio.apply_profile(updated, incoming), updated)
        self.assertEqual(portfolio.export_profile(updated), profile(C30="self", C31="self"))
        updated["stages"][0]["completedUnits"] = 0
        self.assertEqual(data, original)

    def test_preview_separates_existing_local_records_gaps_and_self_reports(self):
        data = schedule(reviewed("C01", "needs-practice"), reviewed("C02", "understood"),
                        stage("C11", 1, 1, passed=True))
        data["evidence"] = {"C03": "当前计划的独立实践"}
        incoming = profile(C01="verified", C02="verified", C03="transferred",
                           C04="self", C05="transferred", C11="verified")
        self.assertEqual(portfolio.preview(data, incoming),
                         dict(added=["C05"], selfReported=["C04"], retained=["C03", "C11"],
                              conflicts=["C01", "C02"]))
        updated = portfolio.apply_profile(data, incoming)
        self.assertEqual(set(updated["evidence"]), {"C03", "C05"})
        self.assertEqual(updated["evidence"]["C03"], data["evidence"]["C03"])
        self.assertEqual(updated["stages"], data["stages"])

    def test_blocked_feedback_survives_preparation_and_suppresses_reexport(self):
        data = schedule(stage("C20", 2))
        incoming = profile(C20="transferred")
        updated = portfolio.apply_profile(data, incoming)
        updated["stages"][0]["feedbackHistory"] = [
            dict(date="2026-12-12", unit=1, action=action, note="个人记录") for action in ("blocked", "prepared")]
        self.assertEqual(portfolio.preview(updated, incoming)["conflicts"], ["C20"])
        self.assertEqual(portfolio.export_profile(updated), profile())
        resumed = plan.revised(updated, stage="C20", completed=1)
        self.assertEqual(portfolio.export_profile(resumed), profile(C20="self"))

    def test_generic_environment_credit_cannot_prove_linux_and_docker(self):
        data = schedule(stage("C21", 1, resource="https://github.com/datawhalechina/all-in-rag"))
        imported = portfolio.apply_profile(data, profile(C02="verified", C20="verified"))
        self.assertEqual([a["code"] for a in plan.estimate(imported)["audit"]], ["check_environment"])

    def test_empty_and_self_only_are_noops(self):
        data = schedule(stage("C20", 1, requires=["C01"]))
        for incoming in (profile(), profile(C01="self")):
            self.assertEqual(portfolio.apply_profile(data, incoming), data)

    def test_reject_unknown_fields_abilities_and_nonportable_values_atomically(self):
        data = schedule(stage("C30", 1))
        original = copy.deepcopy(data)
        for incoming in (None, [], {}, dict(profile(), schema="other"), dict(profile(), note="个人资料"),
                         dict(profile(), skills=[]), profile(C01="verified", C99="verified"),
                         profile(C01="needs-practice"), profile(C01="reproduced"),
                         profile(C01="verified\n"), profile(C01=True), profile(C01={"note": "个人资料"})):
            with self.subTest(incoming=incoming), self.assertRaises(ValueError):
                portfolio.apply_profile(data, incoming)
        self.assertEqual(data, original)


if __name__ == "__main__":
    unittest.main()
