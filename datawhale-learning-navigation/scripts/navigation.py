"""Build a single actionable next step from a validated plan, without storing a second cursor."""
import datetime
import re
import recovery
import timebox

from roadmap import NAMES

PUBLIC = ("startingPoint", "success", "routes")
TOPIC = ("name", "why", "action", "check", "rescue", "resume")
SHORT = ("shortAction", "shortCheck", "shortMinutes")
SCHEMA = "l01-feedback-v1"


def line(value):
    return (isinstance(value, str) and value.strip() and not
            re.search(r"[\x00-\x1f\x7f\u0085\u2028\u2029\ud800-\udfff]", value))


def minutes(value):
    return type(value) is int and 1 <= value <= 1440


def validate(plan):
    for key in ("startingPoint", "success"):
        if key in plan and not line(plan[key]):
            raise ValueError("起点和终点验收应为非空单行文字")
    if "sessionMinutes" in plan and not minutes(plan["sessionMinutes"]):
        raise ValueError("单次可用时间应为 1–1440 分钟的整数")
    timebox.validate(plan)
    routes = plan.get("routes", [])
    if not isinstance(routes, list):
        raise ValueError("路线选项应为列表，已排路线放在第一项")
    names = set()
    for route in routes:
        if (not isinstance(route, dict) or not all(line(route.get(k)) for k in ("name", "reason", "switchWhen"))
                or any(k in route and not line(route[k]) for k in ("blockedBy", "confirm"))
                or "requiresMinutes" in route and not minutes(route["requiresMinutes"])
                or route["name"].strip() in names):
            raise ValueError("路线需有唯一名称、适用原因、改选条件。连续时段要求填 1–1440 分钟")
        names.add(route["name"].strip())
    for stage in plan["stages"] + plan.get("archivedStages", []):
        key = stage["id"]
        if type(stage.get("optional", False)) is not bool:
            raise ValueError(f"{key} 的 optional 必须为布尔值")
        for name in ("why", "rescue", "resume"):
            if name in stage and not line(stage[name]):
                raise ValueError(f"{key} 的 {name} 应为非空单行文字")
        if "topics" in stage:
            topics = stage["topics"]
            if not isinstance(topics, list) or not topics or stage["units"] != len(topics):
                raise ValueError(f"{key} 知识点需和已核实的单元逐项对应")
            for topic in topics:
                if (not isinstance(topic, dict) or not all(line(topic.get(k)) for k in TOPIC)
                        or not minutes(topic.get("minutes"))):
                    raise ValueError(f"{key} 知识点缺少名称、用途、操作、验收、补练、回归条件或试做分钟数")
                if "requiresMinutes" in topic and (not minutes(topic["requiresMinutes"])
                                                      or topic["requiresMinutes"] > topic["minutes"]):
                    raise ValueError(f"{key} 连续时长要求须为正整数，并包含在试做预算中")
                if any(k in topic for k in SHORT) and not (
                    line(topic.get("shortAction")) and line(topic.get("shortCheck"))
                    and minutes(topic.get("shortMinutes")) and topic["shortMinutes"] < topic["minutes"]
                ):
                    raise ValueError(f"{key} 短练习需填写动作、验收和更短的试做时长")
        history = stage.get("feedbackHistory", [])
        if not isinstance(history, list):
            raise ValueError(f"{key} 反馈历史应为列表")
        for entry in history:
            if (not isinstance(entry, dict) or entry.get("action") not in ("mastered", "blocked", "prepared", "progress")
                    or not (line(entry.get("note")) or (entry["action"] == "progress" and entry.get("note") == ""))
                    or len(entry["note"]) > 240 or not line(entry.get("date"))):
                raise ValueError(f"{key} 反馈记录无效")
            datetime.date.fromisoformat(entry["date"])
            unit = entry.get("unit")
            if "unit" not in entry or (unit is not None and (type(unit) is not int or unit < 1)):
                raise ValueError(f"{key} 反馈中的单元无效")

    recovery.validate(plan)


