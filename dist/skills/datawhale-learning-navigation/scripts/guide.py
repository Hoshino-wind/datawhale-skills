"""Offline action guide. Only public captions and a scoped, reversible feedback form."""
import base64
import hashlib
import json
from html import escape

from roadmap import (_archive, _budget, _checks, _deadline, _name, _remaining,
                     _span, duration_text, safe_resource)


ICONS = {
    "compass": "M12 2a10 10 0 1 0 .01 0M16.4 7.6l-2.6 6.2-6.2 2.6 2.6-6.2z",
    "flag": "M5 21V4q3-2 7 0t7 0v10q-3 2-7 0t-7 0",
    "clock": "M12 2a10 10 0 1 0 .01 0M12 6v6l4 2",
    "sliders": "M3 7h3m4 0h11M3 17h11m4 0h3M6 7a2 2 0 1 0 4 0 2 2 0 1 0-4 0m8 10a2 2 0 1 0 4 0 2 2 0 1 0-4 0",
    "up": "M5 19V5m-5 5 5-5 5 5M14 7h6v14H9v-4",
    "file": "M6 15H3V3h11l5 5v6M14 3v6h5M12 12v10m-4-4 4 4 4-4",
    "check": "M5 12l5 5L20 6",
    "help": "M12 2a10 10 0 1 0 .01 0M9 9a3 3 0 1 1 5 2c-1 1-2 1-2 3m0 3v.01",
    "book": "M12 6q-4-3-10-2v15q6-1 10 2 4-3 10-2V4q-6-1-10 2v15",
    "link": "M5 19 19 5M8 5h11v11",
    "path": "M7 5h10a3.5 3.5 0 0 1 0 7H7a3.5 3.5 0 0 0 0 7h10M2 5a2.5 2.5 0 1 0 5 0 2.5 2.5 0 0 0-5 0M17 19a2.5 2.5 0 1 0 5 0 2.5 2.5 0 0 0-5 0",
    "pin": "M12 22C2 12 2 2 12 2s10 10 0 20M12 7a3 3 0 1 0 .01 0",
    "target": "M21 11a9 9 0 1 1-8-8M17 12a5 5 0 1 1-5-5m0 5 8-8m-3 3V3l3-2v3h3l-2 3z",
}


def _icon(key):
    return (f'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">'
            f'<path d="{ICONS[key]}"/></svg>')


def _link(stage, title="打开教材"):
    link = stage.get("resource")
    if not safe_resource(link):
        return ""
    return (f'<a class="resource" href="{escape(link)}" target="_blank" rel="noopener noreferrer">'
            f'{_icon("book")} {escape(title)} {_icon("link")}</a>')


def _fact(title, value):
    return f'<p class="fact"><b>{title}</b>{escape(value)}</p>' if value else ""


def _points(stage, row, nav):
    topics = stage.get("topics", [])
    labels = stage.get("unitLabels", [])
    if not topics and not labels:
        remaining = _remaining(stage)
        return f'<p>剩余单元　{remaining}</p>' if remaining else ""
    extra = set(row["extraCompletedUnits"])
    current = nav["unit"] if nav["stage"] == stage["id"] else None
    points = []
    for i in range(max(len(topics), len(labels))):
        topic = topics[i] if i < len(topics) else None
        name = escape(topic["name"] if topic else labels[i])
        if i + 1 == current:
            state, label = "now", "当前"
        elif i + 1 <= stage["completedUnits"] or i + 1 in extra:
            state, label = "complete", "已学"
        else:
            state, label = "", "待学"
        heading = f'<span class="point {state}"><small>{label}</small>{name}</span>'
        if topic:
            facts = "".join(_fact(title, topic[field]) for field, title in [
                ("why", "为什么学"), ("action", "试着做"), ("check", "通过条件"),
                ("rescue", "卡住时"), ("resume", "继续条件")])
            time = f'<p>建议试做 {int(topic["minutes"])} 分钟</p>' if topic["minutes"] else ""
            points.append(f'<details class="topic"><summary>{heading}</summary>{time}{facts}</details>')
        else:
            points.append(heading)
    if stage["units"] and stage["units"] > len(points):
        points.append(f'<p>后续还有 {stage["units"] - len(points)} 个单元，名称待补充。</p>')
    return "".join(points)


def _path(plan, report, nav):
    items = []
    for index, (stage, row) in enumerate(zip(plan["stages"], report["stages"]), 1):
        active = stage["id"] == nav["stage"]
        passed = row["status"] == "已达标"
        marker = _icon("check") if passed else f"{index:02d}"
        css = "active" if active else "passed" if passed else ""
        attrs = ' aria-current="step" open' if active else ""
        status = escape(row["status"])
        meta = [f'已学 {row["doneUnits"]} / {stage["units"] or "?"}']
        if row["mastery"] and row["mastery"] != status:
            meta.append(escape(row["mastery"]))
        if row["remainingHours"] is None:
            meta.append("用时待核对")
        elif row["remainingHours"][1]:
            meta.append(f'约余 {duration_text(row["remainingHours"])}')
        topics = _points(stage, row, nav)
        outcome = _fact("阶段验收", stage.get("outcome"))
        basis = _fact("估时依据", row["basis"]) if row["remainingUnits"] else ""
        items.append(f'''<li class="{css}"><span class="marker">{marker}</span>
          <details data-stage="{escape(stage["id"])}"{attrs}>
          <summary><strong>{_name(stage)}</strong>
          <span class="meta">{" · ".join(meta)}<em>{status}</em></span></summary>
          <div class="detail">{topics}{outcome}{basis}{_link(stage)}</div></details></li>''')
    return "".join(items)


