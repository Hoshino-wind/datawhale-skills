"""End-to-end acceptance of the ZIP's offline guide and JSON feedback, on disposable plans."""
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
NAME = 'datawhale-learning-navigation'
WIDTHS = (320, 390, 768, 1440)
CASES = ('unit', 'stage', 'difficulty', 'short', 'alternative', 'pause', 'prepared',
         'progress', 'spent', 'slots', 'close-slot', 'clear-slots', 'recovery', 'override')
SPENT = {'spent': 25, 'progress': 18, 'prepared': 10, 'recovery': 20}
HIDDEN = ('个人备注保留', '不公开的起点证据', '不公开的复检原文', '不公开的学习反馈')
NOTE = '示例反馈 <img src=x onerror="alert(1)">'
MARKER = '<!-- datawhale-progress:v1'


def sample(case):
    routes = [dict(name='手写工具调用', reason='自己实现可以看清决策依据。', switchWhen='需要平台编排时换路。'),
              dict(name='平台工作流', reason='复用已经开通的平台。', switchWhen='需要自定义工具时换路。')]
    if case == 'alternative':
        routes[0]['requiresMinutes'] = 30
    topics = [dict(name=name, why='判断能否报名', minutes=45, action='用两组课程编号查余位',
                   check='有余位才建议报名', rescue='先单测查询函数', resume='能核对一个课程编号的结果',
                   shortMinutes=10, shortAction='先手写一组输入和输出', shortCheck='能独立判断满员')
              for name in ('准备输入', '核对工具返回')]
    first = dict(id='C20', units=1, completedUnits=1, actualHours=3, passed=True,
                 review='verified', reviewHistory=[dict(date='2026-01-01', result='verified', note=HIDDEN[2])],
                 feedbackHistory=[dict(date='2026-01-01', action='mastered', unit=1, note=HIDDEN[3])])
    second = dict(id='C30', units=2, completedUnits=2 if case == 'stage' else 1, actualHours=None,
                  passed=False, title='手写一个助手', outcome='换两组返回仍能解释结果',
                  resource='https://example.org/lesson', topics=topics)
    data = dict(planId='sample-' + case, goal='查余位 </script><img src=x>', success='换数据后建议正确',
                startingPoint='能调用模型', evidence={'C01': HIDDEN[1]}, weeklyHours=5, sessionMinutes=15 if case == "prepared" else 45,
                routes=routes, stages=[first, second])
    if case == 'progress':
        second['completedUnits'] = 2
    if case == 'spent':
        data.update(weeklyHours=0.5)
        topics[1].update(minutes=25, requiresMinutes=25)
    if case == 'slots':
        data.update(deadlineWeeks=1, sessionMinutes=60)
        second.update(completedUnits=0, hoursPerUnit=[1, 1])
        for topic in topics:
            topic.update(minutes=50, requiresMinutes=50)
    if case in ('close-slot', 'clear-slots'):
        data.update(weekSlots=[10, 60, 40], timeLog=[dict(week=0, kind='study', minutes=3)])
    if case == 'override':
        data.update(weeklyBudgets=[1], weekSlots=[30, 30])
    if case == 'recovery':
        data.update(deadlineWeeks=1)
        second['feedbackHistory'] = [dict(date='2026-01-01', unit=2, action='blocked', note=HIDDEN[3] + text)
                                     for text in ('一', '二')]
        topics[1]['alternate'] = dict(name='测试教材', section='第 2 节', resource='https://example.org/other',
                                      checkedOn='2026-01-01', requires='能发送请求', target=topics[1]['check'])
    return data


