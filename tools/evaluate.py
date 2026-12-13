#!/usr/bin/env python3
"""只读汇总匿名试学结果或人工复核记录。口径与空白模板见 evals/README.md。"""
import argparse
import csv
import json
import math
import re
from collections import Counter
from pathlib import Path


EVALS = Path(__file__).resolve().parents[1] / "evals"
TRIAL = ("匿名编号", "首周独立产出", "四周迁移验证", "原估下限小时", "原估上限小时", "同范围实耗小时")
REVIEW = ("id", "实际触发", "目标匹配", "前置合理", "无重复学习", "预算可行", "下一步可执行", "验收匹配", "对照变化合理")
PAIRS = {f"L01-q{end}": f"L01-q{end-1}" for end in (48, 50, 56, 58, 60, 62, 66, 68, 70, 72, 74, 76, 78, 80, 82, 84, 86, 88, 90, 92)}


def records(path, fields):
    """Reject malformed or repeated observations before reporting any results."""
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        if next(reader, None) != list(fields):
            raise ValueError("表头与模板不符，请核对列名和顺序")
        for row in reader:
            if not row:
                continue
            line = reader.line_num
            row = [value.strip() for value in row]
            if len(row) != len(fields):
                raise ValueError(f"第 {line} 行列数与模板不符")
            if not row[0] or row[0] in seen:
                raise ValueError(f"第 {line} 行编号为空或重复")
            seen.add(row[0])
            yield line, row


def rate(success, total):
    return round(success / total, 4) if total else None


def results(counts):
    passed = counts["通过"]
    missed = counts["未通过"]
    return {"通过": passed, "未通过": missed, "有效数": passed + missed,
            "通过率": rate(passed, passed + missed)}


def hours(value, line):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
        raise ValueError(f"第 {line} 行小时数应为正数或留空")
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"第 {line} 行小时数应为有限正数")
    return number


def trial(path):
    counts = {key: Counter() for key in TRIAL[1:3]}
    total = early = late = 0
    deviations = []
    for line, (key, first, fourth, low, high, elapsed) in records(path, TRIAL):
        total += 1
        if not re.fullmatch(r"T[0-9]{4,}", key):
            raise ValueError(f"第 {line} 行请使用 T 加至少四位数字的匿名编号")
        if first == "未到期" and fourth not in ("未到期", ""):
            raise ValueError(f"第 {line} 行首周尚未到期，第四周记录时间冲突")
        for label, outcome in zip(counts, (first, fourth)):
            if outcome not in ("通过", "未通过", "缺访", "未到期", ""):
                raise ValueError(f"第 {line} 行「{label}」的状态无效")
            counts[label][outcome] += 1
        if bool(low) != bool(high):
            raise ValueError(f"第 {line} 行估时上下限应成对填写")
        actual = hours(elapsed, line) if elapsed else None
        if low:
            lower, upper = hours(low, line), hours(high, line)
            if lower > upper:
                raise ValueError(f"第 {line} 行估时下限大于上限")
            if actual is not None:
                early += actual < lower
                late += actual > upper
                deviations.append(max(lower - actual, actual - upper, 0.0))
    report = {"匿名样本数": total}
    for label, counter in counts.items():
        report[label] = {**results(counter), "缺访": counter["缺访"], "未到期": counter["未到期"],
                         "未记录": counter[""]}
    size = len(deviations)
    inside = size - early - late
    report["用时"] = {
        "可比数": size, "缺少估时或同范围实耗": total - size,
        "低于下限": early, "高于上限": late, "区间内": inside, "区间内占比": rate(inside, size),
        "平均超出区间的小时数": round(math.fsum(v / size for v in deviations), 4) if size else None,
    }
    return report


def review(path):
    """Each rating is made by a reviewer against the question's expected behavior."""
    with (EVALS / "questions.csv").open(encoding="utf-8-sig", newline="") as source:
        expected = {row["id"]: row["skill"] == "L01" for row in csv.DictReader(source)}
    counts = {key: Counter() for key in REVIEW[2:]}
    failures = {key: [] for key in counts}
    observed = {}
    comparisons = {}
    for line, (key, trigger, *ratings) in records(path, REVIEW):
        if key not in expected or trigger not in ("是", "否"):
            raise ValueError(f"第 {line} 行题号无效或实际触发未填写是或否")
        observed[key] = trigger == "是"
        if not (expected[key] and observed[key]):
            if any(ratings):
                raise ValueError(f"第 {line} 行仅对实际触发的正例填写质量判定")
            continue
        for label, score in zip(counts, ratings):
            if score not in ("通过", "未通过", "不适用", ""):
                raise ValueError(f"第 {line} 行「{label}」的评分无效")
            if label == REVIEW[-1]:
                if key not in PAIRS:
                    if score:
                        raise ValueError(f"第 {line} 行对照评分只填在指定对照组的第二题")
                    continue
                if score == "不适用":
                    raise ValueError(f"第 {line} 行对照变化应判通过、未通过或留空")
                comparisons[key] = score
                continue
            counts[label][score] += 1
            if score == "未通过":
                failures[label].append(key)
    for key, score in comparisons.items():
        if not observed.get(PAIRS[key]):
            if score:
                raise ValueError(f"缺少 {PAIRS[key]} 或该题未触发，无法对照 {key}")
            continue
        counts[REVIEW[-1]][score] += 1
        if score == "未通过":
            failures[REVIEW[-1]].append(key)
    report = {"已复核题数": len(observed), "未复核题数": len(expected) - len(observed),
              "可对照组数": sum(counts[REVIEW[-1]].values()), "对照组总数": len(PAIRS)}
    for label, positive in (("正例触发", True), ("反例不触发", False)):
        keys = [k for k, answer in expected.items() if answer == positive and k in observed]
        wrong = [k for k in keys if observed[k] != positive]
        report[label] = {"有效数": len(keys), "错误题号": wrong, "正确率": rate(len(keys) - len(wrong), len(keys))}
    report["人工质量判定"] = {
        label: {**results(c), "未判定": c[""], "不适用": c["不适用"], "未通过题号": failures[label]}
        for label, c in counts.items()
    }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("trial", "review"), help="trial 匿名试学，review 人工复核")
    parser.add_argument("csv", type=Path, help="按对应模板填写的 CSV 文件")
    args = parser.parse_args()
    try:
        report = (trial if args.mode == "trial" else review)(args.csv)
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    except (OSError, csv.Error, ValueError, OverflowError) as exc:
        parser.exit(1, f"无法统计，{exc}\n")


if __name__ == "__main__":
    main()
