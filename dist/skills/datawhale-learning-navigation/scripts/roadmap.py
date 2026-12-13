"""Render an offline, read-only learning map from a validated plan and its estimate."""
import re
from html import escape
from urllib.parse import urlsplit


NAMES = {
    "C01": "Python 基础", "C02": "命令行、虚拟环境、Git 与容器", "C03": "NumPy 与 Pandas 数据处理",
    "C04": "SQL", "C05": "AI 数学基础", "C10": "机器学习基础", "C11": "深度学习基础",
    "C12": "PyTorch", "C13": "强化学习", "C20": "大模型 API 与提示词",
    "C21": "RAG 基础与文档问答", "C22": "RAG 优化与项目实战", "C23": "本地部署开源模型",
    "C24": "微调开源模型", "C30": "Agent 原理与经典范式", "C31": "Agent 框架与工程实践",
    "C32": "记忆、上下文、通信与评估", "C33": "多智能体协作", "C34": "Agentic RL",
    "C35": "Agent 综合项目", "C40": "NLP 基础与 Transformer", "C41": "预训练语言模型与大模型结构",
    "C42": "搭建并训练小模型", "C43": "大模型训练全链路", "C44": "推理引擎与系统优化",
    "C50": "用 AI 辅助编程做出第一个作品", "C51": "全栈应用开发与上线", "C52": "低代码工作流",
    "C60": "推荐系统", "C61": "计算机视觉", "C62": "数据分析", "C63": "大数据开发",
    "C70": "具身智能", "C71": "量化金融数据分析",
}


def safe_resource(url):
    """Allow only explicit HTTPS links with an unambiguous host and no credentials."""
    if not isinstance(url, str) or re.search(r"""[\s\x00-\x1f\x7f\\<>"']""", url):
        return False
    try:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
            return False
        if parsed.port == 0 or parsed.netloc.endswith(":") or "%" in parsed.netloc:
            return False
        if parsed.netloc.startswith("["):
            return bool(re.fullmatch(r"\[[0-9a-fA-F:.]+\](?::[0-9]+)?", parsed.netloc))
        host = parsed.hostname.encode("idna").decode("ascii").rstrip(".")
        return len(host) <= 253 and all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label, re.I)
            for label in host.split(".")
        )
    except (ValueError, UnicodeError):
        return False


def _name(stage):
    title = stage.get("title")
    if title:
        return escape(title)
    names = [NAMES.get(part, part) for part in stage["id"].split("+")]
    return escape(" · ".join(names) if all(names) else stage["id"])


def _span(pair):
    return str(pair[0]) if pair[0] == pair[1] else f"{pair[0]}–{pair[1]}"


def duration_text(value):
    """Keep decimal hours for simple values. Render sub-hour remainders in minutes."""
    bounds = value if isinstance(value, (list, tuple)) else (value, value)
    if all(round(h, 2) == h for h in bounds):
        return _span(bounds) + " 小时"
    minutes = [round(h * 60) for h in bounds]
    if minutes[1] <= 180:
        return _span(minutes) + " 分钟"
    labels = []
    for amount in minutes:
        hours, tail = divmod(amount, 60)
        labels.append(f"{hours} 小时 {tail} 分" if hours and tail else
                      f"{hours} 小时" if hours else f"{tail} 分钟")
    return _span(labels)


def _unit(stage, index):
    labels = stage.get("unitLabels", [])
    return escape(labels[index - 1]) if index <= len(labels) else f"单元 {index}"


def _remaining(stage):
    """Build the complement as intervals in O(number of out-of-order completions)."""
    start = stage["completedUnits"] + 1
    spans = []
    labels = stage.get("unitLabels")

    def interval(first, last):
        if not labels:
            return _span((first, last))
        if last - first < 4:
            return "、".join(_unit(stage, n) for n in range(first, last + 1))
        return f"{_unit(stage, first)} 至 {_unit(stage, last)}"

    for n in stage.get("extraCompletedUnits", []):
        if start < n:
            spans.append(interval(start, n - 1))
        start = n + 1
    total = stage["units"]
    if total is None:
        spans.append(f"{start} 起，终点待核对")
    elif start <= total:
        spans.append(interval(start, total))
    return "、".join(spans)


