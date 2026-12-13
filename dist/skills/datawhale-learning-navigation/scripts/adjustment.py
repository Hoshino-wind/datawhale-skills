"""Preview trade-offs without changing the route, evidence or weekly limits."""
import math

from audit import audit
from navigation import stage_title
from roadmap import duration_text


def span(bounds):
    lo, hi = bounds
    return str(lo) if lo == hi else f"{lo}–{hi}"


def deferrable(plan, report):
    """Only explicitly optional work. Preserve dependencies, common work and checks."""
    keep = plan["stages"].copy()
    deferred = []
    baseline = {(e["stage"], e["code"], e.get("requires")) for e in report["audit"]}
    for stage, row in reversed(list(zip(plan["stages"], report["stages"]))):
        if (not stage.get("optional") or len(stage.get("targets", [])) > 1 or len(keep) == 1
                or row["status"] not in ("进行中", "未开始") or not row["remainingHours"]):
            continue
        rest = [s for s in keep if s != stage]
        if "paceKey" in stage and (stage.get("sample") or stage.get("actualHours")) and any(
                s.get("paceKey") == stage["paceKey"] and s.get("kind", "study") == stage.get("kind", "study")
                for s in rest):
            continue
        if any((e["stage"], e["code"], e.get("requires")) not in baseline
               for e in audit(dict(plan, stages=rest))):
            continue
        keep = rest
        deferred.append((stage_title(stage), row["remainingHours"]))
    return deferred


def suggest(plan, report, extra_hours):
    reasons, options = [], []
    response = dict(reasons=reasons, options=options)
    nav = report["navigation"]
    if report["paused"] or not report["routeValid"] or not report["nextStep"]:
        return response
    deadline = report["deadline"]
    hours = report["knownHours"]
    gap = deadline and deadline["shortfallHours"]
    guard = report["timingGuard"]
    attempts = nav.get("recovery", {}).get("attempts", 0)
    if gap and gap[1] > 0:
        reasons.append(f'剩 {deadline["weeks"]} 周，可用 {duration_text(deadline["availableHours"])}。'
                       f'已知任务还需 {duration_text(hours)}，缺口 {duration_text(gap)}。')
    if guard:
        reasons.append(guard["reason"])
    if attempts >= 2:
        reasons.append(f"这一步已有 {attempts} 次遇阻记录。先按新的补练方案复测，再核对工期。")
    if not reasons:
        return response
    if report["unknown"] or report["pending"]:
        reasons.append("待估任务、补练或验收时间另计，完成日期待核对。")
    if not deadline:
        return response

    weeks = report["knownWeeks"]
    if weeks and hours and hours[1]:
        detail = f"仅按已知工时估算还需 {span(weeks)} 周。"
        extra = max(0, weeks[1] - deadline["weeks"])
        if extra:
            detail += f"按上限比原期限多 {extra} 周。"
    else:
        detail = "先试做一项并记录用时，再估算延长几周。"
    if guard and guard.get("requiresMinutes"):
        detail += f'先把排不下的连续 {guard["requiresMinutes"]} 分钟留到下一可用周，具体日期待确认。'
    elif guard:
        detail += "还需确认路线条件和完整时段，暂不承诺日期。"
    options.append(dict(name="保留范围，调整期限", detail=detail))

    optional = deferrable(plan, report)
    if optional:
        names = "、".join(name for name, _ in optional)
        savings = [round(sum(pair[i] for _, pair in optional), 6) for i in range(2)]
        detail = f"可推迟选修「{names}」，释放 {duration_text(savings)}。"
        if gap and gap[1] > savings[1]:
            detail += f"按工时上限仍差 {duration_text(round(gap[1] - savings[1], 6))}。"
    else:
        detail = "没有可直接推迟的独立选修。先确认能否缩小演示范围，保留必要前置和核心验收。"
    if not deadline["weeks"]:
        detail = "原期限已到，先确认新的交付时间。" + detail
    options.append(dict(name="保留期限，缩小范围", detail=detail))

    if not deadline["weeks"]:
        detail = "原期限已到，不能通过增加本周投入追回已过的时间。"
    elif gap and gap[1]:
        amount = extra_hours * 60
        zero = sum(n == 0 for n in plan.get("weeklyBudgets", [])[:deadline["weeks"]])
        if (not report["time"]["remainingMinutes"] and
                (plan.get("weeklyBudgets") or [plan["weeklyHours"]])[0] != 0):
            zero += 1
        free = deadline["weeks"] - zero
        detail = f"按上限还需增加 {math.ceil(amount)} 分钟。"
        if free:
            detail += f"剩余 {free} 个可用周，均摊每周约加 {math.ceil(amount / free)} 分钟。先确认能否增加。"
        else:
            detail += "期限内没有可用周，需先确认能否另腾出时间。"
        if hours[1] > deadline["weeks"] * 168:
            detail = "即使每周投入 168 小时也覆盖不了已知工时上限，需调整期限或范围。"
    elif guard and guard.get("requiresMinutes"):
        detail = "先调整空闲时段的分布，保留原验收。"
    elif guard:
        detail = "先核对任务顺序和路线条件，再试排。"
    else:
        detail = "先给补练与复检预留时间，取得实际用时后再核算新增投入。"
    if guard and guard.get("requiresMinutes"):
        stage = next(s for s in plan["stages"] if s["id"] == guard["stage"])
        name = stage["topics"][guard["unit"] - 1]["name"]
        detail += f'为「{name}」单独留出连续 {guard["requiresMinutes"]} 分钟，不能拼接零散时间。'
    options.append(dict(name="保留目标和期限，调整投入", detail=detail))
    return response
