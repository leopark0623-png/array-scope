import random
import unittest

from examples.pair_replay import ORDER, audit, compile_case, experiment, replay
from examples.reshape import checked_bounds


class PairReplay(unittest.TestCase):
    def test_extra_store_and_equal_budget(self):
        for slots, keep, times, traffic in [
            (2, False, [110, 118], [11, 12]),
            (3, False, [110, 110], [11, 14]),
            (2, True, [102, 102], [5, 6]),
        ]:
            runs = list(experiment(slots, '0001', 38, 2, 64, keep))
            self.assertEqual([r['commit'] for r, _, _ in runs], times)
            self.assertEqual([r['requests'] for r, _, _ in runs], traffic)
            self.assertEqual(runs[1][0]['scratch'], 28 if keep or slots == 3 else 20)
            self.assertEqual(runs[1][0]['full'], 35 if keep else 40 if slots == 2 else 4)
            self.assertTrue(all(key[2] == 2 for _, key, _ in runs[1][1]) == keep)

    def test_identical_requests_can_finish_earlier(self):
        a, b = experiment(3, '0001', 23, 0, 64)
        self.assertEqual([r[1:] for r in a[1]], [r[1:] for r in b[1]])
        self.assertEqual((a[0]['commit'], b[0]['commit']), (126, 114))
        self.assertEqual((a[1][3][0], b[1][3][0]), (88, 33))

    def test_all_eight_final_operations(self):
        delays = {(2, *key):i+1 for i, key in enumerate(ORDER)}
        _, issues, j = replay('alternate', 3, '1', 23, delays)
        self.assertEqual([d for t, k, d in issues[-8:]], list(range(1, 9)))
        replies = {r[1]:r[0] for r in j['returns']}
        self.assertEqual([replies[i]-t for i, (t, k, d) in enumerate(issues)
                          if k[0] == 2], list(range(1, 9)))

    def test_random_logical_tables(self):
        rng = random.Random(234)
        for x in range(23, 39):
            delays = {(g, *k):rng.randint(1, 64) for g in range(3) for k in ORDER}
            for slots, keep in [(2, False), (3, False), (2, True)]:
                for policy in ('address', 'alternate'):
                    replay(policy, slots, rng.choice(('1', '0001')), x, delays, keep)

    def test_detect_reassignment_stall_and_tail_corruption(self):
        delays = {(0, 0, 2, 'W'):64, (1, 0, 2, 'W'):64}
        args, opts = compile_case('alternate', 2, '0001', 38, delays)
        j, _ = checked_bounds(args, opts)
        with self.assertRaisesRegex(ValueError, 'delay reassigned'):
            audit(j, opts, {(0, 0, 2, 'W'):64})
        event = next(e for e in j['events'] if e[0] == 'H')
        event[5] = 0
        with self.assertRaisesRegex(ValueError, 'wrong stall'):
            audit(j, opts, delays)
        event[5] = 1
        audit(j, opts, delays)
        j['returns'][-1][-1] = 99
        with self.assertRaisesRegex(ValueError, 'service'):
            audit(j, opts, delays)

    def test_cancelled_read_reverses_choice(self):
        def alt(slots, keep):
            return list(experiment(slots, '0001', 31, 2, 64, keep, True))[1]
        a, b = alt(2, True), alt(3, False)
        self.assertEqual([i[2] for i in a[1] if i[0] == 30], [64])
        self.assertEqual([i[2] for i in b[1] if i[0] == 30], [1])
        self.assertEqual(a[2]['returns'][-1], [95, 2, 'R', 258, 1, -11, 0])
        self.assertEqual([(r['commit'], r['requests']) for r, _, _ in (a,b)],
                         [(96, 7), (78, 13)])

    def test_invalid_inputs(self):
        for bad in [(2, 0, 1, 'W'), (0, 0, 2, 'R'), (0, 2, 0, 'W'), (3, 1, 0, 'R')]:
            with self.assertRaises(ValueError):
                compile_case('address', 2, '1', 23, {bad:1})
        for d in [True, 0, 65]:
            with self.assertRaises(ValueError):
                compile_case('address', 2, '1', 23, {(0, 0, 0, 'W'):d})
        with self.assertRaises(ValueError):
            compile_case('address', 3, '1', 23, {}, True)