def _stage(stage, row, number, current):
    units, done = stage["units"], row["doneUnits"]
    key = escape(stage["id"])
    status = escape(row["status"])
    active = ' aria-current="step" open' if current else ""
    marker = "✓" if status == "已达标" else f"{number:02}"
    style = "done" if status == "已达标" else "pending" if status in ("待验收", "需补练") else ""
    label = "当前 · " if current else ""
    meta = [f'已学 {done} / {units or "?"} 单元']
    remaining = _remaining(stage)
    if remaining:
        if row["remainingHours"]:
            meta.append(f'还需约 {duration_text(row["remainingHours"])}')
        if row["endWeek"]:
            meta.append(f'预计第 {_span(row["endWeek"])} 周学完')
    if units is None:
        meta.append("范围待核对")
    body = []
    if remaining:
        body.append(f'<p class="remaining"><b>剩余单元</b>{remaining}</p>')
    elif status == "需补练":
        body.append('<p class="remaining">保留先前成果。先补练卡点，再换一组输入复检。</p>')
    elif not stage["passed"]:
        body.append('<p class="remaining">单元已学完，下一步完成实践验收。用时另计。</p>')
    if row["mastery"] and row["mastery"] != status:
        meta.append(escape(row["mastery"]))
    if remaining and units:
        body.append(f'<p><b>估时依据</b>{escape(row["basis"])}</p>')
    if stage.get("extraCompletedUnits"):
        indices = stage["extraCompletedUnits"]
        if stage.get("unitLabels"):
            extra = "、".join(_unit(stage, n) for n in indices)
        else:
            extra = "单元 " + "、".join(map(str, indices))
        body.append(f'<p><b>已提前完成</b>{extra}</p>')
    if stage.get("outcome"):
        body.append(f'<p class="outcome"><b>验收目标</b>{escape(stage["outcome"])}</p>')
    if stage.get("actualHours") is not None:
        body.append(f'<p><b>已记录用时</b>{stage["actualHours"]} 小时</p>')
    elif stage.get("sample"):
        sample = stage["sample"]
        body.append(f'<p><b>历史样本</b>{sample["units"]} 个单元共 {sample["hours"]} 小时</p>')
    url = stage.get("resource")
    if safe_resource(url):
        body.append(f'<a class="resource" href="{escape(url)}" target="_blank" '
                    'rel="noopener noreferrer">打开学习资料 ↗</a>')
    meter = ""
    if units:
        percent = done * 100 // units
        meter = f'<progress aria-label="已学单元占比" value="{percent}" max="100"></progress>'
    return f'''<li class="{style}">
      <span class="pin" aria-hidden="true">{marker}</span>
      <details data-stage="{key}"{active}>
        <summary><span class="row"><strong>{_name(stage)}</strong><span class="badge">{label}{status}</span></span>
          <span class="meta">{" · ".join(meta)}</span>{meter}</summary>
        <div class="info"><small>阶段 {number:02}　 /　{key}</small>{"".join(body)}</div>
      </details>
    </li>'''


def _next(plan, report):
    step = report["nextStep"]
    if not step:
        return '<h2 id="next-step">本期全部达标</h2><p>所有阶段都已通过验收。回顾成果，保留可复用的练习和记录。</p>'
    stage = next(s for s in plan["stages"] if s["id"] == step["stage"])
    if report["paused"]:
        hint = "计划暂停，保留恢复位置"
    elif not report["thisWeekHours"]:
        hint = "本周休息，有空后继续"
    else:
        hint = "下一步"
    nav = report.get("navigation")
    if nav and (stage.get("topics") or report.get("timingGuard") or "sessionMinutes" in plan
                or stage.get("feedbackHistory")):
        timer = f' · {nav["minutes"]} 分钟' if nav["minutes"] else ""
        return (f'<small>{hint}{timer}</small><h2 id="next-step">{escape(nav["current"])}</h2>'
                f'<p>{escape(nav["action"])}</p><p>{escape(nav["check"])}</p>')
    if step["action"] == "针对性补练":
        action = "补练卡点，换一组输入复检"
    elif step["action"] == "核对任务工时":
        action = "先试做并记录用时"
    elif stage["units"] is None:
        action = "先核实本阶段的学习范围"
    elif step["unit"] is None:
        action = "完成实践验收"
    else:
        label = _unit(stage, step["unit"])
        action = f'从{label}继续' if step["unit"] > 1 or stage.get("extraCompletedUnits") else f'从{label}开始'
    outcome = escape(stage.get("outcome") or "")
    return (f'<small>{hint}</small><h2 id="next-step">{action}</h2><p>{_name(stage)}</p>'
            + (f'<p>{outcome}</p>' if outcome else ""))


