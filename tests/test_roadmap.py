"""Exercise read-only map export and safe integration with progress and drafts."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_plan import SCRIPTS, document, plan, schedule, stage
from roadmap import render_map


def example():
    data = schedule(stage('C20', 2, 2, passed=True),
                    stage('C30', 4, 1, extraCompletedUnits=[3],
                          title='Agent 实战', outcome='独立调用工具', resource='https://example.org/lesson?a=1&b=2',
                          unitLabels=['第 1 章', '第 2 章', '第 3 章', '第 4 章']),
                    stage('C31', 1, unitLabels=['第 7 章']), weekly=5)
    data.update(goal='学习 Agent', weeklyBudgets=[2, 0, 6], deadlineWeeks=3,
                archivedStages=[stage('C21', 3, 1, 6)], weekTasks=['t1'])
    return data


class MapExport(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.doc = Path(folder.name) / 'my-plan.md'
        self.target = self.doc.with_name('路线地图.html')
        self.draft = self.doc.with_name('draft.md')
        self.data = example()
        self.before = document(self.data).encode('utf-8')
        self.doc.write_bytes(self.before)

    def cli(self, *args, ok=True):
        proc = subprocess.run([sys.executable, '-B', str(SCRIPTS / 'plan.py'), str(self.doc), *map(str, args)],
                              text=True, capture_output=True, timeout=10)
        self.assertEqual(proc.returncode == 0, ok, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        return json.loads(proc.stdout) if ok else None

    def test_exports_only_structured_data(self):
        result = self.cli('--map', self.target)
        self.assertEqual(result['map'], str(self.target))
        self.assertFalse(result['saved'])
        self.assertEqual(self.doc.read_bytes(), self.before)
        self.assertEqual(set(self.doc.parent.iterdir()), {self.doc, self.target})
        text = self.target.read_text(encoding='utf-8')
        for fragment in ['学习 Agent', '第 2 章', '第 4 章', '第 7 章', '独立调用工具',
                         'https://example.org/lesson?a=1&amp;b=2', '已归档', '1–7', 'aria-current="step"']:
            self.assertIn(fragment, text)
        for fragment in ['手写备注', '周日练习', '<script', 'datawhale-progress', 'my-plan.md']:
            self.assertNotIn(fragment, text)

    def test_export_is_separate_and_exclusive(self):
        for flags in [('--save',), ('--weekly', '2'), ('--replan', 'C20'), ('--expect-sha256', 'bad')]:
            self.cli('--map', self.target, *flags, ok=False)
        self.assertFalse(self.target.exists())
        self.cli('--map', self.doc, ok=False)
        self.target.write_text('已存在', encoding='utf-8')
        self.cli('--map', self.target, ok=False)
        self.assertEqual(self.target.read_text(encoding='utf-8'), '已存在')
        self.assertEqual(self.doc.read_bytes(), self.before)

    def test_old_v1_and_large_unlabeled_ranges(self):
        data = schedule(stage('C30', 1000000000, 1, extraCompletedUnits=[3]))
        self.doc.write_text(document(data), encoding='utf-8')
        self.cli('--map', self.target)
        html = self.target.read_text(encoding='utf-8')
        self.assertIn('Agent', html)
        self.assertIn('1000000000', html)
        self.assertLess(len(html), 80000)
        self.assertNotIn('第 2 章', html)

    def test_partial_labels_and_archive(self):
        data = plan.reroute(self.data, 'C30=7,C31')
        self.assertEqual(data['stages'][0]['unitLabels'], self.data['stages'][1]['unitLabels'])
        data = plan.revised(data, stage='C30', done_units=[2, 4, 6])
        text = render_map(data, plan.estimate(data))
        self.assertIn('单元 5', text)
        self.assertIn('单元 7', text)

    def test_does_not_guess_dates_after_pending_practice(self):
        data = schedule(stage('A', 1, 1), stage('B', 1), stage('C', 1, 1, passed=True), weekly=5)
        report = plan.estimate(data)
        self.assertEqual([r['endWeek'] for r in report['stages']], [[0, 0], None, [0, 0]])
        self.assertEqual(report['scheduledWeeks'], [1, 1])
        text = render_map(data, report)
        self.assertIn('待验收', text)
        self.assertNotIn('预计第 1 周学完', text)
        passed = plan.revised(data, stage='A', passed=True)
        self.assertEqual(plan.estimate(passed)['stages'][1]['endWeek'], [1, 1])

    def test_invalid_map_fields(self):
        for metadata in [dict(resource='http://example.org'), dict(resource='https://name@example.org'),
                         dict(resource='relative.html'), dict(resource=''), dict(title=42), dict(outcome=[]),
                         dict(unitLabels=['', 'B']), dict(unitLabels=['A', 'B', 'C']), dict(unitLabels=None)]:
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                plan.validate(schedule(stage('A', 2, **metadata)))
        with self.assertRaises(ValueError):
            plan.validate(dict(self.data, goal=' '))

    def test_html_escapes_labels_and_titles(self):
        text = '<b id="custom">我的标题</b>'
        data = dict(schedule(stage('A', 1, unitLabels=[text], title=text, outcome=text)), goal=text)
        html = render_map(data, plan.estimate(data))
        self.assertNotIn(text, html)
        self.assertIn('&lt;b id=&quot;custom&quot;&gt;', html)

    def test_reject_blank_or_snapshot_only_body(self):
        sha = self.cli()['sourceSha256']
        progress = self.before.decode().split(plan.MARKER)[1].split('-->')[0] + '-->\n'
        for prefix in ['   ', '> 统计 <!-- datawhale-snapshot -->\n']:
            self.draft.write_text(prefix + '\n' + plan.MARKER + progress, encoding='utf-8')
            self.cli('--weekly', '4', '--draft', self.draft, '--expect-sha256', sha, '--save', ok=False)
            self.assertEqual(self.doc.read_bytes(), self.before)
            self.assertFalse(list(self.doc.parent.glob('*.bak')))

    def test_update_caption_preserves_credit_and_notes(self):
        sha = self.cli()['sourceSha256']
        self.data['stages'][1]['title'] = '新的标题'
        self.draft.write_bytes(document(self.data).encode())
        updated = self.cli('--draft', self.draft, '--expect-sha256', sha, '--save')
        self.assertEqual(plan.read_plan(self.doc.read_text(encoding='utf-8')), self.data)
        self.assertEqual(Path(updated['backup']).read_bytes(), self.before)
        self.data['stages'][1]['unitLabels'].reverse()
        self.draft.write_bytes(document(self.data).encode())
        self.cli('--draft', self.draft, '--expect-sha256', updated['savedSha256'], '--save', ok=False)
