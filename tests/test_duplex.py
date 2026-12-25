from copy import deepcopy
from itertools import product
import unittest

from examples.duplex import DEMO, check_edges, compare, fixture, replay
from examples.reshape import checked_bounds
from verify.duplex import Node, advance, calendar, masks, search
from verify.recovery_search import Scenario
from verify.restart_bound import gap


class DuplexTests(unittest.TestCase):
    def test_reset_cancels_offer_but_reply_cannot_change_tag(self):
        node = Node()
        edges = []
        for t, symbol in enumerate('RPRPRPR'):
            node, e = advance(DEMO, t, node, symbol)
            edges.append(e)
            if t in (1, 5):
                self.assertEqual((node.bank.held, node.bank.live), (1, ()))
            if t in (2, 3):
                self.assertEqual(node.bank.held, -1)
        self.assertEqual(edges[1][2:7], (8, 1, 0, 0, 1))
        self.assertEqual(edges[4][2:5], (0, 0, 1))
        self.assertEqual(edges[5][2:7], (8, 1, 0, 0, 1))
        self.assertEqual(edges[6][2:5], (8, 1, 1))
        _, job = replay(DEMO, 'shared', 16, 'RP'*6+'R')
        for t, col, value in [(6, 3, 0), (1, 4, 1), (2, 0, 'G'), (9, 4, 1)]:
            corrupt = deepcopy(job['events'])
            corrupt[t][col] = value
            with self.assertRaisesRegex(ValueError, f'clock {t} '):
                check_edges(DEMO, 'RP'*6+'R', corrupt)

    def test_all_serialized_phases(self):
        # Every two-clock window must contain both directions. There are
        # exactly two legal streams, independent of any search implementation.
        for c in [DEMO, Scenario(4, 2, 1, 3, 2), Scenario(1, 1, 4, 8, 2, 3)]:
            observed = {checked_bounds(*fixture(c, seq))[0]['commit'][1]
                        for seq in ('RP', 'PR')}
            for mode in ('shared', 'reserved'):
                self.assertEqual(set(search(c, mode)), observed)
        rows = compare(DEMO)
        self.assertEqual(sorted(rows['separate']), list(range(13, 21)))
        self.assertEqual(sorted(rows['shared']), [16, 17])

    def test_short_periods_without_merging(self):
        # Generate raw cyclic masks, filter by sliding windows, then drive
        # the binary directly. No use of the search to produce the stimuli.
        c = Scenario(1, 2, 1, 4, 3, 3)
        rows = compare(c)
        covered = set()
        for bits in product('RP+.', repeat=5):
            path = ''.join(bits)
            windows = [(path*2)[t:t+3] for t in range(5)]
            if any('+' not in w and ('R' not in w or 'P' not in w) for w in windows):
                continue
            job, _ = checked_bounds(*fixture(c, path))
            v = job['commit'][1]
            prefix = (path*((v+4)//5))[:v-3]
            check_edges(c, prefix, job['events'])
            for name, allowed in [('separate','RP+.'), ('shared','RP.'), ('reserved','RP')]:
                if set(path) <= set(allowed):
                    self.assertIn(v, rows[name])
                    covered.add(name)
        self.assertEqual(covered, set(rows))

    def test_scalar_tail_and_cyclic_extension(self):
        c = DEMO._replace(gap=3)
        for mode, times in compare(c).items():
            for v, prefix in times.items():
                seq, job = replay(c, mode, v, prefix)
                self.assertTrue(seq.startswith(prefix))
                self.assertLessEqual(max(map(gap, masks(seq))), 3)
                self.assertEqual(job['events'][v-4][0:5], ['B',0,0,1,1])
        self.assertEqual(calendar(DEMO, 'shared', 'RPR'), 'RPRP')
        self.assertEqual(len(search(DEMO._replace(gap=1), 'separate')), 1)

    def test_reject_infeasible_or_invalid_inputs(self):
        for c, mode in [(DEMO, 'unknown'), (DEMO._replace(gap=1), 'shared')]:
            with self.assertRaises(ValueError):
                search(c, mode)
        for path in ['', 'R+R', 'RPRR', 'RP'*17]:
            with self.assertRaises(ValueError):
                calendar(DEMO, 'shared', path)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            check_edges(DEMO, '', [])

    def test_aggregate_capacity(self):
        for n, expected in [(2, 13), (4, 23), (8, 35), (16, 67), (32, 131)]:
            job, result = checked_bounds(*fixture(DEMO, 'R'*(n-1)+'P'))
            self.assertEqual((job['c'], result.observed), ([-16256], expected))


if __name__ == '__main__':
    unittest.main()
