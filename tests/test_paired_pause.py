"""Cross-check the controller, its storage format and an information bound."""
from itertools import combinations, product
from math import comb
import subprocess
import unittest

from examples.paired_pause import (ERRORS, FIXED, MODES, PERIOD, ROOT, compile_plans,
                                   controller, direct, packed, scenarios, sweep, table)
from test_finite_schedule import reverse


class Paired(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = table()
        cls.cases = list(scenarios(cls.rows))

    def test_no_better_peak(self):
        # All members can produce the same pair of reported bins (110,115).
        # Independently optimize the full-information comparator.
        reference = reverse(self.rows, 64, 3, 2)
        self.assertEqual([v[0] for v in reference], [v[3] for v in self.cases])
        group = set()
        for (p, _, t, _), ref in zip(self.cases, reference):
            q = (p+t) % PERIOD
            if 878 <= t <= 889 and 918 <= self.rows[q][1] <= 929:
                group.add((q, ref[0]-t))
        group = sorted(group)
        self.assertEqual(len(group), 82)
        rejected = 0
        for plan in combinations(range(3,64), 3):
            for q, minimum in group:
                now = q
                for j in range(1,64):
                    if j in plan:
                        now += 2
                    now += self.rows[now % PERIOD][1]
                if now-q-minimum >= 1234:
                    rejected += 1
                    break
            else:
                self.fail(f'found an improvement {plan}')
        self.assertEqual(rejected, 35990)

    def test_codes(self):
        source = ''.join(f'{i}\n' for i in range(35990))
        lines = subprocess.check_output([ROOT/'build/paired-pause','--decode'],
                                        input=source, text=True).splitlines()
        self.assertEqual(len(lines), 35990)
        for i,line in enumerate(lines):
            a,b,c = map(int, line.split())
            self.assertTrue(3 <= a < b < c < 64)
            self.assertEqual(a-3+comb(b-3,2)+comb(c-3,3), i)

    def test_layout_and_lookup(self):
        plans = []
        for mode in MODES:
            cap, lut = compile_plans(self.rows, mode)
            self.assertEqual(cap, 1234)
            plans.append(lut)
        self.assertEqual(packed(*plans), (ROOT/'src/paired_plans.inc').read_text())
        first, second, pair = plans
        reachable = {((t+e)//8, (self.rows[(p+t)%PERIOD][1]+f)//8)
                     for p,_,t,_ in self.cases for e,f in product(ERRORS,repeat=2)}
        self.assertEqual(set(pair), reachable)
        self.assertEqual(len(pair), 98)
        # Every possible low-bit combination, holes, adjacent bins and extremes.
        calls = list(product(range(864,984),range(872,976)))+[(1,65535),(65535,1)]
        for (t,u), answers in zip(calls,controller(calls)):
            x,y = t//8,u//8
            self.assertEqual(answers, (first.get(x,FIXED), second.get(y,FIXED),
                                       pair.get((x,y),FIXED)))

    def test_excess(self):
        rows = list(sweep(self.rows))
        self.assertEqual(len(rows), 105600)
        clean = [r for _,_,e,f,r in rows if e == f == 0]
        losses = [r for *_,r in rows]
        self.assertEqual(len(clean), 4224)
        self.assertGreaterEqual(min(map(min, losses)), 0)
        self.assertEqual(list(map(sum,zip(*clean))), [3451702,3322420,3106170,3454022])
        self.assertEqual(list(map(sum,zip(*losses))), [86398300,83494200,78755318,86350550])
        self.assertEqual(list(map(max,zip(*losses))), [1234,1234,1234,1248])
        delta = [r[2]-r[0] for r in clean]
        self.assertEqual((min(delta),max(delta)), (-1008,924))
        self.assertEqual((sum(x<0 for x in delta),sum(x>0 for x in delta)), (1841,973))

    def test_replay(self):
        for args, expected in [
                ((1796,True,0,0), (1088,468,80,858)),
                ((1534,False,0,0), (258,1116,1182,1182)),
                ((306,True,-2,2), (288,1212,1212,816))]:
            _, report = direct(self.rows,*args)
            self.assertEqual(tuple(v[2] for v in report.values()), expected)
        self.assertEqual(direct(self.rows,797,False,-2,-2)[1]['pair'][2], 1234)

    def test_errors(self):
        for args in [(0,True,3,0),(1,False,0,-3),(2112,False,0,0)]:
            with self.assertRaises(ValueError):
                direct(self.rows,*args)
        for flags, data in [([], '0 1'), ([], '1 65536'), ([], '10 1 x'), ([], '9'),
                            (['--decode'],'35990'), (['--decode'],'-1')]:
            self.assertEqual(subprocess.run([ROOT/'build/paired-pause', *flags],
                             input=data, text=True, capture_output=True).returncode, 2)
        for flags in [('bad',), ('pair','first')]:
            self.assertEqual(subprocess.run([ROOT/'build/compile-feedback', *flags],
                             input=b'').returncode, 2)
