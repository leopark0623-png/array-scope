from copy import deepcopy
import unittest

from examples.buffered_read import PROBE, pair, replay
from examples.spill_arrivals import workload
from verify.buffered_read import audit
from verify.coupled import Capture
from verify.posted import JobDelays
from verify.spill_arrivals import simulate


class BufferedRead(unittest.TestCase):
    def test_cancel_window(self):
        for reset in range(85, 100):
            a, b = pair(12, reset)
            self.assertEqual([a['cancelled'], b['cancelled']], [reset <= 98, reset <= 87])
            self.assertEqual(a['arrival'], 85)
        # Same-edge arrival counts as killed immediately.
        j, _ = replay(85, 12, 'bounded')
        self.assertEqual(j['buffered_reads'][85], [0, 1, -1, -1, 0, 0])

    def test_pulse_and_drain(self):
        a, b = [replay(88, 96, p)[0] for p in ('split', 'bounded')]
        self.assertEqual(a['buffered_reads'][140:142],
                         [[1, 0, -1, -1, 0, 0], [0, 1, -1, -1, 0, 0]])
        self.assertEqual(a['buffered_reads'][152], [0, 0, -1, -1, 0, 0])
        self.assertEqual(b['buffered_reads'][140:142],
                         [[0, 0, 8, 8, -53, -5], [0, 0, -1, 8, -53, -5]])
        self.assertEqual([j['publication_clocks'] for j in (a, b)], [263, 250])
        self.assertEqual([len(j['coupled']) for j in (a, b)], [304, 304])

    def test_arrive_during_hold(self):
        args, opts = workload(35, JobDelays(((1, 12), (1, 1))), '1001')
        for policy in ('split', 'bounded'):
            j = simulate(args, opts, Capture(1, 0, 96), 2, PROBE, policy)
            self.assertEqual(audit(j)[4], (33, 45, 35, 104))
            self.assertEqual(j['coupled'][45][18:20], [41, 0])
            self.assertEqual(j['buffered_reads'][45][0:2], [0, 1])

    def test_corrupt_samples(self):
        j, _ = replay(88, 12, 'split')
        for t in (85, 88, 99, 153, 167):
            for col in range(6):
                bad = deepcopy(j)
                bad['buffered_reads'][t][col] ^= 1
                with self.assertRaisesRegex(ValueError, f'wall {t} '):
                    audit(bad)
        j['buffered_reads'].pop()
        with self.assertRaisesRegex(ValueError, 'missing wall'):
            audit(j)

    def test_wrong_owner(self):
        j, _ = replay(88, 12, 'split')
        next(r for r in j['returns'] if r[1] == 8)[4] = 0
        with self.assertRaisesRegex(ValueError, 'wrong read owner'):
            audit(j)
