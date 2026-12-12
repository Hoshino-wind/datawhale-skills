"""Offline acceptance of the packaged HTML exporter. Run after tools/build.py."""
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from test_roadmap import example
from test_plan import document, plan


ROOT = Path(__file__).resolve().parents[1]
NAME = 'datawhale-learning-navigation'


def export(script, data, dest):
    original = document(data).encode()
    source = dest.with_suffix('.md')
    source.write_bytes(original)
    proc = subprocess.run([sys.executable, '-B', str(script), str(source), '--map', str(dest)],
                          check=True, capture_output=True, text=True)
    result = json.loads(proc.stdout)
    assert source.read_bytes() == original and not result['saved']
    assert json.loads(proc.stdout)['map'] == str(dest)
    return result


def check():
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        folder = Path(tmp)
        with zipfile.ZipFile(ROOT / 'dist' / (NAME + '.zip')) as archive:
            archive.extractall(folder)
        script = folder / NAME / 'scripts/plan.py'
        recheck = plan.revised(example(), stage="C20", review="needs-practice", note="只在计划内保存")
        recheck["stages"][0]["targets"] = ["通知问答", "查询工具"]
        recheck["stages"][1]["targets"] = ["查询工具"]
        recheck["stages"][2]["targets"] = ["另一个目标<原型>"]
        experiment = example()
        experiment["stages"][1]["kind"] = "experiment"
        samples = [
            example(), recheck, experiment, dict(example(), weeklyHours=0), dict(example(), weeklyBudgets=[0, 6]),
            plan.revised(example(), stage='C30', completed=4),
            plan.reroute(example(), 'C20,C21,C51=?'), plan.reroute(example(), 'C20'),
            dict(example(), goal='<img src=x onerror=alert(1)>'),
        ]
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(offline=True)
        page.set_default_timeout(3500)
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.on('request', lambda r: errors.append(r.url) if r.url.startswith(('http:', 'https:')) else None)
        for i, data in enumerate(samples):
            dest = folder / f'test-{i}.html'
            result = export(script, data, dest)
            page.goto(dest.as_uri())
            expect(page.locator('#goal')).to_have_text(data['goal'])
            expect(page.locator('img, script, iframe')).to_have_count(0)
            expect(page.locator('#route details')).to_have_count(len(data['stages']))
            active = page.locator('#route [aria-current="step"]')
            if result['nextStep']:
                expect(active).to_have_attribute('data-stage', result['nextStep']['stage'])
                expect(active).to_have_attribute('open', '')
            else:
                expect(active).to_have_count(0)
            if not i:
                expect(page.locator('#next-step')).to_contain_text('第 2 章')
                expect(page.locator('#deadline')).to_contain_text('1–7')
                expect(active.locator('.remaining')).to_contain_text('第 4 章')
            if data is recheck:
                expect(page.locator('#next-step')).to_contain_text('补练卡点')
                expect(page.locator('.calendar')).to_contain_text('共用只计一次')
                assert '只在计划内保存' not in page.content()
            if data is experiment:
                expect(page.locator('#next-step')).to_contain_text('先试做')
            if result['pending']:
                expect(page.locator('#route')).not_to_contain_text('预计第')
            for width in (320, 390, 768, 1440):
                page.set_viewport_size({'width': width, 'height': 900})
                for section in page.locator('details').all():
                    if not section.evaluate('node => node.open'):
                        section.locator('summary').click()
                    expect(section).to_have_attribute('open', '')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (i, width)
                page.locator('#archive summary').click()
                assert not page.locator('#archive').evaluate('node => node.open')
        assert not errors, errors
        browser.close()
    print('解压版地图已通过 9 个场景、4 种宽度的离线交互检查。')


if __name__ == '__main__':
    check()