def choose(plan):
    """The first entry is the scheduled path. Changing feasibility never rewrites that path."""
    routes = plan.get("routes", [])
    available = max(timebox.current(plan)["slots"], default=plan.get("sessionMinutes"))
    choices = []
    for path in routes:
        required = path.get("requiresMinutes", 0)
        reason, status = path["reason"], "备选"
        if path.get("blockedBy"):
            status, reason = "受限", path["blockedBy"]
        elif required and available is not None and required > available:
            status, reason = "受限", f"需要连续 {required} 分钟，目前单次只有 {available} 分钟。"
        elif path.get("confirm") or (required and available is None):
            status = "待确认"
            reason = path.get("confirm") or f"先确认能否留出连续 {required} 分钟。"
        choices.append(dict(name=path["name"], reason=reason, status=status))
    if not choices:
        return (dict(route="当前学习路线", reason="沿用原计划，从第一个未通过的环节接续。",
                     switchWhen="目标、可用工具或连续时间变化时重新比较。", options=[]), False)
    selected = next((i for i, c in enumerate(choices) if c["status"] == "备选"), None)
    if selected is None:
        return (dict(route="先核对学习条件", reason=choices[0]["reason"],
                     switchWhen="条件明确后再选可行路线，原计划保留。", options=choices), True)
    chosen = choices[selected]
    chosen["status"] = "推荐"
    reason = chosen["reason"]
    if selected:
        reason = f'{choices[0]["name"]}暂不能确定可行。{choices[0]["reason"]} 建议改选。{reason} 原进度尚未变更。'
    return (dict(route=chosen["name"], reason=reason, switchWhen=routes[selected]["switchWhen"],
                 options=choices), bool(selected))


def stage_title(s):
    return s.get("title") or " · ".join(NAMES.get(k, k) for k in s["id"].split("+"))


def topic_at(s, unit):
    topics = s.get("topics")
    labels = s.get("unitLabels", [])
    if unit and topics:
        return topics[unit-1]
    if unit and unit <= len(labels):
        return {"name": labels[unit-1]}
    return {"name": f"单元 {unit}" if unit else stage_title(s)}


def remaining_minutes(plan, report):
    timing = report["time"]
    if timing["slots"]:
        return timing["slots"][0]
    return min(plan.get("sessionMinutes", 1440), timing["remainingMinutes"])


def timing_guard(plan, report, estimates):
    if not report["routeValid"] or not report["nextStep"]:
        return None
    choice, constrained = choose(plan)
    if constrained:
        return dict(stage=report["nextStep"]["stage"], reason=choice["options"][0]["reason"])
    return timebox.packing_guard(plan, report, estimates)


