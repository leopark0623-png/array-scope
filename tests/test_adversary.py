from collections import Counter
from itertools import product
import unittest

from examples.adversary import PRESETS, POLICIES, analyze, replay
from examples.fetch import case
from examples.reshape import checked_bounds
from verify.recovery_search import Request, Scenario, State, finishes, step


class ServiceSearchTests(unittest.TestCase):
    def test_all_short_prefixes_without_state_merging(self):
        # Independent enumeration: no search transitions or gap helper.
        # Pad with a grant so every legal prefix has a cyclic extension.
        for c, width, count, first in [(PRESETS[0], 13, 610, 15),
                                       (Scenario(1, 1, 4, 6, 2, 5), 15, 1597, 16)]:
            with self.subTest(c=c):
                hist = self.enumerate_prefixes(c, width)
                self.assertEqual(sum(hist.values()), count)
                self.assertEqual(set(hist), set(range(first, width+7)))
                self.assertEqual(set(hist), set(finishes(c)))
                if c.feedback:
                    # A 13-bit horizon padded with ones misses this tail.
                    self.assertEqual(hist[21], 4)

    def enumerate_prefixes(self, c, width):
        observed = Counter()
        for bits in product('01', repeat=width):
            prefix = ''.join(bits)
            if '00' in prefix:
                continue
            a, opts = case(resets=(c.first, c.second), fetch=None, ack=prefix+'1')
            if c.feedback:
                opts['feedback'] = c.feedback
            job, _ = checked_bounds(a, dict(opts, tags=(2, c.a, c.b)))
            self.assertEqual(job['c'], [-16256])
            self.assertLess(max(t for t, e in enumerate(job['events']) if e[0]=='G'), width)
            observed[job['commit'][1]] += 1
        return observed

    def test_shortest_miss_and_maximum(self):
        c = PRESETS[0]
        exact, (t, mask) = analyze(c)
        self.assertEqual((t, mask), (17, '11011010101'))
        self.assertEqual(min(k for k in exact if k > t), 18)
        self.assertEqual(max(exact), 19)
        slow = replay(c, t, mask)
        worst = replay(c, 19, exact[19])
        self.assertEqual([r[0] for r in slow[2]], [3,6,8,10])
        self.assertEqual([r[0] for r in worst[2]], [2,6,8,9,12])
        self.assertEqual(worst[1][2], [3,0,1,1])
        self.assertEqual(worst[1][3][0], 7)

    def test_feedback_tradeoff_and_full_service(self):
        for c, expected in zip(PRESETS, ([15]*5, [23,23,21,22,22], [25,20,20,20,20],
                                         [12,12,14,14,14], [15,13,14,14,14])):
            for h, span in zip(POLICIES, expected):
                q = c._replace(feedback=h)
                exact = finishes(q)
                self.assertEqual(max(exact)-c.second, span)
                if q.gap == 1:
                    self.assertEqual(exact, finishes(q, greedy=True))
                replay(q, max(exact), exact[max(exact)])

    def test_gap_crosses_reset_and_ties_use_issue_order(self):
        c = PRESETS[0]
        live = (Request(4, 0, 0, 0, 1), Request(4, 3, 1, 1, 0))
        s, edge = step(c, 4, State(2, live), 0)
        self.assertEqual((s, edge), (State(0, live, 1), ('X',)))
        with self.assertRaisesRegex(ValueError, 'gap'):
            step(c, 5, s, 0)
        s, edge = step(c, 5, s, 1)
        self.assertEqual(edge, ('G',2,-1,-1,0,1,1,0,0))
        self.assertEqual(s.live, live[1:])

    def test_reject_invalid_domain_and_wrong_witness(self):
        c = PRESETS[0]
        for kw in [dict(gap=0), dict(gap=5), dict(a=True), dict(b=6), dict(a=0),
                   dict(first=0), dict(second=1), dict(second=6), dict(feedback=-1)]:
            with self.assertRaises(ValueError):
                finishes(c._replace(**kw))
        for t, mask in [(19,'0'*13), (19,'1'*13), (19,'1'*12), (17,'11011010100')]:
            with self.assertRaises(ValueError):
                replay(c, t, mask)


if __name__ == '__main__':
    unittest.main()