def cli(script, source, *args, stale=False):
    p = subprocess.run([sys.executable, '-B', str(script), str(source), *map(str, args)],
                       cwd=source.parent, text=True, capture_output=True, timeout=10)
    if stale:
        assert p.returncode and '版本' in p.stderr and 'Traceback' not in p.stderr, p.stderr
        return
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def open_guide(page, script, source, filename):
    before = source.read_bytes()
    path = source.with_name(filename)
    report = cli(script, source, '--guide', path)
    assert report['guide'] == str(path) and not report['saved']
    assert source.read_bytes() == before
    html = path.read_text(encoding='utf-8')
    assert all(value not in html for value in (*HIDDEN, '示例反馈', MARKER, 'feedbackHistory', 'reviewHistory'))
    page.goto(path.as_uri())
    expect(page.locator('#goal')).to_have_text(report['navigation']['goal'])
    expect(page.locator('script')).to_have_count(1)
    expect(page.locator('img, iframe')).to_have_count(0)
    expect(page.locator('#next-step')).to_have_text(report['navigation']['current'])
    time = report['time']
    expect(page.locator('#ledger')).to_contain_text(f'已用 {time["spentMinutes"]} 分钟')
    expect(page.locator('#close-slot')).to_have_count(int(bool(time['slots'])))
    if time['slots']:
        expect(page.locator('#window')).to_contain_text(f'本段还剩 {time["slots"][0]} 分钟')
    for opt in report['adaptation']['options']:
        expect(page.locator('#adaptation')).to_contain_text(opt['name'])
        expect(page.locator('#adaptation')).to_contain_text(opt['detail'])
    return report


def check_widths(page, label):
    for width in WIDTHS:
        page.set_viewport_size({'width': width, 'height': 900})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (label, width)


def exercise(page, case, dest):
    if case in ('unit', 'stage', 'spent'):
        action = 'mastered'
        page.locator('#master').click()
        page.locator('#note').fill(NOTE)
        page.locator('#preview').click()
        expect(page.locator('#error')).not_to_be_empty()
        expect(page.locator('#result')).to_be_hidden()
        page.locator('#verified').check()
        if case == 'spent':
            page.locator('#spent').fill('24')
            page.locator('#preview').click()
            expect(page.locator('#error')).to_contain_text('连续 25 分钟')
    elif case == 'prepared':
        action = 'prepared'
        expect(page.locator('#master')).to_have_count(0)
        page.locator('#prepare').click()
        page.locator('#note').fill(NOTE)
    elif case in ('difficulty', 'recovery'):
        action = 'blocked'
        page.locator('#block').click()
        if case == 'difficulty':
            expect(page.locator('#help')).to_contain_text('先单测查询函数')
            expect(page.locator('#help')).to_contain_text('能核对一个课程编号')
        else:
            expect(page.locator('#recovery')).to_contain_text('第 2 次遇阻')
        page.locator('#note').fill(NOTE)
    elif case == 'progress':
        action = 'progress'
        page.locator('#progress').click()
        for invalid in ('', '0', '1.5', '1441'):
            page.locator('#spent').fill(invalid)
            page.locator('#preview').click()
            expect(page.locator('#error')).not_to_be_empty()
    elif case == 'close-slot':
        action = 'close-slot'
        page.locator('#close-slot').click()
        expect(page.locator('#close-help')).to_contain_text('7 分钟')
    else:
        action = 'time'
        page.locator('#time').click()
        page.locator('#session').fill('0')
        page.locator('#preview').click()
        expect(page.locator('#error')).not_to_be_empty()
        page.locator('#session').fill('60' if case == 'slots' else '15')
        page.locator('#weekly').fill({'pause': '0', 'slots': '2'}.get(case, '2.5'))
        if case == 'slots':
            for invalid in ('60,-1', '60,60,1', '60,,20', '10.5', '0', ','.join(['1'] * 169)):
                page.locator('#slots').fill(invalid)
                page.locator('#preview').click()
                expect(page.locator('#error')).not_to_be_empty()
            page.locator('#slots').fill('60,20，20, 20')
            expect(page.locator('#slot-total')).to_contain_text('4 段')
        if case == 'clear-slots':
            page.locator('#slots').fill('')
            expect(page.locator('#slot-total')).to_contain_text('还可用 147 分钟')
        if case == 'override':
            page.locator('#slots').fill('35, 30')
            page.locator('#preview').click()
            expect(page.locator('#error')).to_contain_text('60 分钟')
            page.locator('#slots').fill('30,30')
    if case in SPENT:
        page.locator('#spent').fill(str(SPENT[case]))
    check_widths(page, case + '/form')
    page.locator('#preview').click()
    expect(page.locator('#result')).to_be_visible()
    has_note = action in ('mastered', 'prepared', 'blocked')
    if has_note:
        expect(page.locator('#evidence')).to_contain_text(NOTE)
        expect(page.locator('#result img')).to_have_count(0)
    if case in SPENT:
        expect(page.locator('#effect')).to_contain_text(f'本次用时 {SPENT[case]} 分钟')
    if case == 'spent':
        expect(page.locator('#effect')).to_contain_text('还可用 5 分钟')
    with page.expect_download() as download:
        page.locator('#download').click()
    download.value.save_as(dest)
    data = json.loads(dest.read_text(encoding='utf-8'))
    assert data['schema'] == 'l01-feedback-v1' and data['action'] == action
    assert data['stage'] == 'C30' and data['unit'] == {'stage': None, 'progress': None, 'slots': 1}.get(case, 2)
    assert data['note'] == (NOTE if has_note else '')
    assert data.get('spentMinutes') == SPENT.get(case)
    assert data.get('slots') == {'slots': [60, 20, 20, 20], 'clear-slots': []}.get(case)
    page.locator('#undo').click()
    expect(page.locator('#result')).to_be_hidden()
    if case in ('progress', 'close-slot', 'slots'):
        bad = [{**data, 'passed': True}, {**data, 'spentMinutes': False}, {**data, 'slots': [0]}]
        for obj in bad:
            page.locator('#import').set_input_files(dict(name='bad.json', mimeType='application/json',
                                                         buffer=json.dumps(obj).encode('utf-8')))
            expect(page.locator('#import-error')).not_to_be_empty()
            expect(page.locator('#result')).to_be_hidden()
    page.locator('#import').set_input_files(dest)
    expect(page.locator('#result')).to_be_visible()
    expect(page.locator('img')).to_have_count(0)
    check_widths(page, case + '/preview')
    page.locator('#undo').click()
    expect(page.locator('#result')).to_be_hidden()
    return data


