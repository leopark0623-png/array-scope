"""Compare the causal controller with deadline feasibility by set intersection."""
from itertools import product
import subprocess
import unittest

from examples import phase_admission as pa


class Admission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grid = pa.load()
        cls.starts = pa.controller()

    def allowed(self, arrival, phase, limit, budget):
        return {s for s, rows in self.grid.items() if s >= arrival
                and rows[phase][0][0] <= limit and rows[phase][1][0] <= arrival + budget}

    def test_counterexamples(self):
        # Blind decision at 40 cannot meet 65. Even an exact phase cannot meet 63.
        self.assertEqual(self.allowed(40, 0, 145, 65), {60})
        self.assertNotIn(60, self.allowed(40, 1, 145, 65))
        self.assertFalse(self.allowed(40, 0, 145, 63))
        for phase, start, metric, expected in [(0, 41, 'joint', 146),
                                               (1, 60, 'peer', 106),
                                               (0, 60, 'peer', 104)]:
            self.assertEqual(pa.replay(self.grid, 40, phase, start, metric)[metric], expected)

    def test_every_phase_witness(self):
        for start, rows in self.grid.items():
            for p, (joint, peer) in enumerate(rows):
                for entry, key in [(joint, 'joint'), (peer, 'peer')]:
                    run = pa.replay(self.grid, 0, p, start, key)
                    self.assertEqual(run[key], entry[0])
        for s, j, f, _ in pa.split.load()['tables'][1]:
            self.assertEqual([max(row[i][0] for row in self.grid[s]) for i in (0, 1)],
                             [j[0], f[0]])

    def test_controller(self):
        blind = pa.solve(self.grid, '00000')
        self.assertEqual(pa.measure(self.grid, self.starts), (145, 64))
        changed = set()
        for (a, p), s in self.starts.items():
            self.assertIn(s, self.allowed(a, p, 145, 64))
            if s != blind[a, '0'][0]:
                changed.add((a, p))
            if a in (40, 41):
                self.assertEqual(s, 60 if p == 0 else 41)
        self.assertEqual(changed, set(product([40, 41], range(1, 5))))

    def test_unobserved_bits(self):
        # Mutate every other input bit individually, including later signals.
        cases, expected = [], []
        for (a, p), s in self.starts.items():
            bits = pa.ready(p)
            for t in range(61):
                if t != 40:
                    cases.append((a, bits[:t] + str(1-int(bits[t])) + bits[t+1:]))
                    expected.append(s)
        self.assertEqual(pa.launches(cases), expected)

    def test_stale_sample(self):
        # Delay only the observed ready signal. The reader's phase stays fixed.
        keys = list(self.starts)
        for lag, expected in enumerate([(145, 64), (146, 64), (146, 64),
                                        (146, 66), (146, 66), (145, 64)]):
            cases = [(a, '0'*lag + pa.ready(p)[:61-lag]) for a, p in keys]
            pulses = dict(zip(keys, pa.launches(cases), strict=True))
            self.assertEqual(pa.measure(self.grid, pulses), expected)

    def test_information_bounds(self):
        labels = set(pa.partitions())
        self.assertEqual(len(labels), 52)
        winners = labels
        for d, target, blind in zip(range(145, 151), [64, 56, 56, 49, 48, 48],
                                    [66, 60, 56, 51, 48, 48]):
            # Independent direct feasibility at the optimal cost and one below.
            cells = {(a, p): self.allowed(a, p, d, target)
                     for a in pa.ARRIVALS for p in pa.PHASES}
            self.assertTrue(any(not self.allowed(a, p, d, target-1) for a, p in cells))
            good = set()
            for code in labels:
                plan = pa.solve(self.grid, code, d)
                worst = max(cost for _, cost in plan.values())
                if code == '00000':
                    self.assertEqual(worst, blind)
                feasible = all(set.intersection(*(cells[a, p] for p in pa.PHASES
                                                  if code[p] == group))
                               for a in pa.ARRIVALS for group in set(code))
                self.assertEqual(feasible, worst == target)
                if feasible:
                    good.add(code)
            self.assertTrue(any(len(set(code)) == 2 for code in good))
            winners = winners & good
        self.assertEqual(winners, {'01230', '01231', '01232', '01234'})

    def test_inputs(self):
        self.assertIsNone(pa.solve(self.grid, '01234', 144))
        for labels in ('', '01235', '10000', '0123'):
            with self.assertRaises(ValueError):
                pa.solve(self.grid, labels)
        for a, bits in [(-1, '0'*61), (55, '0'*61), (2, '1'*60), (3, 'x'*61)]:
            with self.assertRaises(subprocess.CalledProcessError):
                pa.launches([(a, bits)])
        for args in [(40, 0, 39, 'joint'), (0, 5, 41, 'peer'), (0, 1, 1, 'peer'),
                     (0, 1, 2, 'unknown')]:
            with self.assertRaises(ValueError):
                pa.replay(self.grid, *args)
