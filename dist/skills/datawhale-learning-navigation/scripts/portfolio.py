"""Opt-in exchange of capability codes. No plan identifiers, prose or progress."""
from copy import deepcopy

from audit import PREREQS, _skills, validate_audit
from learning import LEVELS, SUCCESS, validate_learning


SCHEMA = "l01-profile-v1"


def _blocked(stage):
    """Short practice or time updates cannot clear an unresolved obstacle."""
    if stage.get("passed"):
        return False
    for event in stage.get("feedbackHistory", []):
        if event["action"] != "blocked":
            continue
        unit = event["unit"]
        if unit is None or (unit > stage["completedUnits"] and unit not in stage.get("extraCompletedUnits", [])):
            return True
    return False


def _local(plan):
    """Use the same active capability mapping as the route audit."""
    validate_audit(plan)
    records = {code: "self" for code in plan.get("evidence", {})}
    gaps = set()
    for stage in plan["stages"]:
        validate_learning(stage)
        codes = _skills(stage)
        level = stage.get("review")
        if level in SUCCESS:
            units = stage.get("units")
            if (stage.get("passed") is not True or type(units) is not int or units < 1
                    or type(stage.get("completedUnits")) is not int or stage["completedUnits"] != units
                    or stage.get("extraCompletedUnits")):
                raise ValueError("跨计划复用需要完成全部单元并有独立验收记录")
            for code in codes:
                if records.get(code) != "transferred":
                    records[code] = level
        elif level or _blocked(stage):
            gaps.update(codes)
    return records, gaps


def export_profile(plan):
    """A confirmed gap takes precedence over older or parallel achievements."""
    records, gaps = _local(plan)
    return dict(schema=SCHEMA, skills={code: records[code] for code in sorted(records.keys() - gaps)})


def preview(plan, data):
    """Partition every incoming skill without exposing local evidence."""
    if (not isinstance(data, dict) or set(data) != {"schema", "skills"}
            or data["schema"] != SCHEMA or not isinstance(data["skills"], dict)
            or any(code not in PREREQS or level not in SUCCESS + ("self",)
                   for code, level in data["skills"].items())):
        raise ValueError("能力档案仅接受已知能力编号及 verified、transferred、self 三种记录")
    records, gaps = _local(plan)
    existing = set(records) | {code for s in plan["stages"] if s.get("passed") for code in _skills(s)}
    result = dict(added=[], selfReported=[], retained=[], conflicts=[])
    for code, level in sorted(data["skills"].items()):
        if code in gaps:
            result["conflicts"].append(code)
        elif code in existing:
            result["retained"].append(code)
        elif level == "self":
            result["selfReported"].append(code)
        else:
            result["added"].append(code)
    return result


def apply_profile(plan, data):
    """Add prerequisite references only. Never award progress in the destination."""
    changes = preview(plan, data)
    updated = deepcopy(plan)
    for code in changes["added"]:
        level = LEVELS[data["skills"][code]]
        updated.setdefault("evidence", {})[code] = f"旧计划复检记录为{level}，仅供核对前置，当前任务需另行验收。"
    return updated
