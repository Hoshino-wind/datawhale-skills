"""Suggest one next exercise from a local blocker history. Never update progress."""
import datetime
import re
from typing import NamedTuple

from roadmap import safe_resource


def validate(plan):
    """Check a recorded alternative against the exact acceptance test, offline."""
    from navigation import line
    fields = {"name", "section", "resource", "checkedOn", "requires", "target"}
    for stage in plan["stages"] + plan.get("archivedStages", []):
        for item in [stage] + stage.get("topics", []):
            if "alternate" not in item:
                continue
            alt = item["alternate"]
            key = stage["id"]
            if (not isinstance(alt, dict) or set(alt) != fields
                    or not all(line(v) for v in alt.values()) or not safe_resource(alt["resource"])):
                raise ValueError(f"{key} 备选教材需有名称、小节、公开 HTTPS 地址、核对日期、前置条件与验收目标")
            if alt["target"] != item.get("outcome" if item is stage else "check"):
                raise ValueError(f"{key} 备选教材须对应原验收条件")
            if alt["resource"].rstrip("/") == stage.get("resource", "").rstrip("/"):
                raise ValueError(f"{key} 备选教材请提供与当前教材不同的入口")
            try:
                date = datetime.date.fromisoformat(alt["checkedOn"])
            except ValueError:
                raise ValueError(f"{key} 教材核对日期应为 YYYY-MM-DD") from None
            if date.isoformat() != alt["checkedOn"] or date > datetime.date.today():
                raise ValueError(f"{key} 教材核对日期请用实际核对当天的 YYYY-MM-DD")


class Exercise(NamedTuple):
    category: str
    signal: str
    first: str
    smaller: str
    prerequisite: str
    resume: str


# Prioritize specific observations over broad terms such as “检索” or “报错”.
# These are possible checks, never assertions about the learner's actual data.
MATERIAL = Exercise(
    "教材入口或版本",
    r"(?:教材|教程|资料|课程|链接|目录|章节|仓库|网页).{0,12}(?:失效|打不开|无法打开|无法访问|下架|过时|改版|对不上|404|找不到|不存在|不可用)"
    r"|(?:打不开|访问不了|换一?本|换个|换套|找不到|无法访问).{0,8}(?:教材|教程|章节|课程|链接|资料)",
    "先核对教材版本和目录，按要完成的操作找对应标题。找不到时，保留原题和预期结果，先核实可用入口。",
    "先离开教材示例，用已有材料写出一组输入和预期结果，只找能演示这一步的可用小节。",
    "核对样例的输入格式与可用工具，确认能在当前环境复现最小操作。",
    "换材料后能独立完成同一操作，再按原标准验收，不转移章数。")

