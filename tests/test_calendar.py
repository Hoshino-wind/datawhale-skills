"""Verify shared time budgets, estimated milestones and explicit week changes."""
import itertools
import json
import math
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from test_plan import SCRIPTS, document, plan, schedule, stage


class Calendar(unittest.TestCase):
    def test_shared_time_crosses_stage_boundaries(self):
        data = schedule(stage('A', 1), stage('B', 1), stage('C', 1), weekly=10)
        result = plan.estimate(data)
        self.assertEqual(result['knownHours'], [9, 15])
        self.assertEqual(result['scheduledWeeks'], [1, 2])
        self.assertEqual([row['endWeek'] for row in result['stages']], [[1, 1], [1, 1], [1, 2]])
        self.assertEqual([row['weeks'] for row in result['stages']], [[1, 1]] * 3)
        grouped = plan.estimate(schedule(stage('all', 3), weekly=10))
        self.assertEqual(grouped['scheduledWeeks'], result['scheduledWeeks'])
        six = schedule(stage('C30', 4), stage('C31', 1), stage('C35', 1), weekly=5)
        self.assertEqual(plan.estimate(six)['scheduledWeeks'], [4, 6])

    def test_budget_gap_and_measured_pace(self):
        data = schedule(stage('C30', 4, 2, 6), weekly=4)
        plan.set_calendar(data, [1, 0, 4], 3)
        result = plan.estimate(data)
        self.assertEqual(result['knownHours'], [6, 6])
        self.assertEqual(result['scheduledWeeks'], [4, 4])
        self.assertEqual(result['thisWeekHours'], 1)
        self.assertEqual(result['deadline'], dict(weeks=3, availableHours=5, status='时间不足', shortfallHours=[1, 1]))
        self.assertIn('3 周内可用 5 小时', plan.render(document(data), data))

    def test_deadline_states(self):
        data = schedule(stage('C21', 3), weekly=5)
        for limit, expected, gap in [(0, '时间不足', [9, 15]), (2, '时间紧', [0, 5]),
                                      (3, '已排单元可按期完成', [0, 0])]:
            plan.set_calendar(data, deadline=limit)
            d = plan.estimate(data)['deadline']
            self.assertEqual((d['status'], d['shortfallHours']), (expected, gap))
        plan.set_calendar(data, clear_deadline=True)
        self.assertIsNone(plan.estimate(data)['deadline'])

    def test_unknown_and_pending_cannot_promise_delivery(self):
        data = schedule(stage('A', 1, 1), stage('B', None), stage('C', 1))
        plan.set_calendar(data, deadline=5)
        result = plan.estimate(data)
        self.assertEqual(result['knownHours'], [3, 5])
        self.assertEqual(result['nextStep'], dict(stage='A', action='完成实践验收', unit=None))
        self.assertIsNone(result['stages'][2]['endWeek'])
        self.assertIsNone(result['scheduledWeeks'])
        self.assertEqual(result['deadline']['status'], '待核对')
        data = plan.revised(data, stage='A', passed=True)
        self.assertEqual(plan.estimate(data)['nextStep']['action'], '核实范围')
        remaining = plan.reroute(data, 'A')
        self.assertIsNone(plan.estimate(remaining)['nextStep'])

    def test_week_zero_and_general_pause(self):
        data = schedule(stage('S', 1), weekly=4)
        plan.set_calendar(data, [0, 0, 5], 3)
        result = plan.estimate(data)
        self.assertFalse(result['paused'])
        self.assertEqual(result['thisWeekHours'], 0)
        self.assertEqual(result['scheduledWeeks'], [3, 3])
        paused = plan.estimate(plan.revised(data, weekly=0))
        self.assertTrue(paused['paused'])
        self.assertIsNone(paused['scheduledWeeks'])
        self.assertIsNone(paused['deadline']['availableHours'])
        self.assertEqual(paused['deadline']['status'], '暂停')

    def test_roll_forward_is_explicit(self):
        data = schedule(stage('S', 2, 1, 8), weekly=5)
        data['weekTasks'] = ['t2']
        plan.set_calendar(data, [2, 0, 6], 3)
        plan.set_calendar(data, advance=1)
        self.assertEqual(data['weekTasks'], [])
        report = plan.estimate(data)
        self.assertEqual(data['weeklyBudgets'], [0, 6])
        self.assertEqual(report['knownHours'], [3, 8])
        self.assertEqual(report['scheduledWeeks'], [2, 3])
        self.assertEqual(report['deadline']['weeks'], 2)
        self.assertEqual(report['deadline']['shortfallHours'], [0, 2])
        plan.set_calendar(data, advance=8)
        self.assertNotIn('weeklyBudgets', data)
        self.assertEqual(data['deadlineWeeks'], 0)

    def test_invalid_calendar_is_not_silently_fixed(self):
        data = schedule(stage('C30', 3))
        for budgets in ([1, False], '2,3', [float('nan')], [169], [-1], None, [1] * 105):
            with self.subTest(budgets=budgets), self.assertRaises(ValueError):
                plan.estimate(dict(data, weeklyBudgets=budgets))
        for deadline in (False, -1, 5.5, '3', None):
            with self.assertRaises(ValueError):
                plan.estimate(dict(data, deadlineWeeks=deadline))
        sample = schedule(*(stage(k, n) for k, n in plan.SAMPLE))
        sample.update(planId='agent-algo-6', archivedStages=[stage('B', 1)])
        with self.assertRaises(ValueError):
            plan.estimate(sample)

    def test_1500_calendars_against_accumulated_capacity(self):
        rand = random.Random(8)
        for _ in range(1500):
            regular = rand.choice([1, 2.5, 4, 5, 7, 10])
            budgets = [rand.choice([0, 0.5, 1, 3.4, 6]) for _ in range(rand.randrange(9))]
            limit = rand.randrange(15)
            elapsed = rand.choice([1.2, 2, 4.5, 8])
            n, m = rand.randint(1, 8), rand.randint(1, 8)
            data = schedule(stage('A', n + 2, 2, elapsed), stage('B', m), weekly=regular)
            plan.set_calendar(data, budgets, limit)
            result = plan.estimate(data)
            hours = [Fraction(str(elapsed)) * n / 2 + m * rate for rate in (3, 5)]
            slots = list(map(lambda x: Fraction(str(x)), budgets + [regular] * 90))
            totals = list(itertools.accumulate(slots))
            self.assertEqual(result['scheduledWeeks'],
                             [next(i for i, capacity in enumerate(totals, 1) if capacity >= h) for h in hours])
            self.assertTrue(math.isclose(result['deadline']['availableHours'], float(sum(slots[:limit]))))

    def test_cli_stale_or_unchanged_week_does_not_reset_tasks(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = Path(tmp) / 'plan.md'
            draft = doc.with_name('draft.md')
            data = schedule(stage('S', 2, 1, 8), weekly=5)
            data.update(weekTasks=['t1'], deadlineWeeks=3, weeklyBudgets=[2, 0, 6])
            original = document(data).encode()
            doc.write_bytes(original)

            def call(*args, ok=True):
                r = subprocess.run([sys.executable, '-B', str(SCRIPTS / 'plan.py'), str(doc), *args],
                                   text=True, capture_output=True)
                self.assertEqual(r.returncode == 0, ok, r.stderr)
                return json.loads(r.stdout) if ok else None

            preview = call('--advance-weeks', '1')
            self.assertEqual(preview['thisWeekHours'], 0)
            for bad in ('2,,3', 'nan', 'inf', '1,169'):
                call('--budgets', bad, '--save', ok=False)
            draft.write_bytes(original)
            flags = ('--advance-weeks', '1', '--draft', str(draft),
                     '--expect-sha256', preview['sourceSha256'], '--save')
            call(*flags, ok=False)
            self.assertEqual(doc.read_bytes(), original)
            draft.write_bytes(original + '原任务已归档，下周恢复。'.encode())
            self.assertTrue(call(*flags)['saved'])
            call(*flags, ok=False)
            latest = plan.read_plan(doc.read_text())
            self.assertEqual(latest['weeklyBudgets'], [0, 6])
            self.assertEqual(latest['weekTasks'], [])
            self.assertEqual(len(list(doc.parent.glob('*.bak'))), 1)
            reset = call('--budgets', 'default', '--clear-deadline', '--save')
            self.assertEqual(reset['thisWeekHours'], 5)
            self.assertIsNone(reset['deadline'])
