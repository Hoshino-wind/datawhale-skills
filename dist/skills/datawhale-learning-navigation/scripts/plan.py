#!/usr/bin/env python3
"""按学习计划中的累计进度重算剩余单元。默认只读，--save 才会备份并更新原文件。"""
import argparse
import copy
import datetime
import hashlib
import json
import math
import os
import re
import stat
import sys
import tempfile
from contextlib import contextmanager
from fractions import Fraction
from pathlib import Path

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import learning
import navigation
import portfolio
import timebox
import adjustment
from audit import audit, validate_audit
from roadmap import duration_text


MARKER = "<!-- datawhale-progress:v1"
BLOCK = re.compile(r"^" + re.escape(MARKER) + r"\r?\n([^\r\n]+)\r?\n-->(?=\r?$)", re.M)
SNAPSHOT = re.compile(r"^> [^\r\n]*<!-- datawhale-snapshot -->(?=\r?$)", re.M)
SAMPLE = [("C01", 7), ("C20", 2), ("C30", 4), ("C31", 3), ("C10", 10), ("C11+C12", 20)]


def positive(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def done_count(stage):
    """连续进度决定下次起点，跳过空缺学完的单元也应从工作量中扣除。"""
    return stage["completedUnits"] + len(stage.get("extraCompletedUnits", []))


def readable(value):
    return isinstance(value, str) and value.strip() and not re.search(r"[\x00-\x1f\x7f]", value)


def validate(plan):
    if not isinstance(plan, dict) or not isinstance(plan.get("planId"), str) or not plan["planId"].strip():
        raise ValueError("缺少计划标识 planId")
    if "goal" in plan and not readable(plan["goal"]):
        raise ValueError("学习目标应为非空单行文字")
    weekly = plan.get("weeklyHours")
    if type(weekly) not in (int, float) or not 0 <= weekly <= 168:
        raise ValueError("每周时间应在 0 到 168 小时之间，0 表示暂停")
    budgets = plan.get("weeklyBudgets", [])
    if (not isinstance(budgets, list) or len(budgets) > 104
            or any(type(v) not in (int, float) or not 0 <= v <= 168 for v in budgets)):
        raise ValueError("可指定未来最多 104 周的可用时间，每周 0–168 小时")
    deadline = plan.get("deadlineWeeks", 0)
    if type(deadline) is not int or not 0 <= deadline <= 2**53 - 1:
        raise ValueError("剩余期限应为非负整数周")
    stages = plan.get("stages")
    if not isinstance(stages, list) or not 1 <= len(stages) <= 6:
        raise ValueError("只列 1–6 个已排阶段，未排目标写在正文中")
    archived = plan.get("archivedStages", [])
    if not isinstance(archived, list):
        raise ValueError("归档阶段应为列表")
    ids = set()
    for stage in stages + archived:
        if not isinstance(stage, dict):
            raise ValueError("阶段格式错误")
        key = stage.get("id")
        if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9_+.-]+", key) or key in ids:
            raise ValueError("阶段 ID 必须有效且唯一")
        ids.add(key)
        total, prefix = stage["units"], stage["completedUnits"]
        actual, passed = stage["actualHours"], stage["passed"]
        if total is not None and (type(total) is not int or total < 1):
            raise ValueError(f"{key} 总单元数应为正整数或 null")
        for field in ("title", "outcome"):
            if field in stage and not readable(stage[field]):
                raise ValueError(f"{key} {field} 应为非空单行文字")
        if "resource" in stage:
            from roadmap import safe_resource
            if not safe_resource(stage["resource"]):
                raise ValueError(f"{key} 资源应为不含账号信息的 HTTPS 链接")
        if "unitLabels" in stage:
            labels = stage["unitLabels"]
            if (not isinstance(labels, list) or not labels or total is None
                    or len(labels) > total or not all(map(readable, labels))):
                raise ValueError(f"{key} 请按顺序提供单元名称，不能超过已核实的总数，每项须非空")
        if type(prefix) is not int or prefix < 0 or (total is not None and prefix > total):
            raise ValueError(f"{key} 完成数超出范围")
        extra = stage.get("extraCompletedUnits", [])
        if not isinstance(extra, list):
            raise ValueError(f"{key} 跳读记录应为单元序号列表")
        previous = prefix + 1
        for index in extra:
            if type(index) is not int or index <= previous or (total is not None and index > total):
                raise ValueError(f"{key} 跳读序号必须严格递增、在范围内且与连续进度之间有空缺")
            previous = index
        done = done_count(stage)
        if actual is not None and (not positive(actual) or done == 0):
            raise ValueError(f"{key} 只能为已完成单元填写正的累计用时")
        if "sample" in stage:
            sample = stage["sample"]
            if (not isinstance(sample, dict) or type(sample.get("units")) is not int
                    or not 0 < sample["units"] < done or not positive(sample.get("hours"))):
                raise ValueError(f"{key} 历史样本必须来自此前已完成的单元")
            if actual is not None and actual <= sample["hours"]:
                raise ValueError(f"{key} 新累计用时必须大于此前样本，请核对累计值")
        if type(passed) is not bool or (passed and done != total):
            raise ValueError(f"{key} 完成全部单元并通过自检才能达标")
        if "paceKey" in stage and (not isinstance(stage["paceKey"], str) or not stage["paceKey"].strip()):
            raise ValueError(f"{key} 校准分组必须为非空字符串")
        learning.validate_learning(stage)
    validate_audit(plan)
    navigation.validate(plan)
    tasks = plan.get("weekTasks", [])
    if not isinstance(tasks, list) or any(t not in ("t1", "t2", "t3", "t4") for t in tasks) or len(set(tasks)) != len(tasks):
        raise ValueError("周任务需用不重复的 t1–t4 表示")
    if plan["planId"] == "agent-algo-6":
        if archived or [(s["id"], s["units"]) for s in stages] != SAMPLE or any("paceKey" in s for s in stages):
            raise ValueError("该进度与六阶段网页不匹配，请核对计划标识和单元数")


def unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"进度块字段重复：{key!r}，请先核对冲突记录")
        obj[key] = value
    return obj


def reject_constant(value):
    raise ValueError(f"进度块含非法数值 {value}")


def read_plan(text):
    matches = BLOCK.findall(text)
    if len(matches) != 1 or text.count("<!-- datawhale-progress:") != 1 or len(SNAPSHOT.findall(text)) > 1:
        raise ValueError("需要唯一的 v1 进度块，旧计划请先按模板核对并补录")
    plan = json.loads(matches[0], object_pairs_hook=unique_fields, parse_constant=reject_constant)
    validate(plan)
    return plan


def measured(stage):
    """同一阶段新累计值覆盖旧样本，二者不能重复相加。"""
    if stage["actualHours"] is not None:
        return Fraction(str(stage["actualHours"])), done_count(stage)
    if "sample" in stage:
        sample = stage["sample"]
        return Fraction(str(sample["hours"])), sample["units"]
    return None, 0


def schedule_weeks(hours, weekly, budgets):
    """从本周开始消耗可用时数，结余可在相邻阶段间沿用。"""
    if not weekly or hours is None:
        return None
    result = []
    for needed in hours:
        used = 0
        for budget in budgets:
            if needed <= 0:
                break
            needed -= budget
            used += 1
        result.append(used + math.ceil(max(0, needed) / weekly))
    return result


def display_hours(value):
    return int(value) if value.denominator == 1 else round(float(value), 6)