def _checks(report):
    blocks = []
    groups = report["targetGroups"]
    if groups:
        lines = []
        for group in groups:
            title = "、".join(map(escape, group["targets"])) or "未分配"
            if len(group["targets"]) > 1:
                title = "共用 · " + title
            value = duration_text(group["hours"])
            if group["unknown"]:
                value = value + "，另有待估任务" if group["hours"][1] else "待估"
            lines.append(f'<p class="allocation"><span>{title}</span><b>{value}</b></p>')
        blocks.append('<details class="slots"><summary>目标工时 · 共用只计一次</summary>'
                      + "".join(lines) + "</details>")
    warnings = [f for f in report["audit"] if f["severity"] == "warning"]
    if warnings:
        notes = "".join(f'<p>{escape(f["message"])}</p>' for f in warnings)
        blocks.append(f'<details class="slots"><summary>路线核对 · {len(warnings)} 项</summary>{notes}</details>')
    return "".join(blocks)


def _deadline(report):
    d = report["deadline"]
    if not d or not report["nextStep"]:
        return ""
    notes = [f'剩余期限 {d["weeks"]} 周']
    if d["availableHours"] is not None:
        notes.append(f'可用 {duration_text(d["availableHours"])}')
    if d["shortfallHours"] and d["shortfallHours"][1]:
        wording = "已知部分" if report["unknown"] else "已排单元"
        if d["shortfallHours"][0] == 0:
            notes.append(f'按{wording}的工时上限，还差 {duration_text(d["shortfallHours"][1])}')
        else:
            notes.append(f'{wording}预计还缺 {duration_text(d["shortfallHours"])}')
    if report["pending"] or report["unknown"]:
        notes.append("补练与复检另估" if any(r["status"] == "需补练" for r in report["stages"])
                     else "待验收或未核实的工作需另估")
    heading = escape(d["status"])
    tone = "warning" if d["status"] in ("时间紧", "时间不足") else ""
    return f'<div id="deadline" class="{tone}"><b>{heading}</b><p>{"，".join(notes)}。</p></div>'


def _budget(plan, report, include_ledger=True):
    if report["paused"]:
        return '<p>常规时间为 0，恢复学习后再估算周数。</p>'
    content = f'<p>常规每周 {plan["weeklyHours"]} 小时</p>'
    timing = report["time"]
    if include_ledger and (timing["spentMinutes"] or timing["closedMinutes"]):
        content += (f'<p>本周已学 {timing["spentMinutes"]} 分钟'
                    f'，放弃余量 {timing["closedMinutes"]} 分钟</p>')
    budgets = plan.get("weeklyBudgets", [])
    if budgets:
        slots = "".join(f'<li>第 {n} 周 <b>{v} 小时</b></li>' for n, v in enumerate(budgets, 1))
        content += (f'<details class="slots"><summary>前 {len(budgets)} 周单独安排</summary>'
                    f'<ul>{slots}</ul></details>')
    return content


def _archive(stages):
    if not stages:
        return ""
    entries = []
    for stage in stages:
        done = stage["completedUnits"] + len(stage.get("extraCompletedUnits", []))
        total = stage["units"] or "?"
        entries.append(f'<li>{_name(stage)} · 已学 {done} / {total} 单元</li>')
    return (f'<details id="archive"><summary>已归档 {len(stages)} 个阶段</summary>'
            f'<p>归档内容不计入本期排期。</p><ul>{"".join(entries)}</ul></details>')