def check_saved(case, stored, report, page):
    stage = stored['stages'][1]
    nav, time = report['navigation'], report['time']
    if case in SPENT:
        assert time['spentMinutes'] == SPENT[case]
    if case in ('unit', 'stage', 'difficulty'):
        assert stage['feedbackHistory'][-1]['note'] == NOTE
    if case in ('unit', 'spent'):
        assert stage['completedUnits'] == 2 and not stage['passed']
        assert nav['mode'] == 'check' and nav['unit'] is None
        if case == 'spent':
            assert time['remainingMinutes'] == nav['focusMinutes'] == 5
            expect(page.locator('#remaining')).to_have_text('5 分钟')
    elif case == 'stage':
        assert stage['passed'] and stage['review'] == 'verified' and nav['mode'] == 'done'
    elif case == 'prepared':
        assert stage['completedUnits'] == 1 and not stage['passed']
        assert nav['unit'] == 2 and nav['canMaster'] and not nav['canPrepare']
        assert nav['minutes'] == 15 and '沿用' in nav['action']
    elif case == 'difficulty':
        assert stage['completedUnits'] == 1 and nav['mode'] == 'practice' and nav['unit'] == 2
        assert nav['action'] == '先单测查询函数'
    elif case == 'progress':
        assert stage['completedUnits'] == 2 and not stage['passed']
        assert time['remainingMinutes'] == 282 and nav['mode'] == 'check'
    elif case == 'slots':
        assert time['slots'] == [60, 20, 20, 20] and nav['focusMinutes'] == 60
        assert report['timingGuard']['unit'] == 2
        expect(page.locator('#adaptation li')).to_have_count(3)
        expect(page.locator('#reservations li')).to_have_count(1)
        expect(page.locator('#reservations')).to_contain_text('连续 50 分钟')
    elif case == 'close-slot':
        assert time['slots'] == [60, 40] and nav['focusMinutes'] == 60
        assert time['closedMinutes'] == 7 and time['spentMinutes'] == 3
        assert stage['completedUnits'] == 1
    elif case == 'clear-slots':
        assert time['slots'] == [] and time['remainingMinutes'] == 147
    elif case == 'override':
        assert time['slots'] == [30, 30] and time['budgetMinutes'] == 60
        assert nav['focusMinutes'] == 30
    elif case == 'recovery':
        assert stage['completedUnits'] == 1 and nav['mode'] == 'practice'
        expect(page.locator('#recovery')).to_contain_text('第 3 次遇阻')
        expect(page.locator('.today a')).to_have_attribute('href', 'https://example.org/other')
        expect(page.locator('#action')).to_contain_text('测试教材')
    else:
        assert stored['sessionMinutes'] == 15 and stored['weeklyHours'] == (0 if case == 'pause' else 2.5)
        assert stage['completedUnits'] == 1 and not nav['canMaster']
        if case == 'short':
            assert nav['minutes'] == 10 and nav['action'] == '先手写一组输入和输出'
        elif case == 'alternative':
            assert nav['route'] == '平台工作流' and stored['routes'][0]['name'] == '手写工具调用'
        else:
            assert nav['mode'] == 'paused' and nav['minutes'] is None