def estimate(plan):
    """阶段独立用时只供参考。总工期和里程碑都从累计工时推算。"""
    validate(plan)
    weekly = Fraction(str(plan["weeklyHours"]))
    budgets = [Fraction(str(v)) for v in plan.get("weeklyBudgets", [])]
    timing = timebox.current(plan)
    if timing["plannedSlots"] or timing["spentMinutes"] or timing["closedMinutes"]:
        budgets[:1] = [Fraction(timing["remainingMinutes"], 60)]
    estimates = []
    groups = {}
    for stage in plan["stages"]:
        elapsed, n = measured(stage)
        if elapsed is not None and "paceKey" in stage:
            group = (stage["paceKey"], stage.get("kind", "study"))
            hours, units = groups.get(group, (0, 0))
            groups[group] = hours + elapsed, units + n
    findings = audit(plan)
    valid = not any(f["severity"] == "error" for f in findings)
    rows, unknown, pending = [], [], []
    total_hours = [Fraction(0), Fraction(0)]
    next_step = None
    for s in plan["stages"]:
        done, total = done_count(s), s["units"]
        remaining = None if total is None else total - done
        review = s.get("review")
        status = ("需补练" if review == "needs-practice" else "已达标" if s["passed"]
                  else "待验收" if remaining == 0 else "进行中" if done else "未开始")
        if status in ("待验收", "需补练"):
            pending.append(s["id"])
        kind = s.get("kind", "study")
        hours, count = groups.get((s.get("paceKey"), kind), measured(s))
        work, basis = learning.workload(s, remaining, hours, count)
        estimates.append(work)
        bounded = timebox.workload(s, work)
        if bounded != work:
            basis += "，已计入连续操作下限"
            work = bounded
        if work is None:
            unknown.append(s["id"])
        next_unit = None if remaining == 0 else s["completedUnits"] + 1
        if status != "已达标" and next_step is None:
            action = ("针对性补练" if status == "需补练" else "完成实践验收" if remaining == 0
                      else "核实范围" if remaining is None else "核对任务工时" if work is None else "继续学习")
            next_step = dict(stage=s["id"], action=action, unit=None if status == "需补练" else next_unit)
        if work is not None:
            total_hours = [a + b for a, b in zip(total_hours, work)]
        rows.append(dict(id=s["id"], status=status, remainingUnits=remaining, kind=kind,
                         basis=basis, mastery=learning.LEVELS.get(review),
                         remainingHours=None if work is None else list(map(display_hours, work)),
                         weeks=schedule_weeks(work, weekly, budgets),
                         endWeek=([0, 0] if weekly and remaining == 0 else None if unknown or pending or not valid
                                  else schedule_weeks(total_hours, weekly, budgets)),
                         doneUnits=done, nextUnit=next_unit,
                         extraCompletedUnits=s.get("extraCompletedUnits", []).copy(),
                         measuredUnits=count if hours is not None else 0))
    if not valid:
        conflict = next(f for f in findings if f["severity"] == "error")
        next_step = dict(stage=next_step["stage"] if next_step else conflict["stage"],
                         action="先修正学习路线", unit=None)
    known = valid and len(unknown) < len(rows)
    subtotal = schedule_weeks(total_hours, weekly, budgets) if known else None
    deadline = None
    if "deadlineWeeks" in plan:
        limit = plan["deadlineWeeks"]
        available = sum(budgets[:limit], Fraction(0)) + max(0, limit - len(budgets)) * weekly
        if not weekly:
            state = "暂停"
        elif not valid:
            state = "需修正路线"
        elif total_hours[0] > available:
            state = "时间不足"
        elif unknown or pending:
            state = "待核对"
        elif total_hours[1] > available:
            state = "时间紧"
        else:
            state = "已排单元可按期完成"
        deadline = dict(weeks=limit, status=state, availableHours=display_hours(available) if weekly else None,
                        shortfallHours=[display_hours(max(0, h - available)) for h in total_hours]
                        if weekly and known else None)
    report = dict(stages=rows, paused=not weekly, knownWeeks=subtotal, scheduledWeeks=None if unknown or not valid else subtotal,
                routeValid=valid, audit=findings, targetGroups=learning.by_target(plan["stages"], rows) if valid else [],
                knownHours=list(map(display_hours, total_hours)) if known else None,
                thisWeekHours=display_hours((budgets or [weekly])[0]) if weekly else 0,
                deadline=deadline, nextStep=next_step, unknown=unknown, pending=pending,
                archivedIds=[s["id"] for s in plan.get("archivedStages", [])])
    report["time"] = timing
    guard = navigation.timing_guard(plan, report, estimates)
    report["timingGuard"] = guard
    if guard:
        report["scheduledWeeks"] = None
        reached = False
        for row in rows:
            reached |= row["id"] == guard["stage"]
            if reached and row["remainingUnits"] != 0:
                row["endWeek"] = None
        if deadline and deadline["status"] not in ("时间不足", "暂停"):
            deadline["status"] = "待核对"
        findings.append(dict(code="check_time_or_route", severity="warning",
                             stage=guard["stage"], message=guard["reason"]))
    report["navigation"] = navigation.describe(plan, report)
    if (deadline and report["navigation"].get("recovery") and deadline["status"] == "已排单元可按期完成"):
        deadline["status"] = "待核对"
    report["adaptation"] = adjustment.suggest(plan, report, max(0, total_hours[1] - available) if deadline else 0)
    return report


def add_progress(item, completed, done_units):
    """按阶段内的序号合并。无需为很大的连续范围展开数组。"""
    prefix = item["completedUnits"]
    if completed is not None:
        if done_units is not None:
            raise ValueError("连续完成数和指定单元只能选一种方式更新")
        if type(completed) is not int or completed < prefix:
            raise ValueError("进度回退或格式错误，请先核对计划版本")
        prefix = completed
    extra = set(item.get("extraCompletedUnits", []))
    if done_units is not None:
        if not isinstance(done_units, (list, tuple)) or not done_units:
            raise ValueError("请提供已完成的单元序号")
        for n in done_units:
            if type(n) is not int or n < 1:
                raise ValueError("单元序号从 1 开始")
            extra.add(n)
    while prefix + 1 in extra:
        prefix += 1
    pending = sorted(n for n in extra if n > prefix)
    old_count = done_count(item)
    if prefix + len(pending) == old_count:
        return
    if item["actualHours"] is not None:
        item["sample"] = {"units": old_count, "hours": item["actualHours"]}
    item["actualHours"] = None
    item["completedUnits"] = prefix
    if pending:
        item["extraCompletedUnits"] = pending
    else:
        item.pop("extraCompletedUnits", None)


