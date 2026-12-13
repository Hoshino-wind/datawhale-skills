"""Current-week time accounting. Estimates never spend time or grant credit."""
from fractions import Fraction


def valid_minutes(n):
    return type(n) is int and 1 <= n <= 1440


def check_slots(slots):
    if (not isinstance(slots, list) or len(slots) > 168
            or not all(map(valid_minutes, slots)) or sum(slots) > 7 * 1440):
        raise ValueError("本周最多 168 段，每段填 1–1440 整分钟，合计不超过一周")


def validate(plan):
    check_slots(plan.get("weekSlots", []))
    week = plan.get("weekIndex", 0)
    log = plan.get("timeLog", [])
    if type(week) is not int or not 0 <= week < 2**53 or not isinstance(log, list):
        raise ValueError("周次或学习用时记录无效")
    previous = 0
    for item in log:
        if (not isinstance(item, dict) or set(item) != {"week", "minutes", "kind"}
                or type(item["week"]) is not int or not previous <= item["week"] <= week
                or not valid_minutes(item["minutes"]) or item["kind"] not in ("study", "closed")):
            raise ValueError("学习用时记录应按周排列，区分实际学习与放弃的时段")
        previous = item["week"]


def budget(plan):
    if not plan["weeklyHours"]:
        return 0
    return int(60 * Fraction(str((plan.get("weeklyBudgets") or [plan["weeklyHours"]])[0])))


def set_slots(plan, slots):
    check_slots(slots)
    if sum(slots) > budget(plan):
        raise ValueError("时段总和超出本周预算，请核对例外周和常规时间")
    if slots:
        plan["weekSlots"] = slots.copy()
    else:
        plan.pop("weekSlots", None)


def current(plan):
    """Slots describe the whole week. Consume from the front, cap from the back."""
    total = budget(plan)
    planned = plan.get("weekSlots", [])
    week = plan.get("weekIndex", 0)
    used = {"study": 0, "closed": 0}
    for entry in plan.get("timeLog", []):
        if entry["week"] == week:
            used[entry["kind"]] += entry["minutes"]
    offset = sum(used.values())
    remaining = max(0, min(total, sum(planned) if planned else total) - offset)
    slots = []
    left = remaining
    for length in planned:
        if not left:
            break
        take = min(left, length - offset)
        offset = max(0, offset - length)
        if take > 0:
            slots.append(take)
            left -= take
    return dict(budgetMinutes=total, spentMinutes=used["study"], closedMinutes=used["closed"],
                remainingMinutes=remaining, slots=slots, plannedSlots=planned.copy())


def record(plan, minutes=None, close=False):
    if close:
        slots = current(plan)["slots"]
        if not slots:
            raise ValueError("当前没有可结束的学习时段")
        minutes = slots[0]
    if not valid_minutes(minutes):
        raise ValueError("本次实际用时应为 1–1440 整分钟")
    plan.setdefault("timeLog", []).append(dict(week=plan.get("weekIndex", 0), minutes=minutes,
                                               kind="closed" if close else "study"))


def advance(plan, weeks):
    plan.pop("weekSlots", None)
    if "timeLog" in plan or "weekIndex" in plan:
        plan["weekIndex"] = plan.get("weekIndex", 0) + weeks


def unfinished(stage):
    extra = set(stage.get("extraCompletedUnits", []))
    for i, topic in enumerate(stage.get("topics", []), 1):
        if i > stage["completedUnits"] and i not in extra:
            yield i, topic


def workload(stage, work):
    """A known uninterrupted operation is a floor inside, never on top of, the estimate."""
    if work is None or not stage.get("topics") or not any(t.get("requiresMinutes") for t in stage["topics"]):
        return work
    floors = [Fraction(t.get("requiresMinutes", 0), 60) for _, t in unfinished(stage)]
    if not floors:
        return work
    return tuple(sum(max(h / len(floors), minimum) for minimum in floors) for h in work)


def packing_guard(plan, report, estimates):
    """Reserve ordered blocks in actual windows. Never pool fragments for a hard operation.

    Flexible work can consume residual minutes. A missing window for a later
    operation holds the forecast, without preventing earlier feasible work.
    For a single operation legacy sessionMinutes remains a usable estimate.
    """
    timing = report["time"]
    if report["paused"]:
        return None
    stages = plan["stages"]
    count = sum(bool(t.get("requiresMinutes")) for s in stages for _, t in unfinished(s))
    if not count:
        return None
    slots = timing["slots"].copy()
    explicit = timing["plannedSlots"]
    cap = plan.get("sessionMinutes")
    if not explicit and cap:
        slots = [timing["remainingMinutes"]]
    pos = 0
    discarded = 0
    reserved = []
    timing["reservations"] = reserved

    def spend(amount):
        nonlocal pos
        while amount > 0 and pos < len(slots):
            delta = min(slots[pos], amount)
            slots[pos] -= delta
            amount -= delta
            if slots[pos] == 0:
                pos += 1

    for stage, work in zip(stages, estimates):
        topics = list(unfinished(stage))
        if not topics:
            if work:
                spend(work[1] * 60)
            continue
        rate = work[1] * 60 / len(topics) if work else 0
        for i, topic in topics:
            need = topic.get("requiresMinutes", 0)
            if not need:
                spend(rate)
                continue
            while pos < len(slots) and slots[pos] < need:
                discarded += slots[pos]
                pos += 1
            if not explicit and (cap is None or cap < need):
                why = "当前连续时段尚未确认" if cap is None else f"单次只有 {cap} 分钟"
            elif not explicit and count > 1 and reserved:
                why = f"共有 {count} 项连续操作，需逐段确认可用时间，不能重复使用最长时段"
            elif pos == len(slots):
                why = "按顺序为前面的任务留足时间后，本周没有合适的时段，请另排完整时段"
            else:
                reserved.append(dict(stage=stage["id"], unit=i, minutes=need,
                                     slot=pos + 1 if explicit else None))
                # The fixed operation is part of the per-unit workload.
                spend(max(rate, need))
                continue
            return dict(stage=stage["id"], unit=i, requiresMinutes=need, reason=f'「{topic["name"]}」要求连续 {need} 分钟，{why}。')
    known = sum(workload(s, hours)[1] * 60 for s, hours in zip(stages, estimates) if hours)
    if discarded and known > timing["remainingMinutes"] - discarded:
        last = reserved[-1]
        return dict(stage=last["stage"], unit=last["unit"], blocksCurrent=False,
                    reason="连续操作前的碎片时间无法留给后续任务，请核对后续时段与结束周。")
    return None