def _choices(nav):
    options = []
    for item in nav["options"]:
        options.append(f'<li><em>{escape(item["status"])}</em><b>{escape(item["name"])}</b>'
                       f'<p>{escape(item["reason"])}</p></li>')
    compare = (f'<details class="comparison"><summary>比较路线</summary>'
               f'<ul>{"".join(options)}</ul></details>' if options else "")
    return f'''<section class="card choice"><h2>{_icon("compass")} 为什么这样学</h2>
      <h3>{escape(nav["route"])}</h3><p>{escape(nav["reason"])}</p>
      {_fact("何时换路", nav["switchWhen"])}{compare}</section>'''


def _adaptation(report):
    change = report["adaptation"]
    if not change["reasons"] and not change["options"]:
        return ""
    reasons = "".join(f'<p>{escape(reason)}</p>' for reason in change["reasons"])
    options = "".join(f'<li><b>{escape(item["name"])}</b><p>{escape(item["detail"])}</p></li>'
                      for item in change["options"])
    footer = ("原计划保留。选好后告诉学习导航助手，核对新排期后再保存。" if options
              else "原计划保留。确认新的学习条件后再调整。")
    return f'''<section class="card choice" id="adaptation">
      <h2>{_icon("sliders")} 怎样调整计划</h2>{reasons}
      <ol>{options}</ol><small>{footer}</small></section>'''


def _minutes(total):
    hours, minutes = divmod(int(total), 60)
    if not hours:
        return f"{minutes} 分钟"
    return f"{hours} 小时" + (f" {minutes} 分" if minutes else "")


def _ledger(time):
    lines = [f'预算 {int(time["budgetMinutes"])} 分钟', f'已用 {int(time["spentMinutes"])} 分钟']
    if time["closedMinutes"]:
        lines.append(f'已放弃 {int(time["closedMinutes"])} 分钟')
    if time["plannedSlots"]:
        lines.append("分时段安排")
    available = _minutes(time["remainingMinutes"])
    return f'''<div id="ledger"><p class="allocation">本周还可用<b>{available}</b></p>
      <p>{" · ".join(lines)}</p></div>'''


def _window(time):
    slots = time["slots"]
    if not slots:
        return ""
    following = f"下一段 {int(slots[1])} 分钟" if len(slots) > 1 else "本周最后一段"
    return f'''<div id="window"><p><b>本段还剩 {int(slots[0])} 分钟</b><span>{following}</span></p>
      <button id="close-slot" data-action="close-slot">结束本段</button></div>'''


def _reservations(plan, time):
    stages = {s["id"]: s for s in plan["stages"]}
    items = []
    for entry in time.get("reservations", []):
        if entry["slot"] is None:
            continue
        topic = stages[entry["stage"]]["topics"][entry["unit"] - 1]
        items.append(f'<li><b>第 {int(entry["slot"])} 段</b>'
                     f'<span>{escape(topic["name"])} · 连续 {int(entry["minutes"])} 分钟</span></li>')
    return ('<details class="slots" id="reservations" open><summary>连续任务试排 · 从当前时段算起</summary>'
            f'<ol>{"".join(items)}</ol></details>' if items else "")


def _feedback(nav, time):
    buttons = []
    if nav["canMaster"]:
        buttons.append(f'<button id="master" class="primary" data-action="mastered">{_icon("check")} 已掌握</button>')
    if nav["canPrepare"]:
        buttons.append(f'<button id="prepare" class="primary" data-action="prepared">{_icon("check")} 准备完成</button>')
    if nav["canBlock"]:
        buttons.append(f'<button id="block" data-action="blocked">{_icon("help")} 遇到困难</button>')
    if nav["stage"] is not None:
        buttons.append(f'<button id="progress" data-action="progress">{_icon("clock")} 只记用时</button>')
    buttons.append(f'<button id="time" data-action="time">{_icon("sliders")} 调整时间</button>')
    rescue = _fact("先补这一步", nav["rescue"]) + _fact("何时继续", nav["resume"])
    return f'''{_window(time)}<div class="actions">{"".join(buttons)}</div>
      <form id="feedback" hidden autocomplete="off" novalidate>
        <h3 id="form-title"></h3>
        <div id="help" hidden>{rescue}</div>
        <div id="annotation">
          <label for="spent" id="spent-label"></label>
          <input id="spent" type="number" inputmode="numeric" min="1" max="1440" aria-describedby="spent-tip">
          <small id="spent-tip">只填这次新用的整分钟数，已经登记的时间不用再填。</small>
          <label for="note" id="note-label"></label>
          <input id="note" type="text" aria-describedby="privacy">
          <small id="privacy">最多 240 字。反馈文件会包含此说明，请勿填写敏感信息。</small>
          <label id="confirmation"><input type="checkbox" id="verified">我已按通过条件独立自检，结果符合要求</label>
        </div>
        <p class="load" id="close-help" hidden></p>
        <div id="settings" hidden>
          <div class="fields"><label>常规每周小时数<input type="number" min="0" max="168" step="any" id="weekly"></label>
          <label>常规单次分钟数<input type="number" min="1" max="1440" id="session"></label></div>
          <small>每周 0 小时表示暂停。单次时长请填 1 至 1440 的整数，例外周保留。</small>
          <label for="slots">本周每段的分钟数（选填）</label>
          <input id="slots" type="text" placeholder="如 60, 20, 20, 20" aria-describedby="slots-tip">
          <small id="slots-tip">按先后顺序填整周时段，用逗号隔开，包括已用部分。本周以这些时段为准，清空恢复常规安排。</small>
          <p id="slot-total" class="load" role="status"></p>
        </div>
        <p id="error" role="alert"></p>
        <div class="actions"><button class="primary" id="preview" type="submit">预览变更</button>
        <button type="button" id="cancel">取消</button></div>
      </form>
      <section id="result" tabindex="-1" hidden>
        <h3>反馈预览 <em>尚未写入计划</em></h3><p id="effect"></p>
        <div id="remedy" hidden>{rescue}</div><p id="evidence"></p>
        <p class="hint">下载反馈后，把 JSON 和原计划交给学习导航助手。核对更新内容后再保存。</p>
        <div class="actions"><button id="download" class="primary">{_icon("file")} 下载反馈</button>
        <button id="undo">撤销预览</button></div><small id="download-status" role="status"></small>
      </section>'''


