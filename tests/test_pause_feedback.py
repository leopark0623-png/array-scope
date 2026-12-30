"""Audit controller information flow, minimax bounds and exact C++ replays."""
from itertools import combinations
import subprocess
import unittest

from examples.pause_feedback import (FIXED, PERIOD, ROOT, compile_table, controller,
                               direct, losses, scenarios, table)
from test_finite_schedule import reverse


class Feedback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = table()
        cls.cases = list(scenarios(cls.rows))
        cls.reference = reverse(cls.rows, 64, 3, 2)

    def test_lower_bound(self):
        # Any controller using only this bin must choose a common triple.
        # Try to beat 1234 on every member. One failing member rules it out.
        self.assertEqual([s[3] for s in self.cases], [v[0] for v in self.reference])
        group = sorted({((p+t) % PERIOD, ref[0]-t)
                        for (p, _, t, _), ref in zip(self.cases, self.reference)
                        if 880 <= t <= 887})
        self.assertEqual(len(group), 324)
        for plan in combinations(range(2, 64), 3):
            for q, minimum in group:
                now = q
                for j in range(1, 64):
                    if j in plan:
                        now += 2
                    now += self.rows[now % PERIOD][1]
                if now-q-minimum >= 1234:
                    break
            else:
                self.fail(f'lower bound defeated by {plan}')

    def test_information_and_costs(self):
        for bound, worst, total, slower in [(0, 1512, 3447276, 1666), (2, 1234, 3451702, 1702)]:
            cap, plans = compile_table(self.rows, bound)
            self.assertEqual(cap, 1234)
            seen = {}
            results = list(losses(self.rows, bound))
            self.assertEqual(len(results), 4224*5)
            for p, d, first, error, plan, loss, fixed in results:
                symbol = (first+error)//8
                self.assertEqual(plan, seen.setdefault(symbol, plan))
                self.assertEqual(plan, plans.get(symbol, FIXED))
                self.assertGreaterEqual(loss, 0)
                if abs(error) <= bound:
                    self.assertLessEqual(loss, cap)
            clean = [row for row in results if row[3] == 0]
            self.assertEqual(max(v[6] for v in clean), 1248)
            self.assertEqual(max(v[5] for v in results), worst)
            self.assertEqual(sum(v[5] for v in clean), total)
            self.assertEqual(sum(v[5] > v[6] for v in clean), slower)

    def test_direct(self):
        for p, d, error, duration, expected in [
                (1262, True, 2, 894, [1512, 1148, 1248, 0]),
                (875, False, 0, 885, [1234, 1234, 996, 0]),
                (1450, False, 0, 904, [1206, 1206, 210, 0])]:
            first, report = direct(self.rows, p, d, error)
            self.assertEqual(first, duration)
            self.assertEqual([r[2] for r in report.values()], expected)

    def test_boundaries(self):
        self.assertEqual(controller([(2, 1), (0, 65535), (2, 871), (2, 976)]), [FIXED]*4)
        self.assertEqual(controller([(2, 872), (2, 895), (2, 896), (2, 975)]),
                         [(10, 24, 31), (19, 34, 53), (16, 31, 50), (4, 21, 42)])
        for tool, inputs in [('pause-feedback', ['2 0', '0 65536', '1 888', '2 894.0', '2 894 4']),
                             ('compile-feedback', ['1', '0 881 885', '2 0 0', '0 880 889'])]:
            for line in inputs:
                r = subprocess.run([ROOT/'build'/tool], input=line, text=True, capture_output=True)
                self.assertEqual((r.returncode, r.stdout), (2, ''))
        for e in (-3, True, 3):
            with self.assertRaises(ValueError):
                direct(self.rows, 0, False, e)
