"""Past-only observation limits, continuity boundaries and stream integration."""
import subprocess
import unittest

from examples.history_study import (STRESS, aliases, classify, compare, histories,
                                    outcome, run, sweep)
from test_model import EXE


class HistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.traces = histories()
        cls.opt = {m: classify(cls.traces, m) for m in 'TRV'}

    def test_minimum_taps(self):
        self.assertEqual(len(self.traces), 48)
        for m, expected in [('T', [0]*4), ('R', [0]*4+[8]*3), ('V', [0, 0, 16, 16])]:
            self.assertEqual([len(keys) for _, keys in self.opt[m]], expected)
        self.assertEqual(self.opt['V'][2][0], ((2, 0), (2, 2)))
        self.assertEqual(self.opt['R'][4][0], ((0, 0), (0, 1), (0, 2), (1, 2)))

    def test_indistinguishable_under_stall(self):
        safe, unsafe = [self.traces[p, '110'] for p in ('412', '441')]
        self.assertEqual(safe[0][:2], unsafe[0][:2])
        self.assertNotEqual(safe[0][2], unsafe[0][2])
        self.assertNotEqual(safe[1], unsafe[1])

    def test_every_history_and_transition(self):
        for mode in 'RV':
            groups = sweep(EXE, mode, self.opt[mode][-1][1], width=3)
            self.assertLess(min(groups['stable']), 0)
            self.assertEqual(max(groups['stable']), 0)
            self.assertEqual(groups['invalidated'], {0: 8*8*6*5})
            self.assertGreater(max(groups['unannounced']), 0)

    def test_unannounced_reset(self):
        cases = [('412', '111', '241', STRESS, trust) for trust in (True, False)]
        for mode in 'RV':
            losses = [compare(s, *c[:4], c[-1])
                      for s, c in zip(run(EXE, mode, cases), cases, strict=True)]
            self.assertEqual(losses, [17, 0])

    def test_freeze_then_relearn(self):
        for mode in 'RV':
            # Paused 412 offers early. Learning from it would disable job 3.
            data = mode+' 1412111 1412111 1412111 0241111 1241111 0412111 1412111\n'
            line = subprocess.check_output([EXE.with_name('history')], input=data, text=True)
            values = list(map(int, line.split()))
            self.assertEqual(values[::6], [0, 1, 1, 0, 0, 0, 1])
            self.assertEqual(values[5::6], [23, 21, 21, 21, 21, 23, 21])

    def test_outside_contract(self):
        actual = {p: (d, a, b) for p, _, v, d, _, a, b in aliases(EXE) if v}
        self.assertEqual(actual['444'], (11, 24, 35))
        self.assertEqual(actual['442'][0], 9)
        self.assertEqual(actual['242'], (16, 20, 36))
        self.assertEqual(len(actual), 10)
        self.assertEqual(sum(d>0 for d, _, _ in actual.values()), 6)

    def test_corruption(self):
        with self.assertRaises(ValueError):
            compare('0 7 0 0 23 23 1 7 2 2 23 20', '412', '111', '412', '111', True)
        with self.assertRaises(ValueError):
            classify(self.traces, 'U')
        with self.assertRaises(ValueError):
            outcome('912', '111')

    def test_bad_frames(self):
        for raw in ('V', 'U 0412111', 'V 2412111', 'V 0410111', 'R 041211x',
                    'V 041211', 'V 0412'+'1'*25, 'R'+' 0412111'*17):
            result = subprocess.run([EXE.with_name('history')], input=raw+'\n',
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