def _digest(source):
    return base64.b64encode(hashlib.sha256(source.encode("utf-8")).digest()).decode("ascii")


def _after_mastery(plan, report, stage, nav):
    """Only preview the next checkpoint. Do not simulate a save in JavaScript."""
    if not nav["canMaster"]:
        return ""
    if nav["unit"] is None:
        for item, row in zip(plan["stages"], report["stages"]):
            if item["id"] != nav["stage"] and row["status"] != "已达标":
                return "下一阶段是「" + (item.get("title") or item["id"]) + "」。"
        return "本期最后一个阶段通过后即可收尾。"
    current = nav["unit"] + 1
    skipped = set(stage.get("extraCompletedUnits", []))
    while current in skipped:
        current += 1
    if current > stage["units"]:
        return "下一步进行阶段验收。" + stage.get("outcome", "")
    labels = stage.get("unitLabels", [])
    topics = stage.get("topics")
    label = topics[current - 1]["name"] if topics else labels[current - 1] if current <= len(labels) else f"单元 {current}"
    return f"下一步接续「{label}」。"


def render_guide(plan, report, source_hash):
    """The original plan stays local. No notes, raw evidence, history or HTML from user input."""
    nav = report["navigation"]
    stage = next((s for s in plan["stages"] if s["id"] == nav["stage"]), {})
    passed = sum(r["status"] == "已达标" for r in report["stages"])
    duration = f'{int(nav["minutes"])} 分钟' if nav["minutes"] else ""
    mode = {"done": "本期已完成", "rest": "本周休息", "paused": "暂停中", "scope": "先核对范围",
            "check": "实践验收", "practice": "针对性补练", "blocked": "先解决卡点"}.get(nav["mode"], "今天先做")
    time = report["time"]
    weekly = _minutes(time["remainingMinutes"])
    hours = report["knownHours"]
    work = duration_text(hours) if hours is not None else "待核对"
    urgent = not nav["canMaster"] or nav["mode"] == "practice"
    hint = f'<p class="load">{escape(nav["load"])}</p>' if urgent and nav["load"] else ""
    if nav["mode"] in ("blocked", "practice"):
        hint += _fact("继续条件", nav["resume"])
    recovery = nav.get("recovery")
    feedback = ""
    resource = _link(stage)
    if recovery and nav["mode"] == "practice":
        feedback = (f'<p id="recovery">第 {int(recovery["attempts"])} 次遇阻'
                    f' · {escape(recovery["category"])}</p>')
        resource = _link(recovery, "打开备选教材") or resource
    suggestion = "" if urgent else _fact("安排建议", nav["load"])
    session = ""
    if time["slots"]:
        windows = "、".join(str(int(item)) for item in time["slots"])
        session = f'<p>剩余时段依次为 {windows} 分钟</p>'
    elif plan.get("sessionMinutes") and nav.get("focusMinutes"):
        session = f'<p>本次最多可用 {int(nav["focusMinutes"])} 分钟</p>'
    weeks = report["scheduledWeeks"]
    span = _span(weeks) + " 周" if weeks and weeks[1] else "待核对"
    if nav["mode"] == "done":
        span = "已完成"
    elif report["paused"]:
        span = "已暂停"
    if hours == [0, 0] and report["pending"]:
        work = "待验收"
    if nav["unit"] is not None and nav["unit"] > 2 ** 53 - 1:
        raise ValueError("单元编号超过浏览器可安全表示的范围，请使用只读地图")
    public = {key: nav[key] for key in ("stage", "unit", "canMaster", "canBlock", "canPrepare")}
    public.update(sourceSha256=source_hash, weeklyHours=plan["weeklyHours"],
                  sessionMinutes=plan.get("sessionMinutes") or nav["minutes"] or 45,
                  override=(plan.get("weeklyBudgets") or [None])[0], trial=nav["minutes"],
                  plannedSlots=time["plannedSlots"], slots=time["slots"],
                  spentMinutes=time["spentMinutes"], closedMinutes=time["closedMinutes"],
                  remainingMinutes=time["remainingMinutes"])
    public["nextHint"] = _after_mastery(plan, report, stage, nav)
    if stage.get("topics") and nav["unit"]:
        topic = stage["topics"][nav["unit"] - 1]
        public["requiresMinutes"] = topic.get("requiresMinutes", 0)
        if "shortMinutes" in topic and nav["mode"] == "learn":
            public.update(shortMinutes=topic["shortMinutes"], shortAction=topic["shortAction"])
    # ASCII JSON escaped for the HTML raw text parser. CSP binds to the exact emitted bytes.
    settings = json.dumps(public, ensure_ascii=True, allow_nan=False).replace("<", r"\u003c")
    script = "const context = " + settings + ";\n" + SCRIPT
    policy = (f"default-src 'none'; style-src 'sha256-{_digest(STYLE)}'; "
              f"script-src 'sha256-{_digest(script)}'; base-uri 'none'; form-action 'none'")
    goal = escape(nav["goal"])
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>{goal} · 学习导航</title><style>{STYLE}</style></head>
<body><main><header><div class="brand"><span>{_icon("compass")}</span> Datawhale <i></i> 学习导航</div>
<div class="tools"><small>离线地图</small><button id="upload">{_icon("up")} 导入反馈</button>
<input type="file" id="import" accept=".json,application/json" hidden></div></header>
<p id="import-error" role="alert"></p>
<section class="hero">{ART}<div class="hero-text"><small>{_icon("flag")} 我的目标</small>
<h1 id="goal">{goal}</h1><p>{escape(nav["success"])}</p></div>
<dl><div><dt>已达标阶段</dt><dd>{passed} / {len(plan["stages"])}</dd></div>
<div><dt>本周还可用</dt><dd id="remaining">{weekly}</dd></div>
<div><dt>{"已知部分剩余" if report["unknown"] else "剩余单元工时"}</dt><dd>{work}</dd></div>
<div><dt>预计学习周期</dt><dd>{span}</dd></div></dl></section>
<div class="layout"><div class="main-column">
<section class="card today"><div class="bar"><h2>{_icon("target")} {mode}</h2>
{f'<em>{_icon("clock")} {duration}</em>' if duration else ""}</div>
<p id="position">{_icon("pin")}<span>{escape(nav["position"])}</span></p>
<h3 id="next-step">{escape(nav["current"])}</h3>
{feedback}
<p id="action">{escape(nav["action"])}</p>
{_fact("通过条件", nav["check"])}
{hint}{resource}
{_feedback(nav, time)}
<noscript>需要在浏览器中允许本页脚本才能处理反馈。可直接将自检结果、卡点或时间变化告诉学习导航助手。</noscript>
</section>{_adaptation(report)}{_choices(nav)}
</div><aside><section class="card path"><h2>{_icon("path")} 学习路径</h2>
<ol id="route">{_path(plan, report, nav)}</ol>{_archive(plan.get("archivedStages", []))}</section>
<section class="card calendar"><h2>{_icon("clock")} 时间安排</h2>
{_ledger(time)}{_budget(plan, report, include_ledger=False)}{session}{_reservations(plan, time)}
{suggestion}{_deadline(report)}{_checks(report)}
<small>单元工时按当前进度估算，额外补练和独立验收另计。</small></section></aside></div>
<footer>本页为导出时的计划。反馈每次只记录一项，页面关闭后未下载的内容将丢失。保存计划后请重新生成地图。</footer>
</main><script>{script}</script></body></html>'''


# A small topographic map drawn entirely from SVG paths. No downloaded assets.
ART = '''<svg class="art" viewBox="0 0 420 260" fill="none" aria-hidden="true">
 <defs><pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse">
 <circle cx="8" cy="8" r="1" fill="#7fb8c4" opacity=".28"/></pattern></defs>
 <path fill="url(#dots)" d="M15 0h405v260H15z"/>
 <g stroke="#47b5ab" stroke-width="1" opacity=".35">''' + "".join(
    f'<path transform="translate({x * 6} {x * 10})" d="M-35 276C99 278 131 246 115 186S107 77 200 74 243-15 333-22 408-7 450-86"/>'
    for x in range(-6, 14)
) + '''</g>
 <path d="M54 229C133 223 88 112 173 139S216 216 280 177 228 73 320 62"
  stroke="#6fedce" stroke-width="2.5" stroke-dasharray="1 7" stroke-linecap="round"/>
 <g stroke="#81ebd5" stroke-width="3" fill="#10364b">
 <circle cx="173" cy="139" r="6"/><circle cx="280" cy="177" r="6"/>
 <circle cx="320" cy="62" r="17" stroke-width="1"/><circle cx="320" cy="62" r="7" fill="#7bedce"/></g>
 <path d="M320 55v-31q9-6 17 0t16 0v19q-8 6-16 0t-17 0" fill="#7bedce" stroke="#7bedce" stroke-width="2"/>
