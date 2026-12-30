"""Check real absolute clocks, independent composition and recurrence failures."""
import json
import unittest

from examples.phase_chain import CASES, PERIOD, duration, flight
from examples.phase_gaps import (BATCH, MIXED, ODD, SPREAD, blocks, orbit,
                                 page_data, phase_only, validate)


class GapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads(page_data('phase-gaps.html'))
        validate(cls.rows)

    def test_cpp_unrolled(self):
        # Use absolute times and explicit job numbers. No table lookup for expected values.
        for start, gaps, n, cases in [(0, SPREAD, 64, (1, 3)), (10, SPREAD, 64, (1, 3)),
                                     (0, BATCH, 64, (1, 3)),
                                     (0, ODD, 64, (1, 3)), (2111, MIXED, 17, range(5))]:
            for case in cases:
                now = start
                path = orbit(self.rows, start, case, gaps)
                cost, probe = CASES[case]
                for job in range(1, n+1):
                    if job > 1:
                        now += gaps[(job-2) % len(gaps)]
                    job_run = flight(now, cost if job == 1 else 0, probe, True)
                    now += job_run['transaction']['commit_cycle'] + 1
                    self.assertEqual(duration(path, job), now-start, (start, case, job))

    def test_cursor_counterexample(self):
        elapsed, entry = orbit(self.rows, 0, 3, SPREAD)
        self.assertEqual([elapsed[j] % PERIOD for j in (12, 26)], [512, 512])
        # Four identical successors hide a different scheduler position.
        self.assertEqual([elapsed[12+i]-elapsed[12] for i in range(5)],
                         [elapsed[26+i]-elapsed[26] for i in range(5)])
        self.assertEqual([elapsed[j+1]-elapsed[j] for j in (16, 30)], [938, 956])
        self.assertEqual(duration((elapsed[:27], 12), 64), 58172)
        self.assertEqual((entry, len(elapsed)-1, elapsed[64]), (61, 77, 58156))

    def test_false_winner(self):
        paths = [orbit(self.rows, 10, c, SPREAD) for c in (1, 3)]
        self.assertEqual([duration(phase_only(p), 64) for p in paths], [57916, 57900])
        self.assertEqual([duration(p, 64) for p in paths], [58146, 58674])

    def test_equal_idle_budget(self):
        for gaps, expected in [(SPREAD, [58496, 58156]), (BATCH, [57622, 58496])]:
            self.assertEqual(sum((gaps*64)[:63]), 6)
            self.assertEqual([duration(orbit(self.rows, 0, c, gaps), 64)
                              for c in (1, 3)], expected)

    def test_no_phantom_gap_or_repeated_setup(self):
        rows = [[2+p%2, 4+p%2, PERIOD+p%2, PERIOD+p%2, 8+p%2]
                for p in range(PERIOD)]
        validate(rows)
        path = orbit(rows, 0, 3, (PERIOD+1,))
        for n in (0, 1, 2, 1000000):
            want = PERIOD + (n-1)*(PERIOD+1+5) if n else 0
            self.assertEqual(duration(path, n), want)
            self.assertEqual(blocks(rows, 3, (PERIOD+1,), n)[0], want)

    def test_invalid(self):
        for bad in ((), None, [True], [0, -1], [1.5], '01'):
            with self.assertRaises(ValueError):
                orbit(self.rows, 0, 3, bad)
        for bad in (-1, True, 0.5, PERIOD):
            with self.assertRaises(ValueError):
                orbit(self.rows, bad, 3, ODD)
            with self.assertRaises(ValueError):
                blocks(self.rows, bad, ODD, 3)
        for bad in (-1, 0.5, True):
            with self.assertRaises(ValueError):
                blocks(self.rows, 1, MIXED, bad)
        for bad in (0, True, 2, 7.5, -1):
            with self.assertRaises(ValueError):
                validate(self.rows[:1]+[[bad]*5]+self.rows[2:])
        with self.assertRaises(ValueError):
            validate(self.rows[::2])
