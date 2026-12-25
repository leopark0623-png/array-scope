import unittest

from examples.issue_guard import (MASKS, TEST, CAP, RESETS, DELAYS, evaluate, guard,
                                  penalties, replay_case, simulate, tune)


class IssueGuardTests(unittest.TestCase):
    def test_domains(self):
        self.assertEqual(len(set(RESETS)), 20)
        self.assertEqual(set(TEST), {format(i, '05b') for i in range(1,31)})
        # Compare periodic strings over a full common multiple.
        for mask in TEST:
            for train in MASKS:
                self.assertNotEqual(mask*len(train), train*len(mask))

    def test_paired_limit(self):
        d = (8,4)
        self.assertEqual(tune(d), 4)
        rejected = evaluate(d, '00111', 4)
        self.assertEqual(rejected[4], 1)
        self.assertEqual(rejected[8][6], 5)
        allowed = evaluate(d, '00101', 4)
        self.assertEqual(allowed[4], 4)
        self.assertEqual(allowed[8][5], -5)
        self.assertLessEqual(allowed[8][6], CAP)
        self.assertEqual([simulate(d, '00111', (4,8), h, True)[0].span
                          for h in (1,4,0)], [17,22,26])

    def test_inclusive_limit(self):
        row = evaluate((8,8), '11110', 4)
        self.assertEqual(row[8][6], CAP)
        self.assertEqual(row[4], 4)

    def test_returns_before_reset(self):
        # A returned word can be lost later without creating a stale reply.
        a, _ = simulate((2,2), '01011', (1,9), 1, True)
        b, _ = simulate((2,2), '01011', (1,9), 2, True)
        self.assertEqual((a.cancelled, a.stale, b.stale), (2,0,1))
        self.assertEqual(guard((2,2), '01011', 2), 2)
        self.assertEqual((a.span,b.span), (14,19))
        self.assertNotIn((1,9), RESETS)
        with self.assertRaises(ValueError):
            replay_case(2,2,'01011',1,9)

    def test_bad_input(self):
        for m in ('00000','11111','110','1100x',None):
            with self.assertRaises(ValueError):
                guard((1,1), m, 1)
        for h in (0,9,True,None):
            with self.assertRaises(ValueError):
                guard((1,1), '10000', h)
        for delays in ((1,3), (True,2), (1,), (2,2,4)):
            with self.assertRaises(ValueError):
                tune(delays)
        for a,b in (([], []), ([1], [])):
            with self.assertRaises(ValueError):
                penalties(a,b)

    def test_fixed_table(self):
        self.assertEqual([[tune((a,b)) for b in DELAYS] for a in DELAYS],
                         [[1,1,1,1], [2,2,1,1], [4,3,1,1], [1,1,4,4]])
