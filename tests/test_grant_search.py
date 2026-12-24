"""Cross-check the partition without a pending-count or prefix shortcut."""
from collections import Counter
from dataclasses import replace
from itertools import combinations
import unittest

from examples.grant_search import captures, conflict, difference, partition, wide


class GrantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = replace(conflict(), delay=21)
        cls.ref, = captures([wide(cls.base)])

    def test_small_domains(self):
        # Include reset, useful grants, harmless grants, and the last open edge.
        for domain in [(0, 3, 45, 63, 65, 85, 110, 128, 175),
                       (63, 68, 85, 88, 115, 130, 133)]:
            counts, winners, _, _, _, _, _ = partition(self.base, self.ref, domain, 4)
            matches = []
            for size in range(5):
                schedules = list(combinations(domain, size))
                jobs = [wide(self.base, g) if g else self.base for g in schedules]
                hist = Counter()
                for g, run in zip(schedules, captures(jobs), strict=True):
                    edge = difference(self.ref, run)
                    hist[edge] += 1
                    if edge == -1:
                        matches.append(g)
                self.assertEqual(hist, counts[size])
            self.assertEqual(matches, winners)

    def test_inert_grants_do_not_change_the_prefix(self):
        a, b, c = captures([self.base, wide(self.base, (0, 3)), wide(self.base, (63,))])
        self.assertEqual(a, b)
        self.assertEqual(a.rows[:63], c.rows[:63])
        self.assertEqual(a.debt[:64], c.debt[:64])
        self.assertEqual(a.debt[63], 2)
        self.assertNotEqual(a.debt[64], c.debt[64])
        self.assertEqual(difference(self.ref, a), 69)
        self.assertEqual(difference(self.ref, c), 92)

    def test_empty_and_invalid_domain(self):
        counts, winners, levels, *_ = partition(self.base, self.ref, (), 0)
        self.assertEqual((counts, winners, levels), ([{69:1}], [], [1]))
        for grants in ((63,63), (68,63), (-1,), (1,), (180,), (False,)):
            with self.assertRaisesRegex(ValueError, 'domain'):
                partition(self.base, self.ref, grants, 1)
        with self.assertRaisesRegex(ValueError, 'budget'):
            partition(self.base, self.ref, (63,), 2)
        with self.assertRaisesRegex(ValueError, 'width one'):
            partition(wide(self.base), self.ref, (63,), 1)

    def test_terminal_and_product(self):
        r = self.ref
        self.assertEqual(difference(r, replace(r, rows=r.rows[:-1])), 175)
        self.assertEqual(difference(r, replace(r, result=175)), 176)
        with self.assertRaisesRegex(ValueError, 'different product'):
            difference(r, replace(r, values=()))
