"""How much of the offline advantage requires seeing future resets?"""
import csv
from itertools import combinations, product
from pathlib import Path
import unittest

from examples.reserve_study import schedules


def histories(cuts):
    for edge in range(19, 32):
        yield edge, tuple(t for t in cuts if t <= edge)


def causal_bounds(period, count):
    """Upper bounds, without assuming that a common prefix is sufficient.

    On two feasible inputs indistinguishable at edge t, any deterministic
    policy meeting both deadlines must produce the same prefix through t.
    Intersect the legal prefixes, allowing every later choice to be ideal.
    """
    feasible = {}
    shared = {}
    for size in range(3):
        for cuts in combinations(range(19, 32), size):
            paths = list(schedules(period, count, cuts))
            if not paths:
                continue
            feasible[cuts] = paths
            for key in histories(cuts):
                length = key[0] - 18
                prefixes = {s[:length] for s in paths}
                if key in shared:
                    shared[key].intersection_update(prefixes)
                else:
                    shared[key] = prefixes

    bounds = {}
    for cuts, paths in feasible.items():
        candidates = paths
        for key in histories(cuts):
            length = key[0] - 18
            candidates = [s for s in candidates if s[:length] in shared[key]]
        bounds[cuts] = max(s.count('R') for s in candidates)
    return bounds


class CausalTests(unittest.TestCase):
    def test_common_prefix_limit(self):
        with (Path(__file__).resolve().parents[1] / 'examples/reserve.csv').open() as f:
            rows = list(csv.DictReader(f))
        totals = []
        for period, count in product(range(2, 5), range(3, 6)):
            bounds = causal_bounds(period, count)
            observed = {}
            prefixes = {}
            for row in rows:
                if (int(row['period']), int(row['copies'])) != (period, count):
                    continue
                cuts = tuple(int(row[k]) for k in ('reset_a', 'reset_b') if int(row[k]))
                path = row['reserve2']
                self.assertEqual(bool(path), cuts in bounds)
                if not path:
                    continue
                self.assertIn(path, list(schedules(period, count, cuts)))
                for key in histories(cuts):
                    prefix = path[:key[0] - 18]
                    self.assertEqual(prefixes.setdefault(key, prefix), prefix)
                observed[cuts] = path.count('R')
            # The measured prefixes are consistent, legal and meet every
            # individual upper bound. This supplies a simultaneous witness.
            self.assertEqual(observed, bounds)
            totals.append(sum(bounds.values()))
        self.assertEqual(totals, [200, 144, 69, 73, 22, 0, 22, 0, 0])

    def test_no_reset_still_has_a_cost(self):
        plain = list(schedules(2, 3, ()))
        interrupted = list(schedules(2, 3, (28, 30)))
        # All observations through edge 27 are identical. At most four
        # handshakes are available by then. Two must be copies.
        common = {s[:9] for s in interrupted}
        self.assertEqual(max(s.count('R') for s in plain), 4)
        self.assertEqual(max(s.count('R') for s in plain if s[:9] in common), 2)