def render_map(plan, report):
    """Render a self-contained HTML snapshot. Input comes from plan.validate and estimate."""
    stages = plan["stages"]
    goal = escape(plan.get("goal") or "我的学习路线")
    passed = sum(row["status"] == "已达标" for row in report["stages"])
    step = report["nextStep"]
    active = step["stage"] if step else None
    work = report["knownHours"]
    weeks = report["scheduledWeeks"]
    if not step:
        time, duration = "0 小时", "已达标"
    else:
        time = duration_text(work) if work and work[1] else "待核对"
        if report["paused"]:
            duration = "已暂停"
        elif report["unknown"] or report.get("timingGuard"):
            duration = "待核对"
        elif weeks and weeks[1]:
            duration = _span(weeks) + " 周"
        else:
            time, duration = "待估", "需补练" if step["action"] == "针对性补练" else "待验收"
    label = "已知部分剩余" if report["unknown"] else "预计剩余工时"
    span_label = "已排单元周数" if report["pending"] else "预计剩余周数"
    items = "".join(_stage(s, r, i, s["id"] == active)
                    for i, (s, r) in enumerate(zip(stages, report["stages"]), 1))
    notes = "预计周次从本周起算，跨阶段共用时间。独立实践和验收用时另计。"
    if report["unknown"]:
        notes = "部分阶段的范围或用时待核对，暂不估算完整工期。"
    elif report["paused"]:
        notes = "计划已暂停。恢复后按最新的可用时间重算。"
    if report["pending"]:
        notes += "先完成补练或验收，再确认后续阶段的完成周次。"
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>{goal} · 学习地图</title><style>{CSS}</style></head>
<body><main>
<header><div class="brand"><span aria-hidden="true"></span>Datawhale <i>/</i> 学习地图</div>
<small>离线只读</small></header>
<section class="hero">{DECORATION}<h1 id="goal">{goal}</h1>
<dl><div><dt>达标阶段</dt><dd>{passed} / {len(stages)}</dd></div>
<div><dt>本周可用</dt><dd>{duration_text(report["thisWeekHours"])}</dd></div>
<div><dt>{label}</dt><dd>{time}</dd></div>
<div><dt>{span_label}</dt><dd>{duration}</dd></div></dl></section>
<div class="layout"><aside><div class="focus">{_next(plan, report)}</div>
<div class="calendar">{_budget(plan, report)}{_deadline(report)}{_checks(report)}</div></aside>
<section class="path"><h2>学习阶段</h2><p>{notes}</p>
<ol id="route">{items}</ol>{_archive(plan.get("archivedStages", []))}</section></div>
<footer>单元按阶段内顺序编号。此页为导出时的快照，更新计划后请重新导出。</footer>
</main></body></html>'''


DECORATION = '''<svg class="art" viewBox="0 0 330 200" fill="none" aria-hidden="true">
<g stroke="#74d6dc" opacity=".24">
<path d="M0 170 Q90 170 103 98 T207 35 T333 -47"/>
<path d="M0 184 Q103 181 116 105 T214 48 T333 -29"/>
<path d="M0 196 Q116 192 129 112 T221 61 T333 -11"/>
<path d="M0 208 Q129 203 142 119 T228 74 T333 7"/>
<path d="M0 220 Q142 214 155 126 T235 87 T333 25"/>
<path d="M0 232 Q155 225 168 133 T242 100 T333 43"/>
</g>
<path d="M41 134 Q98 130 132 87 T207 80 T282 32" stroke="#75ecdc" stroke-width="2" stroke-dasharray="4 5"/>
<g stroke="#71ebd6" stroke-width="3" fill="#143b52"><circle cx="132" cy="87" r="5"/><circle cx="207" cy="80" r="5"/>
<circle cx="282" cy="32" r="7"/><circle cx="282" cy="32" r="16" stroke-width="1" opacity=".6"/></g></svg>'''


CSS = """
*{box-sizing:border-box}
:root{--navy:#102d43;--mint:#087669;--line:#d9e5e9;--gray:#526979}
body{margin:0;background:#f5f8fa;color:var(--navy);font:15px/1.65 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
main{width:min(1060px,92%);margin:auto;padding-bottom:48px}
h1,h2,p,dd,dl,ol,ul{margin:0}
header,.brand,.row,.slots li{display:flex;align-items:center;justify-content:space-between;gap:12px}
header{padding:26px 0 20px}
.brand{font-weight:700;font-size:17px}
.brand i{font-weight:400;color:#92a5b1}
.brand span{width:26px;height:22px;border-radius:5px 16px 5px 16px;background:linear-gradient(140deg,#118b81 43%,#f5f8fa 44% 53%,#163e52 54%)}
small,.meta,footer,.path>p{color:var(--gray);font-size:13px}
.hero{isolation:isolate;position:relative;overflow:hidden;color:#fff;background:linear-gradient(110deg,#102b42 40%,#16465c);border-radius:22px;padding:32px 40px}
.art{width:26%;position:absolute;right:-1%;top:-14px;z-index:-1}
h1{font-size:clamp(23px,3vw,34px);line-height:1.4;max-width:76%;letter-spacing:.01em}
dl{display:grid;grid-template-columns:repeat(4,1fr);gap:18px;margin-top:30px}
dt{font-size:13px;color:#c7dfe7}
dd{font-size:clamp(18px,2vw,23px);font-weight:650;line-height:1.4;margin-top:2px}
dl div:first-child dd{color:#7be6d4}
.layout{display:grid;grid-template-columns:minmax(0,1fr) 30%;gap:36px;margin:34px 0}
aside{grid-column:2;grid-row:1;align-self:start;border-radius:18px;background:white;border:1px solid var(--line);overflow:hidden}
.focus,.calendar{padding:22px}
.focus{background:#def5ef}
.focus small,.focus h2,.done .badge,.resource{color:var(--mint)}
h2{font-size:21px;line-height:1.45}
.focus h2,.focus p,.path>p,#deadline p{margin-top:5px}
.focus p+p,.calendar,.info,#archive{font-size:14px}
#deadline{margin-top:16px;padding-top:14px;border-top:1px solid var(--line)}
.warning b,.pending .badge{color:#965011}
.path{min-width:0}
ol,ul{padding:0;list-style:none}
#route{margin-top:20px}
#route li{position:relative;padding-left:50px}
#route li+li{margin-top:14px}
#route li:not(:last-child):before{content:"";position:absolute;left:16px;top:40px;bottom:-38px;width:2px;background:#cfdfe4}
.pin{display:grid;place-items:center;position:absolute;left:0;top:19px;background:#e4ecf0;font-weight:650;width:34px;height:34px;border-radius:50%;font-size:13px;color:#496272}
.done .pin,li:has([aria-current]) .pin{background:var(--mint);color:#fff}
li:has([aria-current]) .pin{box-shadow:0 0 0 5px #d9f0eb}
#route details,#archive{border:1px solid var(--line);background:white;border-radius:16px}
#route details[aria-current]{border-color:#58b9aa;box-shadow:0 5px 20px #0b776c0c}
summary{display:block;cursor:pointer;position:relative;padding:20px 48px 20px 22px;border-radius:15px}
summary::-webkit-details-marker{display:none}
summary:after{content:"";position:absolute;right:22px;top:26px;width:7px;height:7px;border:solid #698292;border-width:0 1.5px 1.5px 0;transform:rotate(45deg)}
details[open]>summary:after{transform:rotate(225deg);margin-top:4px}
summary:hover{background:#f5faf9}
:focus-visible{outline:3px solid #2871ad;outline-offset:2px}
.row strong{font-size:17px}
.badge{color:var(--gray);background:#eef3f6;border-radius:8px;font-size:12px;padding:3px 9px;flex-shrink:0}
.done .badge,[aria-current] .badge{color:var(--mint);background:#e4f7f2}
.pending .badge{background:#fff3d9}
.meta{display:block;margin-top:6px}
progress{display:block;width:100%;border:0;height:5px;border-radius:4px;margin:12px 0 0;color:#0b9285;accent-color:#0b9285;background:#e6eef1;appearance:none}
progress::-webkit-progress-bar{background:#e6eef1;border-radius:4px}
progress::-webkit-progress-value{background:#0b9285;border-radius:4px}
progress::-moz-progress-bar{background:#0b9285;border-radius:4px}
.info{margin:0 22px;padding:16px 0 21px;border-top:1px solid var(--line)}
.info small{font-family:ui-monospace,monospace}
.info p,.slots ul,#archive ul{margin-top:8px}
.info b{margin-right:14px}
.resource{display:inline-block;margin-top:14px;font-weight:600;text-underline-offset:4px}
.slots summary{padding:7px 23px 7px 0;color:var(--mint)}
.slots summary:after{right:5px;top:12px}
.slots li,#archive li{padding:5px 0}
.slots{margin-top:10px;border-top:1px solid var(--line);padding-top:5px}
.slots p{padding:5px 0}
.allocation{display:flex;justify-content:space-between;align-items:baseline;gap:10px;flex-wrap:wrap}
.allocation b{color:var(--mint);font-variant-numeric:tabular-nums}
.pending .badge{color:#85480d}
#archive{margin-top:16px;background:none}
#archive p,#archive ul{padding:0 22px 12px}
footer{border-top:1px solid var(--line);padding-top:20px}
@media(max-width:760px){
  .layout{display:flex;flex-direction:column;gap:22px;margin-top:18px}
  aside{width:100%}
  .focus,.calendar{padding:15px 18px}
  header{padding:18px 0 14px}
  .hero{padding:22px}
  h1{text-wrap:balance}
  .art{opacity:.6;width:32%;top:0}
  dl{grid-template-columns:repeat(2,1fr);margin-top:22px;gap:12px}
  #route li{padding-left:36px}
  #route li:not(:last-child):before{left:12px}
  .pin{width:25px;height:25px;font-size:11px}
  .row{flex-direction:column;align-items:start;gap:4px}
  .row strong{font-size:16px}
  summary{padding:14px 30px 14px 14px}
  summary:after{right:14px;top:21px}
  .info{margin:0 14px;padding:12px 0}
}
@media print{
  body{background:white}
  main{width:100%}
  .layout{display:block;margin:16px 0}
  .hero,.focus{background:white;padding:0}
  .art{display:none}
  h1,dt,dd,dl div:first-child dd{color:black}
  aside,#route li{break-inside:avoid;margin-bottom:10px}
}
"""
