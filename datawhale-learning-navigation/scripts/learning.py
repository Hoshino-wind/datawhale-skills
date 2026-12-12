"""Task-specific budgets, review evidence and shared work across goals."""
import datetime
import math
import re
from fractions import Fraction


KINDS = {"study": "章节读练", "reading": "阅读", "coding": "编程", "experiment": "实验",
         "setup": "环境准备", "project": "项目联调"}
LEVELS = {"seen": "已接触", "understood": "能解释", "reproduced": "能复现",
          "verified": "独立完成", "transferred": "能迁移", "needs-practice": "需补练"}
SUCCESS = ("verified", "transferred")


def good_text(value):
    return isinstance(value, str) and bool(value.strip()) and not re.search(r"[\x00-\x1f\x7f\u2028\u2029]", value)


def validate_learning(stage):
    name = stage["id"]
    kind = stage.get("kind", "study")
    if not isinstance(kind, str) or kind not in KINDS:
        raise ValueError(f"{name} 任务类型应为 " + "、".join(KINDS))
    if "hoursPerUnit" in stage:
        bounds = stage["hoursPerUnit"]
        if (not isinstance(bounds, list) or len(bounds) != 2 or
                not all(type(v) in (int, float) and math.isfinite(v) and v > 0 for v in bounds)
                or bounds[0] > bounds[1]):
            raise ValueError(f"{name} 每单元预算应为两个正数，按下限、上限排列")
    goals = stage.get("targets", [])
    if (not isinstance(goals, list) or not all(good_text(x) and x == x.strip() for x in goals)
            or len(set(goals)) != len(goals)):
        raise ValueError(f"{name} 目标名称应为互不重复的短文本")
    log = stage.get("reviewHistory", [])
    if not isinstance(log, list):
        raise ValueError(f"{name} 复检记录应为列表")
    for entry in log:
        if (not isinstance(entry, dict) or not good_text(entry.get("note"))
                or not good_text(entry.get("date")) or not good_text(entry.get("result"))
                or entry["result"] not in LEVELS):
            raise ValueError(f"{name} 复检记录缺少有效的日期、结果或依据")
        datetime.date.fromisoformat(entry["date"])
    if log and log[-1]["result"] == "needs-practice" and "review" not in stage:
        raise ValueError(f"{name} 补练未复检通过，不能移除当前复检状态")
    if "review" in stage:
        state = stage["review"]
        if not log or state != log[-1]["result"]:
            raise ValueError(f"{name} 复检状态需要对应的最近一次证据")
        if stage["passed"] and state not in SUCCESS + ("needs-practice",):
            raise ValueError(f"{name} 已达标后复检失败请使用 needs-practice")
        if state in SUCCESS and not stage["passed"]:
            raise ValueError(f"{name} 必须完成全部单元并确认通过才能记录独立完成或迁移")


def review_stage(item, result, note):
    if result is None:
        if note is not None:
            raise ValueError("复检依据需与 --review 一同提交")
        return
    if result not in LEVELS or not good_text(note):
        raise ValueError("请用 --note 提供可核对的简短复检依据")
    if result in SUCCESS:
        if item["units"] is None or item["completedUnits"] != item["units"]:
            raise ValueError("完成已核实的全部单元并通过验收后才能记录独立完成或迁移")
        item["passed"] = True
    elif result != "needs-practice" and item["passed"]:
        raise ValueError("已达标阶段如需重新练习，请选择 needs-practice")
    log = item.setdefault("reviewHistory", [])
    entry = dict(date=datetime.date.today().isoformat(), result=result, note=note.strip())
    if not log or log[-1] != entry:
        log.append(entry)
    item["review"] = result


def workload(stage, remaining, hours, count):
    """Never extrapolate a single atypically fast reading across a whole course."""
    kind = stage.get("kind", "study")
    raw = stage.get("hoursPerUnit", [3, 5] if kind == "study" else None)
    baseline = tuple(Fraction(str(n)) for n in raw) if raw is not None else None
    if remaining is None:
        return None, "范围待核对"
    if remaining == 0:
        return (0, 0), "单元已完成"
    rates = baseline
    reason = "计划区间" if "hoursPerUnit" in stage else "读练初估"
    if count >= 2:
        rates = (hours / count,) * 2
        reason = f"{count} 个同类单元实测"
    elif count == 1 and baseline:
        low, high = baseline
        if low <= hours <= high:
            rates = (hours, hours)
            reason = "仅 1 个样本，按实耗暂估"
        else:
            rates = (low, max(high, hours))
            reason = "仅 1 个样本且超出区间，保留下限并核对难度"
    if rates is None:
        return None, KINDS[kind] + "工时待核对"
    return tuple(r * remaining for r in rates), reason


def by_target(stages, rows):
    """Bucket shared stages once. Never assign the whole shared budget to each goal."""
    if not any(s.get("targets") for s in stages):
        return []
    groups = {}
    for stage, row in zip(stages, rows):
        labels = tuple(sorted(stage.get("targets", [])))
        group = groups.setdefault(labels, dict(targets=list(labels), stageIds=[], hours=[0, 0], unknown=[]))
        group["stageIds"].append(stage["id"])
        if row["remainingHours"] is None:
            group["unknown"].append(stage["id"])
        else:
            group["hours"] = [round(a + b, 6) for a, b in zip(group["hours"], row["remainingHours"])]
    return list(groups.values())
