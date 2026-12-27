"""Verify timing certificates without reusing the planner's recurrence."""
from itertools import product
import subprocess
import unittest

from examples import phase_slip as ps
from examples.sink_stall import finish, MASKS
from verify.split_k import run


class Slip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grid = ps.load()
        cls.src = ps.split.baseline()
        cls.pulses = ps.launches()

    def choices(self, a, i, cost):
        return {s for s, rows in self.grid.items() if s >= a
                and rows[i][0][0] <= 148 and rows[i][1][0] <= a+cost}

    def test_envelopes(self):
        for limit, blind, sample, full, oracle in [
                (146,60,60,56,56), (147,60,60,56,56), (148,51,50,50,49),
                (149,49,49,48,48), (150,49,49,48,48)]:
            self.assertEqual(ps.bound(self.grid, limit), blind)
            self.assertEqual(ps.bound(self.grid, limit, (40,)), blind)
            self.assertEqual(ps.bound(self.grid, limit, (43,)), sample)
            self.assertEqual(ps.bound(self.grid, limit, range(46)), full)
            self.assertEqual(ps.bound(self.grid, limit, oracle=True), oracle)
        self.assertTrue(all(r[9][0][0] >= 146 for r in self.grid.values()))
        self.assertEqual(ps.bound(self.grid, 145, oracle=True), float('inf'))

    def test_prefix_conflict(self):
        # Even the complete ready history cannot distinguish these worlds
        # before each has lost its last feasible launch for a cost of 49.
        self.assertEqual(ps.waveform(3)[:43], ps.waveform(8)[:43])
        self.assertNotEqual(ps.waveform(3)[43], ps.waveform(8)[43])
        self.assertEqual(self.choices(34, 3, 49), {39})
        self.assertEqual(self.choices(34, 8, 49), {38})
        self.assertEqual(self.choices(43, 7, 50), {48})
        self.assertEqual(self.choices(43, 9, 50), {44,47})
        self.assertTrue(all(self.choices(a, i, 49)
                            for a, i in product(ps.ARRIVALS, ps.CASES)))
        # No single observation at 47 or later can help arrival 43.
        # Earlier samples either distinguish the right groups or fail
        # because a common launch is required before the sample is known.
        feasible = []
        for t in range(47):
            groups = [[i for i in ps.CASES if ps.waveform(i)[t] == b] for b in '01']
            for a in ps.ARRIVALS:
                sets = [self.choices(a, i, 50) for i in ps.CASES]
                if set.intersection(*sets):
                    continue
                if any(group and not any(s > t for s in set.intersection(
                        *(sets[i] for i in group))) for group in groups):
                    break
            else:
                feasible.append(t)
        self.assertEqual(feasible, [43])

    def test_fixed_controller_under_slip(self):
        keys = list(self.pulses)
        starts = ps.fixed.launches([(a, ps.waveform(i)) for a, i in keys])
        outcomes = [(self.grid[s][i][0][0], self.grid[s][i][1][0]-a)
                    for (a, i), s in zip(keys, starts, strict=True)]
        self.assertEqual(tuple(map(max, zip(*outcomes))), (146, 66))

    def test_controller(self):
        costs = []
        for (a, i), s in self.pulses.items():
            self.assertIn(s, self.choices(a, i, 50))
            costs.append(self.grid[s][i][1][0]-a)
            for other in ps.CASES:
                if ps.waveform(i)[:s] == ps.waveform(other)[:s]:
                    self.assertEqual(self.pulses[a, other], s)
        self.assertEqual(max(costs), 50)
        for i in ps.CASES:
            high = i in (3, 7)
            self.assertEqual(self.pulses[43, i], 48 if high else 47)
            self.assertEqual(self.pulses[49, i], 54 if high else 50)

    def test_replay(self):
        for s, i, key in product(self.grid, range(5, 10), ['joint','peer']):
            run = ps.replay(self.grid, s, i, key, self.src)
            for t in run['deliveries']:
                self.assertNotEqual(t, 41)
                self.assertEqual(t % 5, (i-5+int(t > 41)) % 5)

    def test_paired(self):
        for s, p, edges, expected in [(14, 4, (30,44), (145,146)),
                                      (38, 3, (24,38), (149,145)),
                                      (50, 2, (64,78), (143,149))]:
            base, late = [ps.split.verify(self.src,s,p,edges,0,-1,output=True,
                                          stretch=b) for b in (False,True)]
            self.assertEqual((base['joint'], late['joint']), expected)
            for key in ['grants','returns','accepted','deliveries']:
                self.assertEqual([t for t in base[key] if t <= 40],
                                 [t for t in late[key] if t <= 40])

    def test_invalid(self):
        for case in [-1, True, 10]:
            with self.assertRaises(ValueError):
                ps.waveform(case)
        for edges in [(-1,), (46,), (True,)]:
            with self.assertRaises(ValueError):
                ps.bound(self.grid, 148, edges)
        with self.assertRaises(ValueError):
            finish(0, 0, (), MASKS, stretch=1)
        for start, case, key in [(1,0,'peer'), (41,2,'cost'), (False,0,'joint')]:
            with self.assertRaises(ValueError):
                ps.replay(self.grid, start, case, key, self.src)
        for binary, width in [('coupled',33), ('long-trace',257)]:
            args, opts, _ = self.src
            with self.assertRaises(subprocess.CalledProcessError) as caught:
                run(*args, **opts, binary=ps.ROOT/'build'/binary, observe='data',
                    capture=(6,0,12,32,'1'*width,-1), capture_errors=True)
            self.assertIn('invalid readiness mask', caught.exception.stderr)
