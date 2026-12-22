"""Paired READY paths, finite service horizon, and independent stream replay."""
from collections import Counter
from dataclasses import replace
from itertools import product
import subprocess
import unittest

from examples.pause_study import apply, audit, compare_counts, phases, replay, row
from examples.window_study import predict
from test_model import EXE
from verify.pause import screen, search


class PauseTests(unittest.TestCase):
    jobs = dict(phases())

    def test_prefix_counts_and_witness_choice(self):
        for phase, job in self.jobs.items():
            for length, cap in [(0, 0), (7, 2), (8, 8)]:
                joint, best = Counter(), {}
                for chars in product('01', repeat=length):
                    mask = ''.join(chars)
                    if '0'*(cap+1) in mask:
                        continue
                    j = apply(job, mask)
                    a, b = [predict(j, w)[2] for w in (None, 0)]
                    joint[a, b] += 1
                    key = (mask.count('1'), mask)
                    best[b-a] = max(key, best.get(b-a, key))
                result = search(job, length, cap)
                self.assertEqual(joint, result.joint, phase)
                self.assertEqual({d: v[1] for d, v in best.items()}, result.witnesses)
                self.assertEqual(result.slowest, tuple(map(max, zip(*joint))))

    def test_direct_stream(self):
        for phase, job in self.jobs.items():
            audit(EXE, phase, job, full=True, length=9)
            audit(EXE, phase, job, length=12)

    def test_paired_worst_is_not_marginal(self):
        r = row(EXE, '241', self.jobs['241'], 24)
        self.assertEqual(r['slowest'], (43, 43))
        self.assertEqual(sum(r['hist'].values()), 1 << 24)
        self.assertEqual(r['hist'][17], 4)
        self.assertEqual(r['cases'][0]['times'], [19, 36])
        self.assertEqual(r['cases'][0]['events'][1][2], [16, 18, 32, 32])

    def test_isolated_drops(self):
        r = row(EXE, '241', self.jobs['241'], 1)
        self.assertEqual(r['cases'][0]['times'], [19, 25])
        self.assertEqual(r['cases'][0]['mask'].count('0'), 3)
        self.assertEqual(sum(r['hist'].values()), 121393)
        self.assertEqual(r['hist'][6], 1780)
        self.assertEqual(r['cases'][2]['mask'].count('0'), 1)

    def test_safe_rotations(self):
        for phase in ('412', '414'):
            r = row(EXE, phase, self.jobs[phase], 24)
            self.assertEqual(max(r['hist']), 0)
            self.assertEqual(len(r['cases']), 2)

    def test_reject_inconsistent_counts(self):
        b = search(self.jobs['241'], 0, 0)
        for lines in [[], ['0 22 21 1'], ['0 21 22 2'], ['1 21 22 1'], ['0 21 22 0']]:
            with self.assertRaises(ValueError):
                compare_counts(lines, {0: b})

    def test_invalid_inputs(self):
        j = self.jobs['241']
        for length, cap in [(1, 2), (25, 0), (True, 1), (0, False), (3, -1)]:
            with self.assertRaises(ValueError):
                search(j, length, cap)
        for bad in [replace(j, ready='10'), replace(j, flight=(64,)),
                    replace(j, start=63), replace(j, history=((0, 5), (1, 6)))]:
            with self.assertRaises(ValueError):
                search(bad, 24, 1)
        for mask in ('10x', '1'*25):
            with self.assertRaises(ValueError):
                replay(EXE, j, mask)
        for args in [('111', '25'), ('241', '-1'), ('241', '008'), ('24', '0'),
                     ('241', '4', 'x')]:
            result = subprocess.run([EXE.with_name('pause'), *args], capture_output=True)
            self.assertEqual(result.returncode, 2)

    def test_known_flight_prefix(self):
        tables = {p: search(j, 24, 24).histogram for p, j in self.jobs.items()}
        self.assertEqual(screen(tables, 0), [])
        self.assertEqual(screen(tables, 1), [])
        for k in (2, 3):
            self.assertEqual(screen(tables, k), ['412', '414'])
        for invalid in (True, -1, 4):
            with self.assertRaises(ValueError):
                screen(tables, invalid)
        self.assertEqual(screen({'412': {0: 1}}, 2), [])