def revised(plan, *, weekly=None, stage=None, completed=None, done_units=None, units=None,
            hours=None, passed=False, review=None, note=None):
    """用累计值替换，重复汇报不会累加，已知进度不能静默回退。"""
    validate(plan)
    new = copy.deepcopy(plan)
    if weekly is not None:
        new["weeklyHours"] = weekly
    if stage is not None:
        item = next((s for s in new["stages"] if s["id"] == stage), None)
        if item is None:
            raise ValueError("找不到要更新的阶段")
        if units is not None:
            if item["units"] is not None and item["units"] != units:
                raise ValueError("已有明确的单元总数，请核对范围后再调整计划")
            item["units"] = units
        add_progress(item, completed, done_units)
        if hours is not None:
            if item["actualHours"] is not None and hours < item["actualHours"]:
                raise ValueError("新累计用时小于原记录，请核对累计值")
            item["actualHours"] = hours
        if passed:
            if review is not None or item.get("review") == "needs-practice":
                raise ValueError("请单独使用 --review 和 --note 记录复检结果")
            if item.get("review") not in learning.SUCCESS:
                item.pop("review", None)
            item["passed"] = True
        learning.review_stage(item, review, note)
    elif any(x is not None for x in (completed, done_units, units, hours, review, note)) or passed:
        raise ValueError("请指定 --stage")
    validate(new)
    return new


def reroute(plan, route):
    """按稳定的阶段 ID 重排。沿用同一序列时只允许改变末尾范围。"""
    validate(plan)
    if plan["planId"] == "agent-algo-6":
        raise ValueError("六阶段示例页绑定固定路线，改变结构请先另存为独立计划并更换标识")
    new = copy.deepcopy(plan)
    pool = {s["id"]: s for s in new.pop("archivedStages", []) + new["stages"]}
    ordered = []
    for spec in route.split(","):
        key, sep, size = spec.strip().partition("=")
        if sep and not re.fullmatch(r"[1-9][0-9]*|[?]", size):
            raise ValueError("阶段总数应为正整数或 ?")
        units = int(size) if sep and size != "?" else None
        if key in pool:
            s = pool.pop(key)
            if sep and units != s["units"]:
                if units is None:
                    raise ValueError("不能清除已有明确单元数")
                if done_count(s) > units or any(n > units for n in s.get("extraCompletedUnits", [])):
                    raise ValueError("调整范围会丢失已完成单元，换教材或删除已学内容请使用新的阶段 ID")
                if "unitLabels" in s:
                    s["unitLabels"] = s["unitLabels"][:units]
                for field in ("unitKeys", "topics"):
                    if field in s:
                        if units > len(s[field]):
                            raise ValueError("已有明确的任务标识或知识点，请为新增练习单独建立阶段")
                        s[field] = s[field][:units]
                if s.get("review") in learning.SUCCESS:
                    s.pop("review")
                s["units"] = units
                s["passed"] = False
        else:
            if not sep:
                raise ValueError("新阶段请指定总数，例如 C21=3 或 C51=?，同一 ID 不能重复")
            s = dict(id=key, units=units, completedUnits=0, actualHours=None, passed=False)
        ordered.append(s)
    new["stages"] = ordered
    if pool or plan.get("archivedStages") == []:
        new["archivedStages"] = list(pool.values())
    if ordered != plan["stages"] and new.get("weekTasks"):
        new["weekTasks"] = []
    validate(new)
    return new


def route_diff(before, after):
    old = {s["id"]: s["units"] for s in before["stages"]}
    new = {s["id"]: s["units"] for s in after["stages"]}
    archived = {s["id"]: s["units"] for s in before.get("archivedStages", [])}
    previous = {**old, **archived}
    return dict(before=list(old), after=list(new),
                added=[k for k in new if k not in old and k not in archived],
                restored=[k for k in new if k in archived],
                archived=[k for k in old if k not in new],
                resized={k: [previous[k], new[k]] for k in new if k in previous and previous[k] != new[k]},
                oldWeekTasks=before.get("weekTasks", []) if before["stages"] != after["stages"] else [])


def set_calendar(plan, budgets=None, deadline=None, clear_deadline=False, advance=0):
    """周预算和期限都是相对本周的值。只有显式前进时才移动窗口。"""
    if type(advance) is not int or advance < 0:
        raise ValueError("经过的周数应为非负整数")
    if advance:
        timebox.advance(plan, advance)
        if "weeklyBudgets" in plan:
            plan["weeklyBudgets"] = plan["weeklyBudgets"][advance:]
        if "deadlineWeeks" in plan:
            plan["deadlineWeeks"] = max(0, plan["deadlineWeeks"] - advance)
        if plan.get("weekTasks"):
            plan["weekTasks"] = []
    if budgets is not None:
        plan["weeklyBudgets"] = budgets
    if plan.get("weeklyBudgets") == [] and (advance or budgets is not None):
        plan.pop("weeklyBudgets")
    if clear_deadline:
        plan.pop("deadlineWeeks", None)
    elif deadline is not None:
        plan["deadlineWeeks"] = deadline
    validate(plan)


