"""Check an active route without editing it. No I/O or dependency on plan.py."""
import re
from urllib.parse import urlsplit


# Direct prerequisites from capability-map.md. Do not recursively assign an
# entire course to someone who has already demonstrated the relevant skill.
PREREQS = {
    "C01": (), "C02": (), "C03": ("C01",), "C04": (), "C05": (),
    "C10": ("C01",), "C11": ("C10",), "C12": ("C01",), "C13": ("C01",),
    "C20": ("C01",), "C21": ("C20",), "C22": ("C21",), "C23": (), "C24": (),
    "C30": ("C20",), "C31": ("C30",), "C32": ("C31",), "C33": ("C31",),
    "C34": ("C31", "C13"), "C35": ("C31",),
    "C40": ("C11", "C12"), "C41": ("C40",), "C42": (), "C43": ("C42",),
    "C44": ("C01", "C11", "C12"),
    "C50": (), "C51": ("C50",), "C52": (),
    "C60": ("C03", "C10"), "C61": (),
    "C62": ("C03",), "C63": (),
    "C70": ("C01",), "C71": ("C01", "C03"),
}
# A broad goal alone cannot determine these optional requirements. A plan can
# select the prerequisites that apply by listing them in the stage's requires.
CONDITIONAL = {
    "C60": (("C11", "C12"), "做深度推荐模型才需核对深度学习和 PyTorch。"),
    "C61": (("C11", "C12"), "训练视觉模型需核对深度学习和 PyTorch。只运行现有示例时先查环境。"),
    "C63": (("C04", "C03"), "完整方向需核对 SQL、数据处理和 Java。单项实验只查所需语言和环境。"),
}
CHOICES = {
    "C24": {"self-llm": ("C23", "C02"), "happy-llm": ("C12",)},
    "C42": {"happy-llm": ("C41",), "llms-from-scratch-cn": ("C01",)},
}
IDENTIFIER = re.compile(r"[a-zA-Z0-9_+.-]+")


def _text(value):
    return isinstance(value, str) and value.strip() and not re.search(r"[\x00-\x1f\x7f]", value)


def validate_audit(plan):
    """Validate the optional audit fields, including those in archived stages."""
    if not isinstance(plan, dict):
        raise ValueError("学习计划应为对象")
    evidence = plan.get("evidence", {})
    if not isinstance(evidence, dict) or any(
            key not in PREREQS or not _text(value) for key, value in evidence.items()):
        raise ValueError("evidence 应使用能力地图编号和非空单行实践证据")
    active, archived = plan.get("stages"), plan.get("archivedStages", [])
    if not isinstance(active, list) or not active or not isinstance(archived, list):
        raise ValueError("需要本期阶段列表，归档阶段也应为列表")
    seen = set()
    for s in active + archived:
        key = s.get("id") if isinstance(s, dict) else None
        if not isinstance(key, str) or not IDENTIFIER.fullmatch(key) or key in seen:
            raise ValueError("阶段 ID 必须有效且唯一")
        seen.add(key)
        for name in ("skills", "requires"):
            values = s.get(name, [])
            if (not isinstance(values, list) or
                    any(not isinstance(v, str) or not IDENTIFIER.fullmatch(v) for v in values)
                    or len(set(values)) != len(values)):
                raise ValueError(f"{key} 的 {name} 应为无重复的编号列表")
        if any(v not in PREREQS for v in s.get("skills", [])):
            raise ValueError(f"{key} 的 skills 必须取自能力地图")
        if "resource" in s and not _text(s["resource"]):
            raise ValueError(f"{key} 的 resource 应为非空链接")
        if "unitLabels" in s and (not isinstance(s["unitLabels"], list)
                                 or not all(map(_text, s["unitLabels"]))):
            raise ValueError(f"{key} 的 unitLabels 应为非空单元名称列表")
        if "unitKeys" in s:
            keys = s["unitKeys"]
            if (not isinstance(keys, list) or not keys or type(s.get("units")) is not int
                    or len(keys) != s["units"]
                    or any(not _text(v) or v != v.strip() for v in keys)):
                raise ValueError(f"{key} 的 unitKeys 需按已核实的总数逐一填写，不能留空或带首尾空白")


def _skills(stage):
    if "skills" in stage:
        return stage["skills"]
    # C31-graph and C11+C12 have a defined meaning. Do not infer from an
    # arbitrary title or a custom ID that merely contains a capability code.
    return [code for code in re.findall(r"(?:^|\+)(C\d\d)(?=$|[+._-])", stage["id"])
            if code in PREREQS]


def _finding(code, key, message, severity="warning", **details):
    return dict(code=code, severity=severity, stage=key, message=message, **details)


def _resource_parts(stage):
    # A link in a query string or a similarly named repository is not a
    # selection of that textbook. Support both repository and Pages URLs.
    url = urlsplit(stage.get("resource", "").lower())
    return set((url.hostname or "").split(".") + url.path.split("/"))