EXERCISES = (
    MATERIAL,
    Exercise(
        "多表关联",
        r"(?:两张表|订单|表连接|关联|join|连接键).{0,14}(?:重复|多算|漏算|多了|少了|金额不对|对不上|匹配多次)",
        "固定一笔金额有差异的订单，核对关联前后的行数与每个键的匹配次数，先保留重复行。",
        "只留一笔订单和两行同键记录，手算匹配次数，再同关联结果逐行对照。",
        "回到单表，先确认每行表示什么、哪一列应当唯一，分别核对总笔数和金额。",
        "能解释多算或漏算的原因后，按约定口径核对原表与关联后总额。"),
    Exercise(
        "片段编号冲突",
        r"(?:编号|标识|片段\s*id|chunk[_ ]?id).{0,8}(?:重复|冲突|相同|一样|重了|撞|覆盖)"
        r"|(?:重复|一样|相同).{0,5}(?:片段编号|分块编号|片段\s*id|chunk[_ ]?id)",
        "对照两段写入前后的编号。用文档标识和文内序号组合成唯一编号，分别按编号查回原句。",
        "只留两份文档的第 1 段，分别编号为甲-1 和乙-1。先不建索引，打乱后按编号逐条查回。",
        "先单测按编号写入和读取。用两个不同编号保存两行，再反序读出，检查是否有覆盖。",
        "两段编号各自只指向一条正确记录后，恢复原数据，复测文件、页码和原句。"),
    Exercise(
        "检索未命中",
        r"(?:没|未|没有|无法|不能)命中|(?:检索|召回)不到|(?:搜|查|找)不到(?:原文|片段|目标|原句|检索结果)"
        r"|(?:检索|召回|命中)[^答模，。]{0,8}(?:为空|空的|不对|错了|不准|无关|漏掉|没有结果)|漏检",
        "固定一个有答案的问题，先按编号确认目标原句已入库，再对照检索返回的编号。",
        "只建两段的小索引，一段含答案，一段无关。用原句查询，先观察命中结果，暂不生成回答。",
        "回到索引写入前，逐条核对切分结果、向量和编号能否一一对应。",
        "原句与换一种问法都命中正确片段后，再接回答步骤。"),
    Exercise(
        "原文传递",
        r"(?:模型输入|发给模型|传给模型|上下文|提示词|prompt).{0,12}(?:丢|缺|截断|截掉|没有|不见|没带|未带|空|看不到)"
        r"|(?:没|未|没有|忘了).{0,6}(?:传给模型|传入模型|送进模型|收到片段|收到原文)|模型.{0,6}(?:收不到|没收到|看不到|没看到)",
        "并排检查命中片段和实际发给模型的输入，定位原句或出处第一次丢失的位置。",
        "跳过检索，手动提供一条带来源的片段，只检查组装后的模型输入，暂不调用模型。",
        "单测输入拼接，逐项核对模板变量、片段字段和长度限制。",
        "输入中能看到完整原句与出处后，接回真实检索再复测。"),
    Exercise(
        "回答依据",
        r"(?:命中|检索到|找到了|原文|资料|模型|答案|回答).{0,16}(?:答错|回答错|不对|编了|乱编|编造|瞎编|无依据|答偏|错误|答非所问|不依据|不符合原文)"
        r"|(?:没写|没提到|未说明|没提及).{0,12}(?:却|还|仍)|幻觉",
        "对照命中片段、模型实际输入和回答。给每句答案找原文依据，缺依据时要求明确回答未知。",
        "只给模型一句原文，分别问一个有答案和一个没提到的问题，核对引用与未知回答。",
        "回到阅读证据这一步，手工标出原文能支持的结论和缺少的信息，再对照模型输入。",
        "有依据和无依据的题都答对后，换一份材料复测引用。"),
    Exercise(
        "来源字段",
        r"(?:文件名|页码|出处|来源|元数据).{0,10}(?:丢|缺|没了|(?:没有?|未)(?:保存|保留|带|写入)|不见|为空|不对|不全|不一致|保存不了)"
        r"|(?:缺少|丢了|没有|没保存|没保留|找不回).{0,6}(?:文件名|页码|出处|来源|元数据)",
        "只取一页，逐步核对载入和切分后的文件名与页码，找到第一个丢字段的步骤。",
        "先不用切分工具，给一句原文手工配上文件名与页码，再与程序生成的这一条逐字段比较。",
        "单独读取一页，确认读取结果里能找到文档标识和页码，再试着把两者传给片段。",
        "单段能回查原句后，换两份文档打乱顺序复测。"),
    Exercise(
        "运行条件",
        r"无权限|没有权限|权限不足|没权限|无设备|没有设备|没有显卡|额度不足|服务不可用|无法登录|没有账号",
        "列出真实运行缺少的设备、权限或服务。先记录一条输入和预期结果，不计运行通过。",
        "沿用已有样例，只检查一个输入字段和期望输出，把需要授权环境的操作单列。",
        "先核实哪些环境允许执行原任务，再比较替代路径能否保留同样的实操要求。",
        "在允许使用的环境独立跑通最小样例，取得真实输出后再接回原任务。"),
    Exercise(
        "依赖环境",
        r"modulenotfounderror|importerror|no module named|(?:导入|安装).{0,6}(?:失败|报错|不了)|找不到(?:模块|包)|依赖冲突",
        "核对运行程序和安装依赖所用的 Python 解释器，在同一环境单独导入缺失的包。",
        "只保留一行导入，记录解释器位置、依赖版本和首条错误，对照教材版本要求。",
        "先在目标环境运行一条不依赖第三方包的语句，再逐个恢复必要依赖。",
        "重新打开终端仍能从项目入口导入依赖后，再运行原样例。"),
    Exercise(
        "程序输入",
        r"keyerror|typeerror|indexerror|下标越界|键不存在|类型不匹配",
        "在自己的代码里找到首次报错的位置，核对实际收到的类型、字段名或下标是否符合预期。",
        "只保留一条输入，手写预期字段与类型，直接传给出错的操作，检查第一处不一致。",
        "先独立检查生成这条输入的上一步，分别用正常和缺字段的样例核对输出。",
        "能解释失败样例并验证边界输入后，恢复完整程序复测。"),
    Exercise(
        "参数更新",
        r"(?:权重|参数|梯度|loss|损失).{0,8}(?:不变|没变|没有变化|不更新|没更新|不下降|为零|为空|为0|为none)",
        "固定一批数据，对同一个可训练参数分别保存更新前后的独立副本，核对差值和梯度。",
        "只看一个参数和一次更新，依次记录梯度、学习率和该参数是否在优化器里。",
        "回到一次前向和反向计算，先确认损失对所选参数有可追踪的梯度。",
        "能解释该参数是否变化的原因后，换一批数据复测原训练步骤。"),
    Exercise(
        "独立复现",
        r"只能照|只会照|只能跟|只会跟|照抄|离开示例|换.{0,6}(?:就不会|就不行)|不会独立",
        "遮住参考答案，只换一个输入，先写预期结果，再独立补出产生该结果的一步。",
        "保留样例的输入和结果，只遮住一个关键操作。独立重做，解释操作前后有什么变化。",
        "退到这个操作需要的输入，确认能独立读懂每个字段并手算一个结果。",
        "关掉示例，换输入独立完成这一步后，再回到原练习。"),
)