def run_case(page, script, folder, case):
    folder.mkdir()
    source = folder / 'plan.md'
    data = sample(case)
    original = ('# 示例计划\n' + HIDDEN[0] + '\n' + MARKER + '\n'
                + json.dumps(data, ensure_ascii=False) + '\n-->\n').encode('utf-8')
    source.write_bytes(original)
    report = open_guide(page, script, source, 'initial.html')
    expect(page.locator('#route [aria-current=step]')).to_have_attribute('data-stage', 'C30')
    page.locator('.comparison summary').click()
    expect(page.locator('.comparison')).to_contain_text('平台工作流')
    page.locator('.topic summary').last.click()
    expect(page.locator('.topic[open]')).to_contain_text('判断能否报名')
    check_widths(page, case)
    page.set_viewport_size({'width': WIDTHS[CASES.index(case) % len(WIDTHS)], 'height': 900})
    dest = folder / 'feedback.json'
    feedback = exercise(page, case, dest)
    revision = hashlib.sha256(original).hexdigest()
    assert feedback['sourceSha256'] == report['sourceSha256'] == revision
    preview = cli(script, source, '--feedback', dest)
    assert not preview['saved'] and source.read_bytes() == original and not list(folder.glob('*.bak'))
    saved = cli(script, source, '--feedback', dest, '--expect-sha256', revision, '--save')
    assert saved['saved'] and Path(saved['backup']).read_bytes() == original
    updated = source.read_bytes()
    assert hashlib.sha256(updated).hexdigest() == saved['savedSha256']
    text = updated.decode('utf-8')
    assert all(value in text for value in HIDDEN)
    stored = json.loads(text.split(MARKER)[1].strip().splitlines()[0])
    reread = open_guide(page, script, source, 'updated.html')
    nav = reread['navigation']
    assert nav == preview['navigation'] == saved['navigation']
    assert preview['time'] == saved['time'] == reread['time']
    check_saved(case, stored, reread, page)
    check_widths(page, case + '/updated')
    page.locator('#import').set_input_files(dest)
    expect(page.locator('#import-error')).to_contain_text('版本')
    expect(page.locator('#result')).to_be_hidden()
    cli(script, source, '--feedback', dest, '--save', stale=True)
    assert source.read_bytes() == updated and len(list(folder.glob('*.bak'))) == 1


def check():
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        folder = Path(tmp)
        with zipfile.ZipFile(ROOT / 'dist' / (NAME + '.zip')) as archive:
            archive.extractall(folder)
        script = folder / NAME / 'scripts/plan.py'
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(offline=True, accept_downloads=True)
        page.set_default_timeout(3500)
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
        page.on('request', lambda req: errors.append(req.url) if req.url.startswith(('https:', 'http:')) else None)
        for case in CASES:
            run_case(page, script, folder / case, case)
            assert not errors, (case, errors)
        browser.close()
    print(f'解压版交互导航已通过 {len(CASES)} 个反馈场景、{len(WIDTHS)} 种宽度的离线检查。')


if __name__ == '__main__':
    check()