def _duplicates(stages):
    # A lesson can have multiple legitimate tasks. Only an identical task
    # key is conclusive. The resource/label fallback is strictly advisory.
    tasks, labels = {}, {}
    for s in stages:
        key = s["id"]
        keys = s.get("unitKeys")
        for i, unit in enumerate(keys or (), 1):
            prev, num = tasks.setdefault(unit, (key, i))
            if (prev, num) != (key, i):
                yield _finding("duplicate_unit", key,
                               f"{key} 单元 {i} 与 {prev} 单元 {num} 使用相同任务标识。"
                               "同一任务只计一次，不同练习请分别命名。", "error",
                               unit=i, otherStage=prev, otherUnit=num)
        if not s.get("resource") or not s.get("unitLabels"):
            continue
        url = urlsplit(s["resource"])
        source = (url.scheme, url.netloc.lower(), url.path.rstrip("/"), url.query, url.fragment)
        for i, label in enumerate(s["unitLabels"], 1):
            ident = source, "".join(label.split()).casefold()
            # Keep one candidate per other stage. With keys on both sides,
            # task identities already tell us whether the work is distinct.
            candidates = labels.setdefault(ident, {})
            for prev, (num, keyed) in candidates.items():
                if prev != key and not (keys and keyed):
                    yield _finding("possible_overlap", key,
                                   f"{key} 单元 {i} 与 {prev} 单元 {num} 指向相同教材和单元。"
                                   "核实是否重复计时，若产出不同请分别标记任务。",
                                   unit=i, otherStage=prev, otherUnit=num)
                    break
            candidates.setdefault(key, (i, bool(keys)))


def _cycles(graph):
    """Report one closed path for each back edge, without reordering tasks."""
    visited, path = set(), []

    def visit(key):
        if key in path:
            loop = path[path.index(key):] + [key]
            yield _finding("dependency_cycle", key, "前置关系成环，请核对 " + " → ".join(loop),
                           "error", path=loop)
        elif key not in visited:
            path.append(key)
            for dep in graph[key]:
                yield from visit(dep)
            path.pop()
            visited.add(key)

    for key in graph:
        yield from visit(key)


def _dependencies(plan):
    stages = plan["stages"]
    skills = {s["id"]: _skills(s) for s in stages}
    position = {s["id"]: i for i, s in enumerate(stages)}
    graph = {s["id"]: [] for s in stages}
    ready = set(plan.get("evidence", {}))
    passed = set()
    reviewed = set()
    for s in stages:
        key = s["id"]
        if s.get("review") == "needs-practice":
            reviewed.update(skills[key])
            yield _finding("review_required", key, f"{key} 上次复检未通过。保留历史，补练原卡点并换一组输入复测。")
        elif s.get("passed"):
            ready.update(skills[key])
            passed.add(key)
    ready -= reviewed

    for i, s in enumerate(stages):
        key = s["id"]
        if key in passed:
            continue
        required = dict.fromkeys(s.get("requires", []), True)
        resource = _resource_parts(s)
        available = ready.union(skills[key])
        for earlier in stages[:i]:
            available.update(skills[earlier["id"]])
        for skill in skills[key]:
            deps = PREREQS[skill]
            if skill in CONDITIONAL:
                optional, hint = CONDITIONAL[skill]
                if not all(dep in available or dep in required for dep in optional):
                    yield _finding("conditional_prerequisite", key, f"{key} {hint}")
            if skill in CHOICES:
                options = CHOICES[skill]
                selected = next((group for repo, group in options.items() if repo in resource), None)
                if selected:
                    deps = selected
                elif not any(available.issuperset(group) for group in options.values()):
                    alternatives = " 或 ".join(" + ".join(group) for group in options.values())
                    yield _finding("missing_prerequisite", key,
                                   f"{key} 请按教材核实 {alternatives}，只需满足所选路线。")
            for dep in deps:
                if dep not in skills[key]:
                    required.setdefault(dep, False)
        if "all-in-rag" in resource and any(c in ("C21", "C22") for c in skills[key]):
            tools = plan.get("evidence", {}).get("C02", "").lower() if "C02" in ready else ""
            if "linux" not in tools or "docker" not in tools:
                yield _finding("check_environment", key, f"{key} 先分别核对 Linux 命令行与 Docker 操作，只补缺项。")

        for dep, explicit in required.items():
            if dep != key and (dep in ready or (explicit and dep in passed)):
                continue
            provider = next((k for k, codes in skills.items()
                             if k != key and ((explicit and k == dep) or dep in codes)), None)
            if explicit and dep == key:
                provider = key
            if provider is None:
                if explicit:
                    yield _finding("missing_dependency", key,
                                   f"{key} 明确要求 {dep}，请补上对应阶段或提供已掌握的证据。",
                                   "error", requires=dep)
                else:
                    hint = "已能做出本地原型可跳过" if dep == "C50" else "已掌握请补充证据，未掌握先补练"
                    yield _finding("missing_prerequisite", key,
                                   f"{key} 未见 {dep} 的前置记录。{hint}。", requires=dep)
                continue
            graph[key].append(provider)
            if position[provider] > i:
                yield _finding("dependency_order", key,
                               f"{key} 依赖后面的 {provider}。请先完成 {provider} 或核实已有能力。",
                               "error", requires=dep, otherStage=provider)
    yield from _cycles(graph)


def audit(plan):
    """Return actionable findings for the current route only, never mutate it."""
    validate_audit(plan)
    return list(_dependencies(plan)) + list(_duplicates(plan["stages"]))
