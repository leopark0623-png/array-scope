"""Check the planner with suffix DP, exhaustive subsets and direct signed jobs."""
from itertools import combinations
from math import comb
import subprocess
import unittest

from examples.finite_schedule import ROOT, PERIOD, best, capture, replay, table


def exhaustive(rows, start, n, delayed, k, width):
    # Walk the selected boundary list without using the replay functions.
    first = rows[start][3 if delayed else 1]
    fastest = None
    for subset in combinations(range(1, n), k):
        now = start + first
        for j in range(1, n):
            if j in subset:
                now += width
            now += rows[now % PERIOD][1]
        if fastest is None or now < fastest:
            fastest, witness, ways = now, subset, 1
        elif now == fastest:
            ways += 1
    return fastest-start, witness, ways


def reverse(rows, n, k, width):
    payload = f'{n} {k} {width}\n'+''.join(f'{r[1]} {r[3]}\n' for r in rows)
    out = subprocess.check_output([ROOT/'build/finite-oracle'], input=payload, text=True)
    answers = []
    for line in out.splitlines():
        t, count, mask = map(int, line.split())
        path = tuple(j for j in range(1, n) if (mask >> (63-j)) & 1)
        answers.append((t, path, count))
    return answers


def result(plan):
    return plan.clocks, plan.after, plan.ways


class Schedules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = table()

    def test_all_launches(self):
        ref = reverse(self.rows, 64, 3, 2)
        self.assertEqual(len(ref), 2*PERIOD)
        for p in range(PERIOD):
            for d in (False, True):
                plan = best(self.rows, p, 64, d, 3, 2)
                self.assertEqual(result(plan), ref[2*p+d], (p, d))
                g = [2 if j in plan.after else 0 for j in range(1, 64)]
                self.assertEqual(sum(g), 6)
                self.assertEqual(replay(self.rows, p, 64, g, d)[-1]+1-p, plan.clocks)

    def test_shared(self):
        from examples.shared_schedule import search
        first, second, uniform, phases = search(self.rows)
        self.assertEqual((first, second, uniform, phases),
                         ((1248, (17, 32, 51)), (1254, (19, 34, 53)), 1854, 368))
        payload = '64 3 2\n'+''.join(f'{r[1]} {r[3]}\n' for r in self.rows)
        out = subprocess.check_output([ROOT/'build/finite-oracle', '--robust'],
                                      input=payload, text=True)
        self.assertEqual(list(map(int, out.split())),
                         [first[0], *first[1], second[0], *second[1], uniform])
        for p, d, pattern, loss in [(1192, False, first[1], 1248), (1190, True, first[1], 1248),
                                    (872, False, (16, 32, 48), 1854), (868, True, (16, 32, 48), 1854)]:
            opt = best(self.rows, p, 64, d, 3, 2)
            for subset, expected in [(pattern, opt.clocks+loss), (opt.after, opt.clocks)]:
                gaps = [2 if j in subset else 0 for j in range(1, 64)]
                self.assertEqual(replay(self.rows, p, 64, gaps, d, True)[-1]+1-p, expected)

    def test_brute_force(self):
        for n in range(1, 11):
            for k in range(n):
                for p in (0, 1, 10, PERIOD-1):
                    for d in (False, True):
                        for w in (1, 2, PERIOD+3):
                            self.assertEqual(result(best(self.rows, p, n, d, k, w)),
                                             exhaustive(self.rows, p, n, d, k, w))
        for d in (False, True):
            self.assertEqual(result(best(self.rows, 0, 64, d, 3, 2)),
                             exhaustive(self.rows, 0, 64, d, 3, 2))

    def test_direct(self):
        obj = capture((ROOT/'examples/split-pauses.json').read_text())
        for d, fixed, target, where in [(False, 58496, 57358, (14, 24, 61)),
                                        (True, 58156, 57448, (10, 28, 38))]:
            self.assertEqual(replay(self.rows, **obj, delayed=d, direct=True)[-1]+1, fixed)
            self.assertEqual(result(best(self.rows, 0, 64, d, 3, 2)), (target, where, 2))
            gaps = [2 if j in where else 0 for j in range(1, 64)]
            self.assertEqual(replay(self.rows, 0, 64, gaps, d, True)[-1]+1, target)
            # Nonperiodic trace, odd launches, wraparound and a long pause.
            times = replay(self.rows, 2111, 7, [1, 0, 2, 65535, 0, 9], d, True)
            self.assertEqual(len(times), 7)
            self.assertTrue(all(t%2 == 1 for t in times))
        bad = [r[:] for r in self.rows]
        bad[0][1] += 2
        with self.assertRaises(AssertionError):
            replay(bad, 0, 1, [], False, True)

    def test_count_and_ties(self):
        constant = [[2+p%2]*5 for p in range(PERIOD)]
        want = 190, tuple(range(1, 32)), comb(63, 31)
        self.assertEqual(result(best(constant, 0, 64, False, 31, 2)), want)
        self.assertEqual(reverse(constant, 64, 31, 2)[0], want)
        for n, k, w in [(1, 0, 1), (64, 63, 65535), (64, 31, 1)]:
            ref = reverse(self.rows, n, k, w)
            for p in (0, 2111):
                for d in (False, True):
                    self.assertEqual(result(best(self.rows, p, n, d, k, w)), ref[2*p+d])

    def test_contract(self):
        valid = '{"start":0,"jobs":1,"gaps":[]}'
        self.assertEqual(capture(valid)['gaps'], [])
        for bad in ('{}', '[]', '{', valid[:-1]+',"start":0}', valid[:-1]+',"extra":0}',
                    valid.replace('[]', 'null'), valid.replace('[]', '[0]')):
            with self.assertRaises(ValueError):
                capture(bad)
        for value in (None, [], [True], [2.0], [-1], [65536], [0, 0], '0'):
            with self.assertRaises(ValueError):
                replay(self.rows, 0, 2, value, False)
        for index, values in enumerate(([-1, PERIOD, True], [0, 65, 1.0], [0, None],
                                        [-1, 2, True], [0, 65536, 2.0])):
            for value in values:
                args = [0, 2, False, 1, 1]
                args[index] = value
                with self.assertRaises(ValueError):
                    best(self.rows, *args)
        for bad in ('1 0 1', '0 0 1', '64 64 2', '64 1 2\n2 3'):
            proc = subprocess.run([ROOT/'build/finite-oracle'], input=bad, text=True)
            self.assertEqual(proc.returncode, 2)