def _match(note):
    # “原来的编号冲突解决了，但页码没保存” gives the newer observation priority.
    clause = re.split(r"但是?|不过|现在|可是|然而", note)[-1]
    for text in (clause, note) if clause != note else (note,):
        for exercise in EXERCISES:
            if re.search(exercise.signal, text, re.I):
                return exercise


def _history(stage, unit, alt):
    """Only mastery closes a blocker. Preparing or logging minutes gives no credit."""
    attempts = 0
    latest = previous = None
    for event in reversed(stage.get("feedbackHistory", [])):
        if event["unit"] != unit:
            continue
        if event["action"] == "mastered":
            break
        if event["action"] != "blocked":
            continue
        attempts += 1
        # A brief “仍没解决” can follow a much more specific observation.
        note = event["note"]
        if alt and re.search(MATERIAL.signal, note, re.I):
            # A previously suggested fallback may itself be the broken link.
            if (attempts > 1 or alt["name"].casefold() in note.casefold()
                    or alt["resource"] in note or re.search(r"备选|替代|另一个", note)):
                alt = None
        if attempts == 1:
            latest = _match(note)
        elif not previous:
            previous = _match(note)
    changed = latest is not None and previous is not None and latest != previous
    return attempts, latest or previous, changed, alt


def diagnose(stage, unit):
    """Return public instructions without note text, feedback dates or personal identifiers."""
    topic = stage["topics"][unit - 1] if unit and stage.get("topics") else {}
    alt = topic.get("alternate")
    if not topic or topic.get("check") == stage.get("outcome"):
        alt = alt or stage.get("alternate")
    attempts, issue, changed, alt = _history(stage, unit, alt)
    if not attempts:
        return None
    result = dict(attempts=attempts, category=issue.category if issue else "卡点待定位")
    resume = (issue.resume if issue else topic.get("resume") or stage.get("resume")
              or "修正差异后，换一组输入独立重做原任务。")
    if alt and (issue is MATERIAL or (attempts == 3 and not changed)):
        action = (f"可试读《{alt['name']}》{alt['section']}（目录核对日期 {alt['checkedOn']}）。"
                  f"先确认入口可用及前置条件（{alt['requires']}），再用原样例只补这一步。原路线保留。")
        resume = f"回到原任务验收。{alt['target']}"
        result["resource"] = alt["resource"]
    elif changed and attempts >= 3:
        action = issue.first
    elif attempts >= 4:
        action = "暂停重复尝试。保留一份脱敏的最小样例、预期与实际结果，请人复核第一处差异，再决定是否调整路线。"
    elif attempts == 3:
        action = "先退回前置操作。" + (issue.prerequisite if issue else "只做上一步，核对它的输出能否作为当前步骤的输入。")
    elif attempts == 2:
        action = issue.smaller if issue else "只留一条失败样例，手写预期中间结果，逐步与实际对照，停在第一处差异。"
    else:
        action = (issue.first if issue else topic.get("rescue") or stage.get("rescue")
                  or "找出最后一次能独立做成的操作，记录下一步的输入、预期与实际结果。")
    return dict(result, action=action, resume=resume)