def parse_budgets(raw):
    if raw == "default":
        return []
    try:
        return [float(n) for n in raw.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("用英文逗号分隔每周小时数，如 2,0,6") from exc


def render(text, plan):
    result = estimate(plan)
    check_route(result)
    newline = "\r\n" if "\r\n" in text else "\n"
    payload = json.dumps(plan, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace(">", r"\u003e")
    block = newline.join([MARKER, payload, "-->"])
    stages = []
    for s, row in zip(plan["stages"], result["stages"]):
        line = f'{s["id"]} {row["doneUnits"]}/{s["units"] or "?"} {row["status"]}'
        if row["mastery"] and row["mastery"] != row["status"]:
            line += f'（{row["mastery"]}）'
        if row["measuredUnits"] == 1 and row["remainingUnits"]:
            line += "（单样本暂估）"
        if row["extraCompletedUnits"]:
            extra = "、".join(map(str, row["extraCompletedUnits"]))
            line += f'（已提前完成单元 {extra}，从单元 {row["nextUnit"]} 继续）'
        elapsed, n = measured(s)
        if elapsed is not None:
            line += f"（已记录 {n} 个单元，共 {float(elapsed):g} 小时）"
        stages.append(line)
    progress = "，".join(stages)
    tasks = "、".join(plan.get("weekTasks", [])) or "无"
    if not result["nextStep"]:
        duration = "已排阶段全部达标"
    elif result["paused"]:
        duration = "计划暂停"
    elif result["unknown"] or result["timingGuard"]:
        duration = "总周数待核对"
    elif result["scheduledWeeks"] == [0, 0]:
        duration = "已排单元已学完，实践待验收，用时待估" if result["pending"] else "已排阶段全部达标"
    else:
        lo, hi = result["scheduledWeeks"]
        span = str(lo) if lo == hi else f"{lo}–{hi}"
        duration = f"已排单元预计还需 {span} 周"
        if any(row["status"] == "待验收" for row in result["stages"]):
            duration += "，待验收练习另计"
    timing = result["time"]
    if timing["plannedSlots"] or timing["spentMinutes"] or timing["closedMinutes"]:
        duration += (f'，本周已学 {timing["spentMinutes"]} 分钟，已结束未用 {timing["closedMinutes"]} 分钟'
                     f'，剩余 {timing["remainingMinutes"]} 分钟')
    elif not result["paused"] and plan.get("weeklyBudgets"):
        duration += f'，本周可用 {result["thisWeekHours"]:g} 小时'
    if result["deadline"] and not result["paused"]:
        target = result["deadline"]
        duration += f'，{target["weeks"]} 周内可用 {duration_text(target["availableHours"])}（{target["status"]}）'
    if result["archivedIds"]:
        duration += "，已移出本期 " + "、".join(result["archivedIds"])
    if any(row["status"] == "需补练" for row in result["stages"]):
        duration += "，补练及复检另计"
    if any("feedbackHistory" in s or "topics" in s for s in plan["stages"]) or "sessionMinutes" in plan:
        nav = result["navigation"]
        caption = nav["current"] + " · " + nav["action"]
        caption = re.sub(r"([\\`*_{}\[\]()#+!|<>])", r"\\\1", caption)
        duration += " · " + (f'本次试做 {nav["minutes"]} 分钟 · ' if nav["minutes"] else "") + caption
    summary = (f'> **学习进度快照** {datetime.date.today()} · 每周 {plan["weeklyHours"]:g} 小时 · '
               f'{duration} · {progress} · 本周已勾选 {tasks} <!-- datawhale-snapshot -->')
    if SNAPSHOT.search(text):
        text = SNAPSHOT.sub(lambda _: summary, text)
    else:
        block = summary + newline + newline + block
    return BLOCK.sub(lambda _: block, text)


def check_writable(path):
    mode = path.lstat().st_mode
    if not stat.S_ISREG(mode) or path.is_symlink():
        raise ValueError("只更新普通计划文件")
    if not (mode & 0o222) or not os.access(path, os.W_OK):
        raise ValueError("计划文件只读，未写入或备份，请另存到可写位置")


@contextmanager
def write_lock(path):
    # 替换计划会改变文件标识。锁要用稳定的同目录文件，释放时不能删除它。
    anchor = path.with_name("." + path.name + ".datawhale.lock")
    if anchor.is_symlink():
        raise ValueError("锁文件不能是符号链接")
    fd = os.open(anchor, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("计划锁不是普通文件")
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (BlockingIOError, PermissionError) as exc:
            raise ValueError("计划正在被其他进程保存，请重新读取后再试") from exc
        yield
    finally:
        # 关闭句柄释放系统锁，进程意外退出时也不会留下永久占用。
        os.close(fd)


def save(path, original, updated):
    """受同一写锁保护，拒绝基于旧版本的保存，保留唯一备份。"""
    check_writable(path)
    new = read_plan(updated)
    with write_lock(path):
        check_writable(path)
        if original != path.read_bytes():
            raise ValueError("文件有新改动，请重新读取")
        if read_plan(original.decode("utf-8"))["planId"] != new["planId"]:
            raise ValueError("计划标识不同，请另存为新计划")
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            staged = Path(tmp.name)
        try:
            staged.write_bytes(updated.encode("utf-8"))
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", suffix=".bak",
                                             delete=False) as backup:
                backup.write(original)
            # 兼顾不使用本脚本的编辑器在创建备份时改动原文件的情况。
            check_writable(path)
            if original != path.read_bytes():
                raise ValueError("文件有新改动，请重新读取")
            os.replace(staged, path)
            return backup.name
        finally:
            staged.unlink(missing_ok=True)


def parse_units(text):
    if not re.fullmatch(r"[1-9][0-9]*(?:,[1-9][0-9]*)*", text):
        raise argparse.ArgumentTypeError("用英文逗号分隔从 1 起的单元序号，如 1,3")
    return [int(n) for n in text.split(",")]


EDITABLE = ("title", "outcome", "resource", "unitLabels", "unitKeys", "kind",
            "hoursPerUnit", "targets", "skills", "requires", "why", "rescue", "resume", "topics", "alternate", "optional")


def progress_data(plan):
    """Exclude editable planning fields, keeping all progress, evidence history and archives."""
    core = copy.deepcopy(plan)
    for field in ("goal", "evidence", *navigation.PUBLIC):
        core.pop(field, None)
    for stage in core["stages"]:
        for field in EDITABLE:
            stage.pop(field, None)
    return core


def check_draft(path, expected, original, revised_plan):
    """正文和进度一起提交，不接受由旧进度生成的计划副本。"""
    if expected is None:
        raise ValueError("使用正文草稿时需提供初次读取的 --expect-sha256")
    text = path.read_bytes().decode("utf-8")
    draft = read_plan(text)
    if not body_lines(text):
        raise ValueError("草稿不能只有进度块或快照，请保留完整计划正文和学习记录")
    if progress_data(draft) not in (progress_data(original), progress_data(revised_plan)):
        raise ValueError("草稿中的进度与原计划或本次变更不一致，请核对版本")
    for field in ("goal", "evidence", *navigation.PUBLIC):
        if field in draft:
            revised_plan[field] = draft[field]
    captions = {s["id"]: s for s in draft["stages"]}
    for stage in revised_plan["stages"]:
        source = captions.get(stage["id"], {})
        for field in EDITABLE:
            if field in source and (field not in ("unitLabels", "unitKeys", "topics") or source["units"] == stage["units"]):
                if field == "topics" and stage.get("topics") and (done_count(stage) or stage.get("feedbackHistory")):
                    if [t["name"] for t in source[field]] != [t["name"] for t in stage[field]]:
                        raise ValueError("已有学习记录，请保留原知识点名称与顺序")
                if field == "kind" and done_count(stage) and source[field] != stage.get(field, "study"):
                    raise ValueError("已开始的阶段不能直接换任务类型，请为新任务另建阶段")
                if field in ("unitLabels", "unitKeys") and stage.get(field) and done_count(stage):
                    previous = stage[field]
                    if source[field][:len(previous)] != previous:
                        raise ValueError("已有学习记录，不能直接更换单元名称或顺序，请核对原阶段或另建阶段")
                stage[field] = source[field]
    return text


def body_lines(text):
    body = BLOCK.sub("", SNAPSHOT.sub("", text))
    return [line.strip() for line in body.splitlines() if line.strip()]


def check_route(report):
    errors = [item["message"] for item in report["audit"] if item["severity"] == "error"]
    if errors:
        raise ValueError("请先修正路线。" + " ".join(errors))


def apply_feedback(plan, feedback, revision):
    """Import one operation on the currently displayed item, never an entire client-side plan."""
    report = estimate(plan)
    check_route(report)
    nav = report["navigation"]
    navigation.check_feedback(feedback, revision, nav)
    op, note = feedback["action"], feedback["note"]
    key, unit = nav["stage"], nav["unit"]
    if op == "mastered" and unit and "spentMinutes" in feedback:
        task = next(s for s in plan["stages"] if s["id"] == key)
        if feedback["spentMinutes"] < navigation.topic_at(task, unit).get("requiresMinutes", 0):
            raise ValueError("本次用时不足以完成连续操作，请核实实际用时或只记录练习")
    if op == "time":
        updated = revised(plan, weekly=feedback["weeklyHours"])
        updated["sessionMinutes"] = feedback["sessionMinutes"]
        if "slots" in feedback:
            timebox.set_slots(updated, feedback["slots"])
    elif op == "close-slot":
        updated = copy.deepcopy(plan)
        timebox.record(updated, close=True)
    else:
        if op in ("blocked", "prepared", "progress"):
            updated = copy.deepcopy(plan)
        elif unit is not None:
            updated = revised(plan, stage=key, done_units=[unit])
        else:
            updated = revised(plan, stage=key, review="verified", note=note)
        stage = next(item for item in updated["stages"] if item["id"] == key)
        history = stage.setdefault("feedbackHistory", [])
        event = dict(date=datetime.date.today().isoformat(), action=op, unit=unit, note=note)
        if not history or history[-1] != event or "spentMinutes" in feedback:
            history.append(event)
        if "spentMinutes" in feedback:
            timebox.record(updated, feedback["spentMinutes"])
    validate(updated)
    return updated


def export_map(target, plan, report, source_hash=None):
    """Export only structured progress data. Never replace a user's existing file."""
    check_route(report)
    from roadmap import render_map
    if target.suffix.lower() not in (".html", ".htm"):
        raise ValueError("学习地图请选择新的 HTML 文件名")
    if source_hash is not None:
        from guide import render_guide
        data = render_guide(plan, report, source_hash).encode("utf-8")
    else:
        data = render_map(plan, report).encode("utf-8")
    write_new(target, data, "地图")


def write_new(target, data, kind):
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise ValueError(f"{kind}文件已存在，请另选文件名，原文件未改动") from exc
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
    except OSError:
        target.unlink(missing_ok=True)
        raise


def parse_slots(raw):
    if raw == "default":
        return []
    if not re.fullmatch(r"[1-9][0-9]{0,3}(?:,[1-9][0-9]{0,3})*", raw):
        raise argparse.ArgumentTypeError("按先后顺序填写每段分钟数，如 60,20,20,20，或用 default 清除")
    return [int(n) for n in raw.split(",")]


def read_operation(path):
    with path.open("rb") as stream:
        data = stream.read(8193)
    if len(data) > 8192:
        raise ValueError("单条地图反馈或能力档案不能超过 8 KiB")
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_fields, parse_constant=reject_constant)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--weekly", type=float, help="每周小时数")
    parser.add_argument("--budgets", type=parse_budgets, help="本周起的实际可用时数，如 2,0,6，default 恢复常规预算")
    limit = parser.add_mutually_exclusive_group()
    limit.add_argument("--deadline-weeks", type=int, help="从本周起还剩几个学习周，0 表示期限已到")
    limit.add_argument("--clear-deadline", action="store_true", help="取消本期截止周数")
    parser.add_argument("--advance-weeks", type=int, default=0, help="经过的周数，推进预算与期限并清空本周勾选")
    parser.add_argument("--replan", help="顺序列出本期阶段，如 C20,C21=3,C51=?，移出的阶段保留在归档")
    parser.add_argument("--stage", help="本次更新的阶段 ID")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--completed", type=int, help="从该阶段开头连续完成的单元数")
    group.add_argument("--done-units", type=parse_units, help="补记已完成单元序号，从 1 开始，如 1,3")
    parser.add_argument("--units", type=int, help="为原先篇幅未知的阶段补录单元总数")
    parser.add_argument("--hours", type=float, help="已完成单元的累计实际小时数，非本次增量")
    parser.add_argument("--audit", action="store_true", help="只读检查路线，存在明确冲突时返回非零状态")
    parser.add_argument("--review", choices=learning.LEVELS, help="记录实践或复检结果")
    parser.add_argument("--note", help="本次复检依据，一行文字，不要包含敏感信息")
    parser.add_argument("--passed", action="store_true", help="明确已达到完成标志")
    parser.add_argument("--expect-sha256", help="仅当原文件仍与上次读取的 sourceSha256 一致时继续")
    parser.add_argument("--draft", type=Path, help="同时更新正文，传入保留原进度块的完整 Markdown 草稿")
    parser.add_argument("--session-minutes", type=int, help="每次最多能连续学习的分钟数，1–1440")
    parser.add_argument("--slots", type=parse_slots, help="本周全部时段的分钟数，按先后排列，如 60,60，default 清除")
    ledger = parser.add_mutually_exclusive_group()
    ledger.add_argument("--spent-minutes", type=int, help="本次学习新增分钟数，保存需带预览版本号")
    ledger.add_argument("--close-slot", action="store_true", help="结束当前时段，剩余分钟不计入实耗")
    parser.add_argument("--import-profile", type=Path, help="预览跨计划能力证据，不改变单元进度")
    parser.add_argument("--feedback", type=Path, help="读取交互地图导出的单条反馈，先预览，确认后用 --save")
    export = parser.add_mutually_exclusive_group()
    export.add_argument("--export-profile", type=Path, help="导出不含原文的能力档案到新 JSON 文件")
    export.add_argument("--guide", type=Path, help="导出离线交互导航，可下载单条反馈")
    export.add_argument("--map", type=Path, help="将已保存的计划导出为新建的离线 HTML 地图，不修改计划")
    parser.add_argument("--save", action="store_true", help="备份并保存本次进度变更")
    args = parser.parse_args()
    try:
        target = args.guide or args.map or args.export_profile
        log_change = args.spent_minutes is not None or args.close_slot
        changes = (log_change or args.slots is not None or args.stage is not None or args.replan is not None or args.advance_weeks
                   or args.clear_deadline or args.budgets is not None or args.deadline_weeks is not None
                   or args.weekly is not None or args.session_minutes is not None or args.passed
                   or any(x is not None for x in (args.completed, args.done_units, args.units,
                                                  args.hours, args.review, args.note)))
        if args.audit and (args.save or target):
            raise ValueError("--audit 是只读检查，不能与 --save 或导出同用")
        if target and (args.save or args.draft or args.feedback or args.import_profile or changes):
            raise ValueError("导出读取已保存的计划，请与其他变更分开执行")
        if args.import_profile and (args.feedback or changes or args.draft):
            raise ValueError("请单独预览能力档案，不要与路线、进度或正文变更混用")
        if log_change and args.save and not args.expect_sha256:
            raise ValueError("记录新增时间或结束时段前请预览，保存需提供 --expect-sha256 防止重复扣时")
        if args.feedback and changes:
            raise ValueError("请先单独核对本次地图反馈，不要同时修改其他进度")
        original = args.plan.read_bytes()
        revision = hashlib.sha256(original).hexdigest()
        if args.expect_sha256 is not None and args.expect_sha256 != revision:
            raise ValueError("文件版本有变化，请重新读取并核对进度")
        text = original.decode("utf-8")
        plan = read_plan(text)
        if args.replan is not None and args.stage is not None:
            raise ValueError("请先单独记录本次进度，再按最新状态调整路线")
        base = reroute(plan, args.replan) if args.replan is not None else plan
        new = revised(base, weekly=args.weekly, stage=args.stage, completed=args.completed,
                      done_units=args.done_units, units=args.units, hours=args.hours, passed=args.passed,
                      review=args.review, note=args.note)
        if args.session_minutes is not None:
            new["sessionMinutes"] = args.session_minutes
        if args.feedback:
            feedback = read_operation(args.feedback)
            new = apply_feedback(plan, feedback, revision)
        if args.import_profile:
            profile = read_operation(args.import_profile)
            new = portfolio.apply_profile(plan, profile)
        set_calendar(new, args.budgets, args.deadline_weeks, args.clear_deadline, args.advance_weeks)
        if args.slots is not None:
            timebox.set_slots(new, args.slots)
        if log_change:
            timebox.record(new, args.spent_minutes, close=args.close_slot)
        draft = check_draft(args.draft, args.expect_sha256, plan, new) if args.draft else text
        if args.save and (base != plan or args.advance_weeks):
            if not body_lines(draft) or body_lines(draft) == body_lines(text):
                raise ValueError("换路线或换周保存时请用 --draft 提交同步更新的完整正文，保留历史和旧任务")
        result = estimate(new)
        if args.replan is not None:
            result["routeChange"] = route_diff(plan, new)
        result["sourceSha256"] = revision
        result["saved"] = False
        if args.feedback:
            result["feedbackAction"] = feedback["action"]
        if args.import_profile:
            result["profileChanges"] = portfolio.preview(plan, profile)
        if args.export_profile:
            if target.suffix.lower() != ".json":
                raise ValueError("能力档案请选择新的 JSON 文件名")
            check_route(result)
            profile = portfolio.export_profile(plan)
            write_new(target, json.dumps(profile, ensure_ascii=False, indent=2).encode("utf-8"), "能力档案")
            result["profile"] = str(target)
        elif target:
            export_map(target, plan, result, revision if args.guide else None)
            result["guide" if args.guide else "map"] = str(target)
        if args.save:
            check_route(result)
        if args.save and (new != plan or draft != text):
            updated = render(draft, new)
            if updated != text:
                result["backup"] = save(args.plan, original, updated)
                result["saved"] = True
                result["savedSha256"] = hashlib.sha256(updated.encode("utf-8")).hexdigest()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.audit and not result["routeValid"]:
            parser.exit(1)
    except (OSError, ValueError, OverflowError, KeyError, RecursionError) as exc:
        parser.exit(1, f"无法处理计划：{exc}\n")


if __name__ == "__main__":
    main()
