"""Offline browser tests with synthetic Markdown plans and Playwright Chromium."""
import json
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "datawhale-learning-navigation/scripts"))
import plan

PAGE = (ROOT / "ai-learning-plan.html").as_uri()


def fixture():
    stages = [dict(id=k, units=n, completedUnits=0, actualHours=None, passed=False)
              for k, n in plan.SAMPLE]
    initial = dict(planId="agent-algo-6", weeklyHours=4, stages=stages, weekTasks=[])
    md = ("# 测试专用六阶段计划\n\n## 计划总览\n\n"
          + "\n".join(f"| {i} | {s['id']} | {s['units']} 单元 |" for i, s in enumerate(stages, 1))
          + "\n\n## 进度记录\n\n" + plan.MARKER + "\n{}\n-->\n")
    return initial, plan.render(md, initial)


def upload(page, content):
    page.locator("#planFile").set_input_files(
        {"name": "test.md", "mimeType": "text/markdown", "buffer": content.encode()})
    expect(page.locator("#openPlan")).to_be_enabled()


def export(page):
    with page.expect_download() as download:
        page.locator("#exportPlan").click()
    return Path(download.value.path()).read_bytes().decode()


def change(field, text):
    field.fill(str(text))
    field.press("Enter")


def weeks_text(pair):
    low, high = pair
    return f"{low} 周" if low == high else f"{low}–{high} 周"


def check_map(page, data):
    result = plan.estimate(data)
    steps = page.locator("#routeMap button")
    expect(steps).to_have_count(6)
    active = page.locator('#routeMap [aria-current="step"]')
    if result["nextStep"]:
        expect(active).to_have_count(1)
        index = next(i for i, s in enumerate(data["stages"]) if not s["passed"])
        expect(steps.nth(index)).to_have_attribute("aria-current", "step")
    else:
        expect(active).to_have_count(0)
        expect(page.locator("#nextStage")).to_be_hidden()
    for i, row in enumerate(result["stages"]):
        visible = row["remainingUnits"] and row["endWeek"]
        expected = "约第 " + weeks_text(row["endWeek"]) if visible else ""
        expect(steps.nth(i).locator("em")).to_have_text(expected)
    if result["paused"]:
        expect(page.locator("#remainingSummary")).to_contain_text("暂停")
    elif result["scheduledWeeks"][1]:
        expect(page.locator("#remainingSummary")).to_contain_text(weeks_text(result["scheduledWeeks"]))
    if result["deadline"] and result["nextStep"]:
        expect(page.locator("#deadline")).to_contain_text(result["deadline"]["status"])
    expect(page.locator("[data-hours-label]")).to_have_text(str(result["thisWeekHours"]))