def describe(plan, report):
    """Redact evidence and feedback. Only approved presentation fields go to the guide."""
    stages = plan["stages"]
    focus = remaining_minutes(plan, report)
    choice, reroute = choose(plan)
    step = report["nextStep"]
    passed = [stage_title(s) for s, r in zip(stages, report["stages"]) if r["status"] == "已达标"]
    goal = plan.get("goal") or stage_title(stages[-1])
    success = plan.get("success") or stages[-1].get("outcome") or "核对最终任务的输入、产出和独立验收标准。"
    base = dict(goal=goal, success=success, stage=None, unit=None, minutes=None, focusMinutes=focus,
                canMaster=False, canBlock=False, canPrepare=False, load="", **choice)
    if not step:
        base.update(route=plan["routes"][0]["name"] if plan.get("routes") else "本期路线",
                    options=[], reason="本期所有阶段已通过验收。", switchWhen="有新目标时再规划。")
        return dict(base, position=f"已通过全部 {len(stages)} 个阶段", mode="done", current="本期已达标",
                    action="保留作品、验收记录和可复用的样例。", check=success,
                    rescue="以后换新材料未通过时，只复检出错的步骤。", resume="保留历史，按新证据接续。")
    idx = next(i for i, s in enumerate(stages) if s["id"] == step["stage"])
    s, row = stages[idx], report["stages"][idx]
    unit = step["unit"]
    title = stage_title(s)
    topic = topic_at(s, unit)
    name = topic["name"]
    prerequisite = plan.get("startingPoint", "")
    if passed:
        prerequisite = "已通过「" + "」「".join(passed) + "」"
    position = f'{title} · 已完成 {row["doneUnits"]}/{s["units"] or "?"} 个单元'
    if prerequisite:
        position = prerequisite + " · " + position
    if unit and s.get("topics") and s["completedUnits"]:
        previous = topic_at(s, s["completedUnits"])["name"]
        position = f'已学「{previous}」 · 当前阶段 {row["doneUnits"]}/{s["units"]} 个单元'
    if row["status"] in ("待验收", "需补练"):
        position += " · " + row["status"]
    elif row["mastery"]:
        position += " · " + row["mastery"]
    base.update(stage=s["id"], unit=unit, position=position)
    if not report["routeValid"]:
        issue = next(f["message"] for f in report["audit"] if f["severity"] == "error")
        return dict(base, mode="blocked", current="先修正学习路线", action=issue, check="消除明确冲突后再排期。",
                    rescue="对照阶段顺序、前置和任务标识。", resume="再次核对路线。")
    target = s.get("outcome") or f"换一组输入独立完成「{title}」，核对实际结果并解释差异。"
    why = topic.get("why") or s.get("why")
    if why and not plan.get("routes"):
        base["reason"] = why
    rescue = topic.get("rescue") or s.get("rescue") or "缩到一组能手算的输入，对照预期与实际，找出第一处差异。"
    resume = topic.get("resume") or s.get("resume") or f"修正差异后，换一组输入重试「{name}」。"
    check = topic.get("check") or target
    mode, duration = "learn", topic.get("minutes", 25)
    action = topic.get("action") or f"从「{name}」开始，选一个最小例子，写下输入、预期和实际结果。"
    load = "按本次可用时段试做，完成后记录实际用时。"
    history = s.get("feedbackHistory") or []
    latest = next((e["action"] for e in reversed(history)
                   if e["unit"] == unit and e["action"] != "progress"), None)
    help_step = recovery.diagnose(s, unit)
    stuck, prepared = bool(help_step), latest == "prepared"
    if stuck:
        base["recovery"] = help_step
        rescue, resume = help_step["action"], help_step["resume"]
    if s["units"] is None:
        mode, duration = "scope", 10
        action = "对照教材目录列出实际要做的单元，先标明已经完成和仍需练习的部分。"
        check = "能确认剩余范围和第一项未完成任务，再重新估时。"
    elif stuck or row["status"] == "需补练":
        mode, duration = "practice", min(duration, 20)
        action = rescue
        load = "保留已完成记录。补练通过后再做原任务，补练时间另计。"
    elif not unit:
        mode, duration = "check", 20
        action = f"不看示例，用新输入独立完成「{title}」，保留可复核的结果。"
    elif row["remainingHours"] is None:
        load = "总工时待估。先试做一次，分开记录操作、等待和调试用时。"
    can_master = s["units"] is not None and (unit is not None or row["remainingUnits"] == 0)
    can_block = s["units"] is not None
    guard = report.get("timingGuard")
    locked = (guard and guard.get("unit") == unit and guard["stage"] == s["id"]
              and guard.get("blocksCurrent", True))
    minimum = topic.get("requiresMinutes", 0)
    if not locked and focus and focus < minimum:
        locked = True
        guard = dict(reason=f"当前时段放不下连续 {minimum} 分钟的操作。")
    if reroute:
        mode, duration, can_master, can_block = "blocked", 10, False, False
        action = "先核对约束，再决定是否换路。保留当前章节和已完成记录。"
        check = choice["options"][0]["reason"]
        rescue = "请把可用时段、设备或权限变化告诉学习导航，比较可复用的成果与新增任务。"
        resume = f"确认保留或更换路线后，重新核对「{name}」的起点。"
        load = "仅给选路建议，未将备选路线的任务或时长计入计划。"
    elif locked and unit is not None:
        mode, can_master = "blocked", False
        action = "先确认一个能容纳本次操作的连续时段，记录要用的输入、配置和结果位置。"
        check = "明确完整操作的开始时间和结束时间，未实际执行前不标记通过。"
        load = guard["reason"]
        duration = 10
        if not prepared and topic.get("shortMinutes", 1441) <= focus:
            base["canPrepare"] = True
            action, check, duration = topic["shortAction"], topic["shortCheck"], topic["shortMinutes"]
    if not focus:
        mode, duration, can_master, can_block = ("paused" if report["paused"] else "rest"), None, False, False
        action = f"保留「{name}」的位置。恢复后再核对可用时间。" if reroute else f"本周不排任务。恢复后从「{name}」接续。"
        load = "常规学习已暂停。" if report["paused"] else "本周没有可用的整分钟时段，后续预算保持不变。"
    elif focus < duration and (prepared or mode in ("check", "practice")) and not locked and not reroute:
        duration = focus
        load = "按现有时段分次尝试，保留中间结果。只有独立满足完整通过条件，才能确认已掌握。"
    elif focus < duration:
        base["canPrepare"] = mode == "learn" and bool(unit)
        if mode == "learn" and topic.get("shortMinutes", 1441) <= focus:
            duration = topic["shortMinutes"]
            action, check = topic["shortAction"], topic["shortCheck"]
            load = f'完整操作建议留出 {topic["minutes"]} 分钟。短练习只验证其中一步，暂不登记整个单元完成。'
        else:
            duration = min(10, focus)
            action = f"只记录「{name}」的一组输入和预期输出，标出下次从哪里开始。"
            check = "留下一条能在下次复用的样例和明确的恢复位置。"
            load = "连续时间不足，保留完整任务与原验收要求。"
        can_master = False
    if guard and guard["reason"] not in load and focus:
        load = guard["reason"] + load
    if locked and focus and len(report["time"]["slots"]) > 1 and not reroute:
        nxt = next((i for i, n in enumerate(report["time"]["slots"][1:], 2) if n >= minimum), None)
        if nxt:
            load += f"剩余第 {nxt} 段可以容纳完整操作。"
            if not base["canPrepare"]:
                action = "保留输入和配置，当前时段结束后再继续。"
    if prepared:
        position += " · 已完成准备"
        if mode == "learn":
            action = "沿用上次准备的样例。" + action
    if stuck:
        position += " · 已记录卡点"
    elif history and history[-1]["unit"] == unit and history[-1]["action"] == "progress":
        position += " · 已记录练习用时"
        if mode == "learn" and duration:
            action = "从上次保存的位置继续。" + action
    return dict(base, mode=mode, current=name, action=action, minutes=duration, check=check,
                rescue=rescue, resume=resume, load=load, canMaster=can_master, canBlock=can_block)