</svg>'''


STYLE = """
*{box-sizing:border-box}
[hidden]{display:none!important}
:root{--ink:#112f44;--green:#067667;--gray:#536d7c;--border:#dce8e9;--sea:#e5f7f2}
body{font:15px/1.65 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;color:var(--ink);margin:0;background:#f4f8f9;
  overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
main{width:min(1100px,92%);margin:auto}
h1,h2,h3,p,dl,dd,ul,ol{margin:0}
ol,ul{list-style:none;padding:0}
button,input{font:inherit;color:inherit}
button,.resource{display:inline-flex;gap:7px;align-items:center;justify-content:center;font-size:14px;font-weight:600;
  min-height:42px;border-radius:11px;cursor:pointer;line-height:1.4;text-decoration:none}
button{background:white;border:1px solid #cbdcdf;padding:10px 16px}
button:disabled{opacity:.55;cursor:default}
button:hover{border-color:var(--green);color:var(--green)}
.primary{color:white;background:var(--green);border-color:var(--green)}
.primary:hover{background:#005a50;color:white}
button[aria-expanded=true]{box-shadow:0 0 0 3px #aeeadf}
:focus-visible{outline:3px solid #3275a1;outline-offset:3px}
small,footer{font-size:13px;color:var(--gray)}
.icon{width:18px;height:18px;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round;stroke-width:1.8;flex:none}
header,.tools,.brand,h2,.bar,.hero small,em,.actions,#position{display:flex;align-items:center;gap:10px}
header,.bar{justify-content:space-between}
header{padding:22px 0}
.brand{font-weight:700;font-size:17px}
.brand span{background:var(--green);color:white;border-radius:11px;width:35px;height:35px;display:grid;place-items:center}
.brand svg{width:24px;height:24px}
.brand i{width:1px;height:16px;transform:rotate(18deg);background:#abc2c8;margin:0 5px}
.tools small{margin-right:7px}
.tools button{background:transparent;min-height:36px;padding:8px 12px}
.hero{position:relative;isolation:isolate;overflow:hidden;background:linear-gradient(114deg,#0d283d 32%,#104355 92%);
  color:white;border-radius:22px;padding:28px 36px}
.hero-text,.hero dl{width:75%}
.hero small,dl div:first-child dd{color:#80ecd1}
.hero small{font-weight:650;letter-spacing:.08em}
h1{font-size:clamp(24px,2.7vw,34px);line-height:1.35;margin:8px 0 6px}
.hero p{color:#d0e8ea}
.art{position:absolute;width:39%;height:auto;z-index:-1;right:-1%;top:0}
dl{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:24px}
dt{font-size:13px;color:#bfd6dc}
dd{font-size:clamp(17px,1.8vw,22px);font-weight:620;line-height:1.4;margin-top:3px}
.layout{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:24px;margin:24px 0 30px}
.card{background:white;border-radius:18px;padding:24px 26px;border:1px solid var(--border);box-shadow:0 3px 8px #11384d03}
.card+.card{margin-top:22px}
.today{background:linear-gradient(142deg,#f4fcf9,white 42%);border-color:#a5d7ce;box-shadow:0 8px 24px #006c6507}
h2{font-size:18px}
h2 svg{color:var(--green)}
h3,.row{font-size:17px;line-height:1.5}
em{display:inline-flex;font-style:normal;font-size:12px;font-weight:600;color:var(--green);background:var(--sea);
  gap:5px;padding:3px 9px;border-radius:7px;vertical-align:middle;white-space:nowrap}
.bar em{font-size:14px}
#position{font-size:14px;color:var(--gray);margin-top:18px;gap:6px;align-items:start}
#position svg{margin-top:3px;width:16px;height:16px}
#next-step{margin:6px 0 8px;font-size:clamp(20px,2.2vw,25px);line-height:1.4}
p.fact{margin-top:10px;font-size:14px}
.fact b{margin-right:10px;color:var(--green)}
.load{font-size:14px;color:var(--gray);margin-top:10px}
#action+.fact{padding:12px 16px;background:#ecf8f4;border-radius:10px;margin-top:16px;font-size:15px}
.resource{color:var(--green);margin-top:6px}
.resource:hover{text-decoration:underline;text-underline-offset:3px}
.resource svg:last-child{width:14px}
.actions{flex-wrap:wrap;gap:9px;margin-top:14px}
.today>.actions,.choice details,.slots,#deadline,.detail,form,#result,#archive{border-top:1px solid var(--border);padding-top:16px}
.today>.actions button{flex:1 0 auto}
#window{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;color:var(--gray);
  font-size:14px;margin-top:10px}
#window b{color:var(--ink)}
#window span:before{content:" · "}
#window button{min-height:36px;font-size:13px;padding:7px 10px;color:var(--green)}
#ledger{margin:16px 0;padding:12px 14px;border-radius:10px;background:#f1f7f8;color:var(--gray);font-size:13px}
#ledger .allocation{font-size:15px;color:var(--ink);margin-bottom:4px}
#recovery{font-weight:600;color:#92420b;font-size:14px;margin:0 0 6px}
#adaptation ol{counter-reset:choice;margin:16px 0}
#adaptation li{position:relative;padding-left:37px;counter-increment:choice}
#adaptation li:before{content:counter(choice);position:absolute;top:0;left:0;background:var(--sea);
  color:var(--green);border-radius:50%;width:26px;height:26px;font-size:13px;font-weight:650;display:grid;place-items:center}
#adaptation li p{margin-top:3px}
.choice h3,.calendar>p{margin-top:14px}
.choice p,.hint,.calendar,.fact,.detail{font-size:14px;color:#3a5565}
.choice p{margin-top:6px}
.choice details,.slots,#deadline,#archive{margin-top:16px}
.choice li{margin-top:12px}
.choice em{margin-right:8px}
.choice ul,.slots p,#archive ul,.slots li{padding:5px 0}
.allocation,.slots li{display:flex;justify-content:space-between;gap:5px;flex-wrap:wrap}
.allocation b{color:var(--green)}
.calendar small{display:block;margin-top:14px}
.warning b,#error,#import-error{color:#a12c07}
#import-error:not(:empty){padding:0 0 12px}
#route{margin-top:22px}
#route li{position:relative;padding-left:43px}
#route li+li{margin-top:19px}
#route li:not(:last-child):before{content:"";position:absolute;top:35px;left:14px;bottom:-13px;border-left:2px solid #dce9eb}
#route li.passed:before{border-color:#45ac9d}
.marker{display:grid;place-items:center;position:absolute;top:0;left:0;width:30px;height:30px;border-radius:50%;
  font-size:12px;font-weight:650;color:var(--gray);background:#eff4f5}
.active .marker{box-shadow:0 0 0 4px #d9f2ed}
.active .marker,.passed .marker{background:var(--green);color:white}
summary{display:block;cursor:pointer;position:relative;padding-right:21px;font-weight:600;font-size:14px}
summary::-webkit-details-marker{display:none}
summary:hover,.active>details>summary strong{color:var(--green)}
summary:after{content:"";width:7px;height:7px;position:absolute;right:3px;top:8px;
  border:solid #698491;border-width:0 1.6px 1.6px 0;transform:rotate(45deg)}
details[open]>summary:after{top:11px;transform:rotate(225deg)}
summary strong{font-size:16px;line-height:1.8}
.meta{display:flex;align-items:center;gap:4px 9px;flex-wrap:wrap;font-size:13px;color:var(--gray);margin-top:4px;font-weight:400}
#route li:not(.active,.passed) em{color:var(--gray);background:#f0f4f6}
.detail{margin:10px 0 0;padding-top:7px}
.point{display:flex;gap:10px;align-items:baseline;padding:5px 0}
.point small{flex:none;color:var(--gray)}
.point.now,.point.now small,.point.complete small{color:var(--green);font-weight:650}
.point.now small{background:var(--sea);padding:0 5px;border-radius:4px;margin-left:-5px}
.topic[open]{margin-bottom:10px}
.topic>summary:after{top:11px}
.topic[open]>summary:after{top:14px}
.detail .resource{min-height:32px}
form,#result{margin-top:16px}
form label{display:block;font-size:14px;font-weight:600;margin-top:12px}
input:not([type=checkbox]){width:100%;border:1px solid #adc7cb;border-radius:9px;background:white;padding:10px;margin:6px 0;font-size:16px}
#confirmation{display:flex;gap:8px;align-items:center}
input[type=checkbox]{width:18px;height:18px;accent-color:var(--green);flex:none}
.fields{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}
#result p,#error:not(:empty){margin-top:10px}
#result em{margin-left:6px}
#download-status:not(:empty){display:block;margin-top:10px}
footer{border-top:1px solid var(--border);padding:18px 0 40px}
@media(max-width:1090px) and (min-width:891px),(max-width:650px){
  .today>.actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
  .today>.actions button:last-child:nth-child(odd){grid-column:1/-1}
}
@media(max-width:890px){
  .layout{grid-template-columns:1fr;gap:18px;margin:18px 0}
  .card+.card{margin-top:18px}
}
@media(max-width:650px){
  main{width:calc(100% - 28px)}
  header{padding:16px 0}
  .brand{gap:6px;font-size:14px}
  .brand span{width:28px;height:28px;border-radius:9px}
  .brand svg{width:19px;height:19px}
  .brand i{margin:0 3px}
  .tools small,.tools svg{display:none}
  .tools button{font-size:13px;padding:7px 10px}
  .hero{padding:20px;border-radius:16px}
  .hero-text,.hero dl{width:100%}
  .art{width:58%;opacity:.22;top:-15px}
  dl{grid-template-columns:repeat(2,1fr);margin-top:18px}
  .card{padding:18px}
  #position{margin-top:12px}
  h2{font-size:17px}
  .actions{gap:6px}
  .today>.actions button{font-size:14px;padding:9px}
  .today>.actions svg{display:none}
  #window span{display:block;font-size:13px}
  #window span:before{content:none}
  .fields{grid-template-columns:1fr;gap:0}
  #route li{padding-left:38px}
}
@media print{
  body{background:white}
  main{width:100%}
  .actions,.art,.tools,form,#result,footer{display:none}
  .layout{display:block}
  .card{box-shadow:none;margin-top:10px}
  #route li{break-inside:avoid}
  .hero,.hero p,.hero small,dt,dl div:first-child dd{background:white;color:var(--ink)}
}
"""


SCRIPT = r"""
(()=>{
  'use strict';
  const el = key => document.getElementById(key);
  const buttons = [...document.querySelectorAll('[data-action]')];
  const base = {schema:'l01-feedback-v1', sourceSha256:context.sourceSha256,
                stage: context.stage, unit:context.unit};
  const allowed = a => a === 'time' || a === 'progress' && context.stage !== null ||
                       a === 'close-slot' && context.slots.length > 0 || a === 'mastered' && context.canMaster ||
                       a === 'blocked' && context.canBlock || a === 'prepared' && context.canPrepare;
  const minutes = n => Number.isInteger(n) && n >= 1 && n <= 1440;
  const sum = slots => slots.reduce((total, n) => total + n, 0);
  const has = (obj, field) => Object.prototype.hasOwnProperty.call(obj, field);
  const used = context.spentMinutes + context.closedMinutes;
  let current, draft, reading = 0;

  // Keep the estimate separate from actual time. The plan file is authoritative after a save.
  function budget(hours) {
    const current = !hours ? 0 : context.override ?? hours;
    return Math.floor(Number((60 * current).toPrecision(15)));
  }

  function readTime() {
    const settings = {weeklyHours:el('weekly').valueAsNumber, sessionMinutes:el('session').valueAsNumber};
    const text = el('slots').value.trim();
    const slots = !text ? [] : /^\d{1,4}(?:\s*[,，]\s*\d{1,4})*$/.test(text) ?
      text.split(/[,，]/).map(Number) : null;
    if(!slots || slots.join() !== context.plannedSlots.join()) settings.slots = slots;
    return settings;
  }

  function timeSummary(obj) {
    const cap = budget(obj.weeklyHours);
    const slots = obj.slots ?? context.plannedSlots;
    const available = slots.length ? Math.min(sum(slots), cap) : cap;
    const remaining = Math.max(0, available - used);
    return '本周预算 ' + cap + ' 分钟。' +
      (slots.length ? '共 ' + slots.length + ' 段，合计 ' + sum(slots) + ' 分钟。' : '') +
      (used ? '已用 ' + context.spentMinutes + ' 分钟，已放弃 ' + context.closedMinutes + ' 分钟。' : '') +
      '还可用 ' + remaining + ' 分钟。';
  }

  function check(obj) {
    if(!obj || typeof obj !== 'object' || obj.schema !== base.schema) return '请选择学习导航导出的反馈 JSON。';
    if(obj.sourceSha256 !== base.sourceSha256) return '反馈和地图的计划版本不同，请重新导出。';
    if(obj.stage !== base.stage || obj.unit !== base.unit) return '当前阶段或单元与反馈不一致。';
    if(!allowed(obj.action)) return '当前步骤不支持这种反馈。';
    const allowedKeys = [...Object.keys(base), 'action', 'note'];
    if(obj.action === 'time') {
      allowedKeys.push('weeklyHours', 'sessionMinutes', 'slots');
      if(obj.note !== '' || !Number.isFinite(obj.weeklyHours) || obj.weeklyHours < 0 ||
         obj.weeklyHours > 168 || !minutes(obj.sessionMinutes))
        return '每周时间请填 0 至 168 小时，单次时长请填 1 至 1440 的整数分钟。';
      if(has(obj, 'slots')) {
        if(!Array.isArray(obj.slots) || obj.slots.length > 168 || !obj.slots.every(minutes))
          return '请用逗号分隔时段，每段填 1 至 1440 的整数分钟，最多 168 段。';
        const cap = budget(obj.weeklyHours);
        if(sum(obj.slots) > cap) return '时段合计超过本周预算 ' + cap + ' 分钟，请核对例外周和常规时间。';
      }
    } else if(obj.action === 'close-slot') {
      if(obj.note !== '') return '结束时段时请将说明留空。';
    } else {
      allowedKeys.push('spentMinutes');
      const progress = obj.action === 'progress';
      if((progress || has(obj, 'spentMinutes')) && !minutes(obj.spentMinutes))
        return '本次实际用时请填 1 至 1440 的整数分钟。';
      if(obj.action === 'mastered' && obj.spentMinutes < context.requiresMinutes)
        return '此项需要连续 ' + context.requiresMinutes + ' 分钟。请核对实际用时，尚未完成可选“只记用时”。';
      if(typeof obj.note !== 'string' || !progress && !obj.note || obj.note.trim() !== obj.note ||
         Array.from(obj.note).length > 240 || /[\x00-\x1f\x7f\u0085\u2028\u2029\ud800-\udfff]/u.test(obj.note))
        return '请填写不超过 240 字的单行说明，去除首尾空格和特殊控制字符。';
    }
    if(Object.keys(obj).some(key => !allowedKeys.includes(key))) return '反馈含有额外字段。';
    return '';
  }

  function reset() {
    ++reading;
    draft = null;
    el('feedback').reset();
    el('feedback').hidden = el('result').hidden = true;
    el('error').textContent = el('import-error').textContent = el('download-status').textContent = '';
    el('evidence').textContent = el('effect').textContent = '';
    buttons.forEach(b => { b.disabled = false; b.setAttribute('aria-expanded', 'false'); });
  }

  function showBudget() {
    const obj = {...base, action:'time', note:'', ...readTime()};
    el('slot-total').textContent = check(obj) || timeSummary(obj);
  }

  function open(button) {
    reset();
    current = button.dataset.action;
    const time = current === 'time', mastered = current === 'mastered';
    const progress = current === 'progress', close = current === 'close-slot';
    button.setAttribute('aria-expanded','true');
    el('form-title').textContent = {
      time:'调整学习时间', 'close-slot':'提前结束本段', progress:'只记录用时，保持当前进度',
      prepared:'记录已做的准备', blocked:'先缩小练习范围',
      mastered:base.unit === null ? '确认阶段验收' : '确认本单元已掌握'
    }[current];
    el('spent-label').textContent = '本次实际用时（分钟' + (progress ? '）' : '，选填）');
    el('spent').required = progress;
    el('note').required = !time && !close && !progress;
    el('note-label').textContent = progress ? '下次从哪里接着做？（选填）' :
      current === 'prepared' ? '准备了什么？下次从哪里接着做？' :
      mastered ? '独立完成了什么，结果如何？' : '卡在哪个操作，实际发生了什么？';
    el('help').hidden = current !== 'blocked';
    el('confirmation').hidden = !mastered;
    el('annotation').hidden = time || close;
    el('close-help').hidden = !close;
    if(close) el('close-help').textContent = '将放弃本段剩余的 ' + context.slots[0] +
      ' 分钟，不计入学习用时。如果这段已经学过，请先登记实际用时，再用更新后的地图结束本段。';
    el('settings').hidden = !time;
    el('weekly').value = context.weeklyHours;
    el('session').value = context.sessionMinutes;
    el('slots').value = context.plannedSlots.join(', ');
    if(time) showBudget();
    el('feedback').hidden = false;
    el(time ? 'weekly' : close ? 'preview' : 'spent').focus({preventScroll:true});
    el('feedback').scrollIntoView({block:'nearest'});
  }

  function preview(obj) {
    reset();
    draft = obj;
    current = obj.action;
    let effect;
    if(current === 'time') {
      effect = obj.weeklyHours === 0 ? '计划将暂停。原进度和例外周保留。' :
        '常规每周调整为 ' + obj.weeklyHours + ' 小时。' +
        (context.override !== null ? '本周仍使用原有例外预算。' : '本周按新预算计算。');
      effect += '常规单次可用 ' + obj.sessionMinutes + ' 分钟。';
      if(has(obj,'slots')) {
        effect += obj.slots.length ? '本周时段按顺序为 ' + obj.slots.join('、') + ' 分钟。' : '本周时段安排将清空。';
      }
      effect += timeSummary(obj);
      if(!(obj.slots ?? context.plannedSlots).length) {
        const focus = Math.min(obj.sessionMinutes, budget(obj.weeklyHours) - used);
        if(focus > 0 && context.trial > focus) {
          if(context.shortMinutes && focus >= context.shortMinutes)
            effect += '可先用 ' + context.shortMinutes + ' 分钟做准备。' + context.shortAction;
          else effect += '本次建议时长超出新时段，需要先缩小练习。';
        }
      }
      effect += '请用原计划重算任务和排期。';
    } else if(current === 'close-slot') {
      effect = '将放弃本段剩余的 ' + context.slots[0] + ' 分钟，学习用时和进度不变。' +
        (context.slots.length > 1 ? '下一段可用 ' + context.slots[1] + ' 分钟。' : '本周已没有其他时段。');
    } else if(current === 'progress') {
      effect = '只记录实际用时，单元和阶段进度保持不变。';
    } else if(current === 'prepared') {
      effect = '只记录准备结果，单元和阶段进度保持不变。下次沿用这些材料完成原任务。';
    } else if(current === 'mastered') {
      effect = base.unit === null ? '本阶段将按自检结果记为通过，随后核对下一步。' :
        '只记录当前单元完成，保留其他单元的记录。';
      effect += context.nextHint;
    } else {
      effect = '保留已有进度。以下是当前建议，导入原计划后再根据这次反馈调整练习。';
    }
    if(obj.spentMinutes) {
      const remaining = Math.max(0, context.remainingMinutes - obj.spentMinutes);
      effect += '本次用时 ' + obj.spentMinutes + ' 分钟，本周累计 ' +
        (context.spentMinutes + obj.spentMinutes) + ' 分钟，还可用 ' + remaining + ' 分钟。';
      if(obj.spentMinutes > context.remainingMinutes) effect += '实际用时超出可用时间，请核对记录。';
    } else if(current !== 'time' && current !== 'close-slot') {
      effect += '这次未填实际用时，本周可用时间不变。';
    }
    el('effect').textContent = effect;
    const label = {blocked:'遇到的困难', prepared:'准备记录', mastered:'自检依据', progress:'学习记录'};
    el('evidence').textContent = obj.note ? label[current] + '　' + obj.note : '';
    el('remedy').hidden = current !== 'blocked';
    buttons.forEach(b => { b.disabled = true; });
    el('result').hidden = false;
    el('result').focus({preventScroll:true});
    el('result').scrollIntoView({block:'nearest'});
  }

  reset();
  el('settings').addEventListener('input',showBudget);
  el('feedback').addEventListener('input',()=>{ el('error').textContent = ''; });
  buttons.forEach(b => {
    b.setAttribute('aria-controls','feedback');
    b.setAttribute('aria-expanded','false');
    b.addEventListener('click',()=>open(b));
  });
  for(const name of ['cancel','undo']) el(name).addEventListener('click',()=>{
    reset();
    buttons.find(b => b.dataset.action === current).focus();
  });
  el('feedback').addEventListener('submit',event=>{
    event.preventDefault();
    const obj = {...base, action:current, note:''};
    if(current === 'time') {
      Object.assign(obj, readTime());
    } else if(current !== 'close-slot') {
      obj.note = el('note').value.trim();
      const spent = el('spent');
      if(spent.value || spent.validity.badInput) obj.spentMinutes = spent.valueAsNumber;
    }
    const issue = check(obj) || (current === 'mastered' && !el('verified').checked ? '请先完成自检，再勾选确认。' : '');
    if(issue) { el('error').textContent = issue; return; }
    preview(obj);
  });
  el('download').addEventListener('click',()=>{
    if(!draft || check(draft)) return;
    const a = document.createElement('a');
    const url = URL.createObjectURL(new Blob([JSON.stringify(draft,null,2)], {type:'application/json'}));
    a.href = url;
    a.download = 'l01-feedback-' + draft.action + '-' + base.sourceSha256.slice(0,8) + '.json';
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
    el('download-status').textContent = '请在下载目录核对反馈文件。撤销预览不会删除已下载的文件。';
  });

  el('upload').addEventListener('click',()=>el('import').click());
  el('import').addEventListener('change', async event=>{
    const file = event.target.files[0];
    if(!file) return;
    event.target.value = '';
    const turn = ++reading;
    let obj, issue = '无法读取反馈，请检查 JSON 格式、大小及重复字段。';
    if(file.size <= 8192) {
      try {
        const text = await file.text();
        obj = JSON.parse(text);
        // Only arrays of numbers can be nested. Reject duplicate keys before previewing.
        const fields = text.replace(/"(?:[^"\\]|\\.)*"/g, '').split(':').length - 1;
        if(obj && Object.keys(obj).length === fields) issue = check(obj);
      } catch (_) { /* Keep the current feedback untouched on failed imports. */ }
    }
    if(turn !== reading) return;
    if(issue) { el('import-error').textContent = issue; return; }
    preview(obj);
  });
})();
"""
