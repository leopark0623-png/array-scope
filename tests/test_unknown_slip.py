"""Audit a small complete domain and replay every retained extremum."""
from itertools import product
import subprocess
import unittest

from examples import phase_slip as prior
from examples import unknown_slip as ps
from examples.sink_stall import MASKS
from verify.shared_deadline import finish


def enumerate_runs(start, phase):
    """No merging. One optional reset, no peer holds and five-clock reads."""
    def clock(resets, onset):
        return finish(start, phase, resets, MASKS, 2, extra=True, onset=onset)

    out = []
    for t in [None, *range(phase or 5, 255, 5)]:
        # A reset must precede completion on its own no-reset prefix.
        limit = clock((), t)[0]
        for resets in [(), *((i,) for i in range(limit))]:
            j, p = clock(resets, t)
            if j >= 255:
                raise AssertionError('audit range exhausted')
            if t is None or t < j:
                out.append((j, p, t is None or t >= start))
    return [max(item[k] for item in out if not late or item[2])
            for late in (False, True) for k in (0, 1)] + [len(out)]


def pulses(mode, arrivals):
    data = ''.join(f'{a} {bits}\n' for a, bits in arrivals)
    output = subprocess.check_output([prior.fixed.BINARY, mode], input=data, text=True)
    return list(map(int, output.split()))


class UnknownSlip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grid = ps.load()
        cls.src = ps.split.baseline()

    def test_unmerged(self):
        total = 0
        for s, p in [(41, 3), (0, 0), (93, 4), (27, 2)]:
            row = ps.search(s, audit=True)[1][p]
            self.assertEqual(row[:25:6], enumerate_runs(s, p))
            total += row[24]
        self.assertEqual(total, 8853)

    def test_full_replay(self):
        old = prior.load()
        for s, p in product(self.grid, ps.PHASES):
            row = self.grid[s][p]
            self.assertEqual(len(row), 24)
            for i in (0, 1):
                self.assertGreaterEqual(row[6*i], row[12+6*i])
                self.assertGreaterEqual(row[12+6*i], old[s][p][i][0])
                self.assertGreaterEqual(row[6*i], old[s][p+5][i][0])
            for metric in ps.METRICS:
                ps.replay(self.grid, s, p, metric, self.src)

    def test_miss(self):
        self.assertEqual(pulses('--slip', [(0, prior.waveform(2))]), [6])
        a, b = [ps.replay(self.grid, 6, 2, 'joint', self.src, control=c)
                for c in (True, False)]
        self.assertEqual((a['joint'], b['joint'], b['onset']), (148, 149, 52))
        for key in ('resets', 'delays', 'held', 'accepted', 'peer'):
            self.assertEqual(a[key], b[key])
        self.assertEqual([y-x for x, y in zip(a['deliveries'], b['deliveries'])],
                         [0]*4 + [1]*4)

    def test_envelope(self):
        for d, expected in [(146, (float('inf'), 85, 75)), (147, (89, 85, 75)),
                            (148, (89, 85, 75)), (149, (54, 54, 50)),
                            (150, (49, 49, 49)), (151, (48, 48, 48))]:
            values = [ps.worst(ps.plan(self.grid, d))]
            for late in (False, True):
                values.append(max(ps.worst(ps.plan(self.grid, d, phase=p, late=late))
                                  for p in ps.PHASES))
            self.assertEqual(tuple(values), expected)
        # Launch on the unchanged phase-4 path must also work on paths
        # with first missing pulse at or later than that launch edge.
        candidates = {s: rows[4][18] for s, rows in self.grid.items()
                      if s >= 25 and rows[4][12] <= 150}
        self.assertEqual(min(candidates.values()), 74)

    def test_controller(self):
        inputs = list(product(ps.ARRIVALS, ['0'*61, '1'*61]))
        starts = pulses('--unknown', inputs)
        costs = []
        for (a, _), s in zip(inputs, starts, strict=True):
            self.assertGreaterEqual(s, a)
            for row in self.grid[s]:
                self.assertLessEqual(row[0], 150)
                costs.append(row[6]-a)
        self.assertEqual(starts[::2], starts[1::2])
        self.assertEqual(max(costs), 49)
        self.assertEqual(starts[50], 30)

    def test_errors(self):
        for t in (True, 0, -1, 255, 2.5):
            with self.assertRaises(ValueError):
                finish(3, 2, (), MASKS, 2, onset=t)
        with self.assertRaises(ValueError):
            finish(3, 2, (), MASKS, 2, stretch=True, onset=4)
        for s, p, metric in [(1, 0, 'peer'), (6, 5, 'joint'), (0, 0, 'all')]:
            with self.assertRaises(ValueError):
                ps.replay(self.grid, s, p, metric)
        for exe, mode, line in [(ps.BINARY, '--unknown-slip', '3 1 1'),
                                (ps.BINARY, '--unknown-audit', '3 0 8'),
                                (prior.fixed.BINARY, '--unknown', '55 '+'0'*61)]:
            self.assertEqual(subprocess.run([exe, mode], input=line, text=True).returncode, 2)