def check_feedback(obj, source, nav):
    if not isinstance(obj, dict) or obj.get("schema") != SCHEMA:
        raise ValueError("请提供从交互地图导出的反馈 JSON")
    if obj.get("sourceSha256") != source:
        raise ValueError("反馈对应的计划版本已变化，请从最新计划重新导出地图")
    if (obj.get("stage") != nav["stage"] or obj.get("unit") != nav["unit"]
            or type(obj.get("unit")) is not type(nav["unit"])):
        raise ValueError("反馈与当前阶段或单元不一致")
    fields = {"schema", "sourceSha256", "stage", "unit", "action", "note"}
    action, note = obj.get("action"), obj.get("note")
    if action == "time":
        fields.update(("weeklyHours", "sessionMinutes"))
        value = obj.get("weeklyHours")
        if type(value) not in (int, float) or not 0 <= value <= 168 or not minutes(obj.get("sessionMinutes")) or note != "":
            raise ValueError("调整时间需填写每周 0–168 小时和单次 1–1440 分钟")
        if "slots" in obj:
            timebox.check_slots(obj["slots"])
            fields.add("slots")
    elif action == "close-slot":
        if note != "":
            raise ValueError("结束时段无需附加说明")
    elif action == "progress":
        if not nav["stage"] or "spentMinutes" not in obj:
            raise ValueError("仅记录学习需要当前阶段和本次实际用时")
        if note != "" and (not line(note) or len(note) > 240 or note.strip() != note):
            raise ValueError("学习记录请使用不超过 240 字的单行文字")
    elif action in ("mastered", "blocked", "prepared"):
        permission = {"mastered": "canMaster", "blocked": "canBlock", "prepared": "canPrepare"}
        if not nav[permission[action]]:
            raise ValueError("当前步骤不允许此反馈，请先核实范围、时间或验收条件")
        if not line(note) or len(note) > 240 or note.strip() != note:
            raise ValueError("请用 1–240 字的单行文字记录证据或卡点")
    else:
        raise ValueError("不支持的反馈类型")
    if action in ("progress", "mastered", "blocked", "prepared") and "spentMinutes" in obj:
        if not minutes(obj["spentMinutes"]):
            raise ValueError("本次实际用时应为 1–1440 整分钟")
        fields.add("spentMinutes")
    if set(obj) != fields:
        raise ValueError("反馈字段缺失或有额外字段")