def check(context):
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(5000)
    page.goto(PAGE)
    initial, md = fixture()
    text = plan.render(md + "\n备注，演示保留 $& 和 <em> 标签。\n", initial).replace("\n", "\r\n")
    upload(page, text)
    expect(page.locator("#exportPlan")).to_have_text("导出计划副本")
    # 46 units * 3–5 hours, rounded once. The first 16 form the Agent track.
    expect(page.locator("#totalWeeks")).to_have_text("35–58 周")
    expect(page.locator("#agentWeeks")).to_have_text("12–20 周")
    expect(page.locator(".nav-cta")).to_have_attribute("href", "#week")
    check_map(page, initial)
    for hours in [*range(3, 11), 2.5, 12, 168, 0, 4]:
        change(page.locator("#customHours"), hours)
        expected = plan.estimate(plan.revised(initial, weekly=hours))["scheduledWeeks"]
        if expected:
            expect(page.locator("#totalWeeks")).to_have_text(weeks_text(expected))
        else:
            expect(page.locator("#totalWeeks")).to_contain_text("暂停")
    page.locator("#expandAll").click()
    expect(page.locator(".stage.open")).to_have_count(6)
    page.locator("#expandAll").click()
    expect(page.locator(".stage.open")).to_have_count(0)
    page.locator(".stage-head").first.click()
    expect(page.locator('[data-done="1"]')).to_be_disabled()
    units = page.locator(".completed-units").first
    elapsed = page.locator(".actual-hours").first
    units.select_option("1")
    expect(page.locator(".nav-cta")).to_have_attribute("href", "#progress")
    change(elapsed, 8)
    for correction in ("5", ""):
        page.once("dialog", lambda dialog: dialog.dismiss())
        change(elapsed, correction)
        expect(elapsed).to_have_value("8")
    units.select_option("2")
    expect(page.locator(".remaining").first).to_contain_text("4–10 周")
    expect(page.locator(".remaining").first).to_contain_text("仅 1 个样本，每单元暂估 3–8 小时")
    change(elapsed, 5)
    expect(elapsed).to_have_value("")
    page.locator(".task").first.click()
    copy = export(page)
    updated = plan.read_plan(copy)
    assert updated["weekTasks"] == ["t1"]
    assert updated["stages"][0]["sample"] == {"units": 1, "hours": 8}
    assert plan.estimate(updated)["stages"][0]["weeks"] == [4, 10]
    for pattern in (plan.BLOCK, plan.SNAPSHOT):
        copy, text = pattern.sub("", copy), pattern.sub("", text)
    assert copy == text, "正文或手写备注被修改"
    # Feed a Python update back to the page and check the round trip.
    new = plan.revised(updated, stage="C01", completed=7, hours=34)
    upload(page, plan.render(md, new))
    page.locator("#useFile").click()
    expect(page.locator(".unit-summary").first).to_contain_text("待验收")
    check_map(page, new)
    expect(page.locator("#nextTitle")).to_contain_text("实践自检")
    expect(page.locator("#remainingSummary")).to_contain_text("前置阶段的实践验收")
    expect(page.locator("#routeMap em")).to_have_text([""] * 6)
    expect(page.locator("#totalWeeks")).to_have_text("35–58 周")
    page.locator('[data-done="1"]').click()
    expect(page.locator("#nextTitle")).to_contain_text("大模型 API")
    check_map(page, plan.revised(new, stage="C01", passed=True))
    expect(page.locator("#remainingSummary")).not_to_contain_text("前置阶段的实践验收")
    assert plan.read_plan(export(page))["stages"][0]["passed"]
    page.reload()
    expect(page.locator("#navCount")).to_have_text("1 / 6")
    upload(page, md + md)
    expect(page.locator("#fileStatus")).to_contain_text("未打开文件")
    other = context.new_page()
    other.goto(PAGE)
    page.locator('[data-hours="9"]').click()
    other.locator('[data-hours="4"]').click()
    expect(other.locator("#storageWarning")).to_be_visible()
    other.reload()
    expect(other.locator("#hours")).to_have_text("9")
    for width in (320, 390, 768, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    assert not errors, errors


def check_samples_and_extensions(context):
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(5000)
    page.goto(PAGE)
    initial, md = fixture()
    data = plan.revised(initial, weekly=3, stage="C01", done_units=[3])
    data.update(weeklyBudgets=[0, 2.5, 8], deadlineWeeks=55)
    upload(page, plan.render(md, data))
    page.locator("#expandAll").click()
    note = page.locator(".remaining").first
    elapsed = page.locator(".actual-hours").first
    for hours, rate in ((1.5, "3–5"), (3, "3"), (4.25, "4.25"), (5, "5"), (5.75, "3–5.75")):
        change(elapsed, hours)
        data = plan.revised(data, stage="C01", hours=hours)
        expect(note).to_contain_text("仅 1 个样本，每单元暂估 " + rate + " 小时")
        expect(note).to_contain_text("预计还需 " + weeks_text(plan.estimate(data)["stages"][0]["weeks"]))
        check_map(page, data)
        assert plan.read_plan(export(page)) == data

    # Keep the timed sample after another unit is completed, then switch to
    # the new mean without counting the old sample a second time.
    page.locator(".completed-units").first.select_option("1")
    data = plan.revised(data, stage="C01", completed=1)
    expect(note).to_contain_text("已记录 1 个单元，共 5.75 小时")
    expect(note).to_contain_text("每单元暂估 3–5.75 小时")
    check_map(page, data)
    change(elapsed, 12)
    data = plan.revised(data, stage="C01", hours=12)
    expect(note).to_contain_text("平均每单元用时 6 小时")
    expect(note).not_to_contain_text("暂估")
    check_map(page, data)
    assert plan.read_plan(export(page)) == data

    # An incompatible file must not replace the open plan or prompt the
    # learner to merge fixed-page data into a richer plan.
    key = "ai-plan:agent-algo-6:v1"
    original = page.evaluate("k => localStorage.getItem(k)", key)
    for fields in ({"kind": "project"}, {"hoursPerUnit": [2, 4]}, {"targets": ["A", "B"]},
                   {"review": "needs-practice", "reviewHistory": [
                       {"result": "needs-practice", "date": "2026-12-01", "note": "尚未复现"}]},
                   {"skills": ["C01"]}, {"requires": ["C01"]}, {"unitKeys": ["one", "two"]}):
        extra, _ = fixture()
        extra["stages"][1].update(fields)
        upload(page, plan.render(md, extra))
        expect(page.locator("#fileStatus")).to_contain_text("plan.py --map")
        expect(page.locator("#fileConflict")).to_be_hidden()
        assert page.evaluate("k => localStorage.getItem(k)", key) == original
    extra = dict(initial, evidence={"C01": "可独立编写文件读写函数"})
    upload(page, plan.render(md, extra))
    expect(page.locator("#fileStatus")).to_contain_text("plan.py --map")
    assert plan.read_plan(export(page)) == data

    # Even an incompatible previous browser session is protected on edit.
    raw = json.dumps(extra)
    page.evaluate("([k,v]) => localStorage.setItem(k,v)", [key, raw])
    page.reload()
    expect(page.locator("#storageWarning")).to_contain_text("plan.py --map")
    change(page.locator("#customHours"), 8)
    assert page.evaluate("k => localStorage.getItem(k)", key) == raw
    expect(page.locator("#storageWarning")).to_contain_text("不会覆盖原记录")
    assert not errors, errors


def check_nonconsecutive(context):
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(5000)
    page.goto(PAGE)
    initial, md = fixture()
    imported = plan.revised(initial, weekly=3, stage="C30", done_units=[1, 3])
    upload(page, plan.render(md, imported))
    page.locator("#expandAll").click()
    c30 = page.locator('.stage[data-id="3"]')
    c31 = page.locator('.stage[data-id="4"]')
    for index, first in [(1, 0), (3, 1), (4, 5)]:
        first_label = page.locator(f'.stage[data-id="{index}"] .checks label').first
        expect(first_label).to_have_text(f"单元 1 · 第 {first} 章")
    expect(c31).to_contain_text("第 6 章用现成框架开发")
    expect(c30.locator(".unit-summary")).to_contain_text("2/4")
    expect(c30.locator(".remaining")).to_contain_text("第 2 章继续。剩余 2 个单元，预计还需 2–4 周")
    lo, hi = plan.estimate(imported)["scheduledWeeks"]
    expect(page.locator("#remainingSummary")).to_contain_text(f"{lo}–{hi} 周")
    expect(page.locator("#progressSummary")).to_contain_text("2 / 46")
    assert plan.read_plan(export(page)) == imported

    # Advance the contiguous prefix. The third unit folds in automatically and
    # is counted exactly once, even when a sample covered units 1 and 3.
    hours = c30.locator(".actual-hours")
    change(hours, 12)
    imported = plan.revised(imported, stage="C30", hours=12)
    expect(c30.locator(".remaining")).to_contain_text("预计还需 4 周")
    c30.locator(".completed-units").select_option("2")
    expect(c30.locator(".completed-units")).to_have_value("3")
    expect(c30.locator(".remaining")).to_contain_text("已记录 2 个单元")
    imported = plan.revised(imported, stage="C30", done_units=[2])
    assert plan.read_plan(export(page)) == imported

    # Start with only a later unit, then fill the gap using individual checkboxes.
    c31.locator("summary").click()
    c31.locator('[data-unit="2"]').check()
    change(c31.locator(".actual-hours"), 7)
    imported = plan.revised(imported, stage="C31", done_units=[2], hours=7)
    expect(c31.locator(".completed-units")).to_have_value("0")
    expect(c31.locator(".remaining")).to_contain_text("第 5 章继续")
    raw = export(page)
    assert "已提前完成单元 2，从单元 1 继续" in raw
    assert plan.read_plan(raw) == imported
    page.reload()
    page.locator("#expandAll").click()
    c31.locator("summary").click()
    expect(c31.locator('[data-unit="2"]')).to_be_checked()
    page.once("dialog", lambda d: d.dismiss())
    c31.locator('[data-unit="2"]').click()
    expect(c31.locator('[data-unit="2"]')).to_be_checked()
    assert plan.read_plan(export(page)) == imported
    c31.locator('[data-unit="1"]').check()
    imported = plan.revised(imported, stage="C31", completed=1)
    assert plan.read_plan(export(page)) == imported
    expect(c31.locator(".completed-units")).to_have_value("2")
    expect(c31.locator(".done-btn")).to_be_disabled()
    c31.locator('[data-unit="3"]').check()
    expect(c31.locator(".done-btn")).to_be_enabled()
    c31.locator(".done-btn").click()
    page.once("dialog", lambda d: d.accept())
    c31.locator('[data-unit="1"]').uncheck()
    reverted = plan.read_plan(export(page))["stages"][3]
    assert reverted["completedUnits"] == 0 and reverted["extraCompletedUnits"] == [2, 3]
    assert not reverted["passed"] and reverted["actualHours"] is None
    expect(c31.locator(".done-btn")).to_be_disabled()

    page.locator('.stage[data-id="6"] summary').click()
    for width in (320, 390, 768, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        assert page.locator(".unit-list[open]").evaluate_all(
            "(lists) => lists.every(el => el.scrollWidth <= el.clientWidth + 1)")

    # Reject ambiguous input even when nested and escaped fields decode to the same name.
    baseline = plan.read_plan(export(page))
    for malformed in (
        md.replace('"weeklyHours":4', '"weeklyHours":9,"weeklyHours":4'),
        md.replace('"completedUnits":0', r'"completed\u0055nits":3,"completedUnits":0', 1),
        md.replace('"actualHours":null', '"sample":{"hours":6,"hours":5,"units":1},"actualHours":null', 1)
    ):
        assert malformed != md
        upload(page, malformed)
        expect(page.locator("#fileStatus")).to_contain_text("重复")
    for extra in ([1], [3, 2], [3, 3], [8], [True], None):
        malformed = md.replace('"completedUnits":0', '"completedUnits":0,"extraCompletedUnits":' +
                               json.dumps(extra), 1)
        upload(page, malformed)
        expect(page.locator("#fileStatus")).to_contain_text("跳读序号")
    assert plan.read_plan(export(page)) == baseline

    finished = initial
    for k, n in plan.SAMPLE:
        finished = plan.revised(finished, stage=k, completed=n, passed=k != "C30")
    upload(page, plan.render(md, finished))
    page.locator("#useFile").click()
    expect(page.locator("#remainingSummary")).to_contain_text("用时待估")
    raw = export(page)
    assert "还需 0 周" not in raw and "待验收" in raw
    assert plan.read_plan(raw) == finished
    c30.locator(".done-btn").click()
    expect(page.locator("#remainingSummary")).to_contain_text("全部阶段已达标")
    expect(page.locator(".nav-cta")).to_contain_text("回顾成果")
    check_map(page, plan.revised(finished, stage="C30", passed=True))
    assert "还需 0 周" not in export(page)
    assert not errors, errors


def check_saved_progress(context):
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(5000)
    page.goto(PAGE)
    # The earliest page stored only the stage numbers. Those units have been
    # read, but there is no evidence that the practical check has passed yet.
    key = "ai-plan:agent-algo-6:v1"
    legacy = {"ai-plan-hours": 0, "ai-plan-done": [1, "3"], "ai-plan-week": ["t2"]}
    page.evaluate("items => Object.entries(items).forEach(([k,v]) => localStorage.setItem(k, JSON.stringify(v)))", legacy)
    page.reload()
    data, _ = fixture()
    data = plan.revised(data, weekly=0, stage="C01", completed=7)
    data = plan.revised(data, stage="C30", completed=4)
    data["weekTasks"] = ["t2"]
    check_map(page, data)
    expect(page.locator("#fileStatus")).to_contain_text("旧版完成记录")
    assert plan.read_plan(export(page)) == data
    assert page.evaluate("key => localStorage.getItem(key)", key) is None

    # A previous v1 session wins over legacy keys. Keep an earlier unfinished
    # stage visible and withhold dates only after the pending assessment.
    old = plan.revised(data, weekly=4, stage="C01", passed=True)
    old = plan.revised(old, stage="C31", done_units=[2], hours=4.5)
    old.update(weeklyBudgets=[0, 2, 6], deadlineWeeks=60)
    raw = json.dumps(old)
    page.evaluate("([k,v]) => localStorage.setItem(k,v)", [key, raw])
    page.reload()
    check_map(page, old)
    assert page.evaluate("key => localStorage.getItem(key)", key) == raw
    expect(page.locator("#routeMap em").nth(1)).to_contain_text("约第")
    expect(page.locator("#routeMap em").nth(3)).to_be_empty()
    snapshot = export(page)
    assert "前置阶段的实践验收" in snapshot and plan.read_plan(snapshot) == old
    page.locator("#routeMap button").nth(2).click()
    page.locator('[data-done="3"]').click()
    passed = plan.revised(old, stage="C30", passed=True)
    check_map(page, passed)
    expect(page.locator("#routeMap em").nth(3)).to_contain_text("约第")
    assert plan.estimate(old)["scheduledWeeks"] == plan.estimate(passed)["scheduledWeeks"]
    page.reload()
    assert plan.read_plan(export(page)) == passed
    assert not errors, errors


def check_calendar(context):
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(5000)
    page.goto(PAGE)
    data, md = fixture()
    # First two stages passed, next stage read out of order. The map should
    # continue at the first gap even when a timeline filter hides the stage.
    for k, n in plan.SAMPLE[:2]:
        data = plan.revised(data, stage=k, completed=n, passed=True)
    data = plan.revised(data, stage="C30", done_units=[1, 3], hours=7.2)
    data.update(weeklyBudgets=[0, 2.4, 4.8], deadlineWeeks=40)
    upload(page, plan.render(md, data))
    check_map(page, data)
    expect(page.locator("#weekHint")).to_contain_text("暂不安排")
    expect(page.locator(".nav-cta")).to_have_attribute("href", "#pace")
    expect(page.locator("#nextTitle")).to_contain_text("恢复后从第 2 章继续")
    expect(page.locator("#routeMap em").nth(2)).to_have_text("约第 3 周")
    page.locator('[data-filter="algo"]').click()
    page.locator("#nextStage").click()
    expect(page.locator('.stage[data-id="3"]')).to_be_visible()
    expect(page.locator('.stage[data-id="3"] .stage-head')).to_be_focused()
    expect(page.locator('.stage[data-id="3"] .remaining')).to_contain_text("预计还需 3 周")
    page.locator("#routeMap button").nth(5).click()
    expect(page.locator('.stage[data-id="6"] .stage-head')).to_be_focused()
    assert plan.read_plan(export(page)) == data

    page.locator("#budgetTitle").click()
    field = page.locator("#weeklyBudgets")
    expect(field).to_have_value("0, 2.4, 4.8")
    for invalid in ("3,,5", "-1,0", "1,169", "abc", ",".join(["0"] * 105)):
        change(field, invalid)
        expect(page.locator("#budgetError")).to_contain_text("已保留")
        expect(field).to_have_value("0, 2.4, 4.8")
    assert plan.read_plan(export(page)) == data
    for budgets in ([168, 168], [0] * 104, [0.1] * 72, [2.5, 0, 6]):
        data["weeklyBudgets"] = budgets
        change(field, "，".join(str(n) for n in budgets))
        check_map(page, data)
        baseline, _ = fixture()
        baseline["weeklyBudgets"] = budgets
        report = plan.estimate(baseline)
        expect(page.locator("#agentWeeks")).to_have_text(weeks_text(report["stages"][3]["endWeek"]))
        expect(page.locator("#totalWeeks")).to_have_text(weeks_text(report["scheduledWeeks"]))
        raw = export(page)
        assert plan.read_plan(raw) == data and plan.estimate(data)["deadline"]["status"] in raw

    change(page.locator("#customHours"), 0)
    check_map(page, plan.revised(data, weekly=0))
    page.reload()
    page.locator("#budgetTitle").click()
    expect(field).to_have_value("2.5, 0, 6")
    change(page.locator("#customHours"), 4)
    check_map(page, data)
    for width in (320, 390, 768, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        assert page.locator("#routeMap button").evaluate_all(
            "(items) => items.every(el => el.scrollWidth <= el.clientWidth + 1)"), width
    change(field, "")
    del data["weeklyBudgets"]
    check_map(page, data)
    for key, bad in (("weeklyBudgets", [True]), ("weeklyBudgets", [169]), ("weeklyBudgets", [0] * 105),
                     ("weeklyBudgets", None), ("deadlineWeeks", -1), ("deadlineWeeks", False),
                     ("archivedStages", [{"id": "other"}])):
        malformed = md.replace('"weeklyHours":4', '"weeklyHours":4,"' + key + '":' + json.dumps(bad), 1)
        upload(page, malformed)
        expect(page.locator("#fileStatus")).to_contain_text("未打开")
    assert plan.read_plan(export(page)) == data
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as engine:
        browser = engine.chromium.launch()
        check(browser.new_context(offline=True, reduced_motion="reduce"))
        check_samples_and_extensions(browser.new_context(offline=True, reduced_motion="reduce"))
        check_nonconsecutive(browser.new_context(offline=True, reduced_motion="reduce"))
        check_saved_progress(browser.new_context(offline=True, reduced_motion="reduce"))
        check_calendar(browser.new_context(offline=True, reduced_motion="reduce"))
        browser.close()
    print("离线页面、路线地图、单样本估时、扩展记录保护、待验收周次、旧进度接续、跳读进度、逐周排期、期限、自检、备注、重复字段、跨标签页冲突和 4 种宽度检查通过。")
