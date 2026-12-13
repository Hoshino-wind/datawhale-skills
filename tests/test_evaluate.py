"""Validate aggregate reports with temporary fixtures only."""
import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import evaluate as ev


def cli(mode, path):
    return subprocess.run([sys.executable, "-B", ev.__file__, mode, str(path)],
                          capture_output=True, text=True, encoding="utf-8")


def rating(key, trigger="是", **marks):
    return [key, trigger] + [marks.get(name, "") for name in ev.REVIEW[2:]]


class Evaluation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "test.csv"

    def fixture(self, headers, *rows):
        with self.path.open("w", newline="", encoding="utf-8-sig") as target:
            writer = csv.writer(target)
            writer.writerow(headers)
            writer.writerows(rows)
        return self.path

    def test_empty_templates(self):
        for mode in ("trial", "review"):
            run = cli(mode, ev.EVALS / (mode + "-template.csv"))
            self.assertEqual(run.returncode, 0, run.stderr)
            report = json.loads(run.stdout)
            if mode == "trial":
                self.assertEqual(report["匿名样本数"], 0)
                for key in ev.TRIAL[1:3]:
                    self.assertIsNone(report[key]["通过率"])
                self.assertIsNone(report["用时"]["区间内占比"])
                self.assertIsNone(report["用时"]["平均超出区间的小时数"])
            else:
                self.assertEqual(report["已复核题数"], 0)
                self.assertIsNone(report["正例触发"]["正确率"])
                self.assertIsNone(report["反例不触发"]["正确率"])
                for dimension in report["人工质量判定"].values():
                    self.assertIsNone(dimension["通过率"])

    def test_followup_and_hour_denominators(self):
        data = self.fixture(ev.TRIAL,
                            ("T0001", "通过", "未通过", 3, 5, 3),
                            ("T0002", "未通过", "未到期", 3, 5, 5),
                            ("T0003", "缺访", "通过", 3, 5, 2.5),
                            ("T0004", "通过", "缺访", 3, 5, 7),
                            ("T0005", "未到期", "未到期", 3, 3, ""),
                            ("T0006", "", "", "", "", 4))
        before = data.read_bytes()
        run = cli("trial", data)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(data.read_bytes(), before)
        self.assertNotIn("T0001", run.stdout)
        report = json.loads(run.stdout)
        self.assertEqual(report["匿名样本数"], 6)
        self.assertEqual(report["首周独立产出"], {"通过": 2, "未通过": 1, "有效数": 3,
                         "通过率": 0.6667, "未到期": 1, "未记录": 1, "缺访": 1})
        self.assertEqual(report["四周迁移验证"], {"通过": 1, "未通过": 1, "有效数": 2,
                         "通过率": 0.5, "未到期": 2, "未记录": 1, "缺访": 1})
        self.assertEqual(report["用时"], {"可比数": 4, "低于下限": 1, "高于上限": 1,
                         "区间内": 2, "缺少估时或同范围实耗": 2, "区间内占比": 0.5,
                         "平均超出区间的小时数": 0.625})

    def test_no_followup_differs_from_zero_passes(self):
        report = ev.trial(self.fixture(ev.TRIAL, ("T0001", "未通过", "缺访", 4, 4, 4)))
        self.assertEqual(report["首周独立产出"]["通过率"], 0)
        self.assertIsNone(report["四周迁移验证"]["通过率"])
        self.assertEqual(report["用时"]["区间内占比"], 1)

    def test_invalid_trial_records(self):
        row = ["T0001", "通过", "未到期", 3, 5, 4]
        cases = [(0, "姓名"), (0, ""), (1, "已读"), (2, "是"), (3, ""), (4, ""),
                 (3, "6"), (3, "-1"), (5, 0), (5, "NaN"), (5, "inf"), (5, "9" * 400)]
        for index, value in cases:
            invalid = row[:]
            invalid[index] = value
            with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                ev.trial(self.fixture(ev.TRIAL, invalid))
        with self.assertRaisesRegex(ValueError, "时间冲突"):
            ev.trial(self.fixture(ev.TRIAL, ("T0001", "未到期", "通过", "", "", "")))
        with self.assertRaisesRegex(ValueError, "重复"):
            ev.trial(self.fixture(ev.TRIAL, row, row))
        with self.assertRaisesRegex(ValueError, "列数"):
            ev.trial(self.fixture(ev.TRIAL, row[:-1]))
        with self.assertRaisesRegex(ValueError, "表头"):
            ev.trial(self.fixture(ev.TRIAL[::-1], row))

    def test_error_is_not_a_partial_report(self):
        data = self.fixture(ev.TRIAL, ["T0001"] + [""] * 5, ["private-value"] + [""] * 5)
        run = cli("trial", data)
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(run.stdout, "")
        self.assertIn("第 3 行", run.stderr)
        self.assertNotIn("private-value", run.stderr)
        self.assertNotIn("Traceback", run.stderr)

    def test_trigger_and_quality_are_distinct(self):
        data = self.fixture(ev.REVIEW,
                            rating("N-q01"), rating("N-q02", "否"), rating("L01-q01", "否"),
                            rating("L01-q48", 目标匹配="未通过", 对照变化合理="未通过"),
                            rating("L01-q47", 目标匹配="通过", 预算可行="不适用"))
        report = ev.review(data)
        self.assertEqual(report["已复核题数"], 5)
        self.assertEqual(report["未复核题数"], 95)
        self.assertEqual(report["正例触发"]["正确率"], 0.6667)
        self.assertEqual(report["正例触发"]["错误题号"], ["L01-q01"])
        self.assertEqual(report["反例不触发"]["正确率"], 0.5)
        self.assertEqual(report["反例不触发"]["错误题号"], ["N-q01"])
        quality = report["人工质量判定"]
        self.assertEqual(quality["目标匹配"]["通过率"], 0.5)
        self.assertEqual(quality["预算可行"]["不适用"], 1)
        self.assertEqual(quality["预算可行"]["未判定"], 1)
        self.assertIsNone(quality["预算可行"]["通过率"])
        self.assertEqual(report["可对照组数"], 1)
        self.assertEqual(quality["对照变化合理"]["未通过题号"], ["L01-q48"])

    def test_pair_coverage(self):
        data = self.fixture(ev.REVIEW, rating("L01-q47", "否"), rating("L01-q48"),
                            rating("L01-q49"), rating("L01-q50"), rating("L01-q56"))
        report = ev.review(data)
        self.assertEqual(report["可对照组数"], 1)
        pair = report["人工质量判定"]["对照变化合理"]
        self.assertIsNone(pair["通过率"])
        self.assertEqual(pair["未判定"], 1)

    def test_navigation_pairs_can_be_reviewed_separately(self):
        rows = []
        for index in range(65, 77):
            score = "" if index % 2 else "未通过" if index == 72 else "通过"
            rows.append(rating(f"L01-q{index}", 对照变化合理=score))
        report = ev.review(self.fixture(ev.REVIEW, *reversed(rows)))
        self.assertEqual(report["对照组总数"], 20)
        self.assertEqual(report["可对照组数"], 6)
        self.assertEqual(report["未复核题数"], 88)
        self.assertEqual(report["正例触发"]["有效数"], 12)
        self.assertIsNone(report["反例不触发"]["正确率"])
        pair = report["人工质量判定"]["对照变化合理"]
        self.assertEqual(pair["通过率"], 0.8333)
        self.assertEqual(pair["未通过题号"], ["L01-q72"])

    def test_invalid_ratings_and_unpaired_comparisons(self):
        for row in [rating("unknown"), rating("N-q01", "通过"), rating("N-q01", 目标匹配="通过"),
                    rating("L01-q47", "否", 目标匹配="通过"), rating("L01-q47", 目标匹配="是"),
                    rating("L01-q47", 对照变化合理="通过"), rating("L01-q48", 对照变化合理="通过"),
                    rating("L01-q48", 对照变化合理="不适用")]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                ev.review(self.fixture(ev.REVIEW, row))

    def test_question_catalog(self):
        with (ev.EVALS / "questions.csv").open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows), 100)
        self.assertEqual(len({row["id"] for row in rows}), len(rows))
        self.assertEqual(len({row["question"] for row in rows}), len(rows))
        for row in rows:
            self.assertNotIn(None, row)
            self.assertTrue(all(row.values()))
            self.assertEqual(row["source"], "模拟")
            self.assertEqual(row["should_trigger"], {"L01": "datawhale-learning-navigation",
                                                     "none": "none"}[row["skill"]])
        positive = {row["id"] for row in rows if row["skill"] == "L01"}
        self.assertEqual(len(positive), 92)
        self.assertTrue((set(ev.PAIRS) | set(ev.PAIRS.values())) <= positive)


if __name__ == "__main__":
    unittest.main()
