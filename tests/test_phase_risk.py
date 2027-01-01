"""Exercise every launch, including the stalled prefixes that the solver skips."""
import itertools
from math import lcm
import unittest
from unittest.mock import patch

from fair_sweep import audit, check
from fair_bus import chain, capture
from wait_bounds import monitor, table, workload
from phase_risk import solve


def left(mask, start):
    return ''.join(mask[(start+i) % len(mask)] for i in range(len(mask)))


def winners(costs):
    return [i for i, value in enumerate(costs) if value == min(costs)]


class RiskTests(unittest.TestCase):
    def test_physical_grid(self):
        # Include all eight pilot sweeps, unequal periods, a repeated mask
        # and a nontrivial common divisor with unequal lengths.
        cases = [('10000000','10000000'), ('11000000','10010000'),
                 ('1010000','1000100'), ('11100000','11000000'),
                 ('110010000101','001001101100'), ('001','01001'),
                 ('1010','010010'), ('0100','100011'), ('1','1')]
        cells = calls = quick = 0
        for a, b in cases:
            for guarded in (False, True):
                full = solve(a, b, guarded=guarded, complete=True)
                fast = solve(a, b, guarded=guarded)
                calls += full.calls
                quick += fast.calls
                self.assertLessEqual(fast.calls, full.calls)
                self.assertFalse(fast.grid)
                # Enumerate even the equivalent phases of non-primitive masks.
                costs = []
                for s in range(len(b)):
                    times = []
                    for t in range(lcm(len(a), len(b))):
                        x, y = left(a,t), left(b,t+s)
                        cfg = workload(x,y)
                        if guarded:
                            cfg = dict(chain(),bus='fair',pack_ahead='guarded',
                                       read=x,write=y,reset=9999)
                        run = capture(**cfg)
                        audit(cfg, run)
                        check(cfg, run)
                        self.assertFalse(monitor(cfg, run)[1])
                        actual = len(run['trace'])
                        self.assertEqual(actual, full.grid[s][t % full.period],
                                         (a,b,guarded,s,t))
                        times.append(actual)
                        cells += 1
                    costs.append(max(times))
                for r in (fast, full):
                    self.assertEqual((r.worst, r.shifts), (min(costs), winners(costs)))
        print(f'{cells} direct C++ jobs, {calls} complete-grid runs, {quick} minimax runs')

    def test_all_short_masks(self):
        # Small deterministic stand-in for suffix cost. No class reduction
        # in the reference. Allow ties and impose each distinct service cap.
        def cost(x, y, guarded):
            self.assertEqual(x[0], '1')
            return 10 + (int((x*12)[:12],2) + int((y*12)[:12],2)) % 7
        masks = [format(k, f'0{n}b') for n in range(1,5) for k in range(1,2**n)]
        count = 0
        for a,b in itertools.product(masks, repeat=2):
            bounds, costs = [], []
            for s in range(len(b)):
                bounds.append(max(map(max, table(a, left(b,s)))))
                times = []
                for t in range(lcm(len(a),len(b))):
                    first = t
                    while a[first % len(a)] != '1':
                        first += 1
                    times.append(first-t+cost(left(a,first),left(b,first+s),False))
                costs.append(max(times))
            for cap in sorted(set(bounds)):
                feasible = [c if limit <= cap else float('inf') for c,limit in zip(costs,bounds)]
                r = solve(a,b,cap=cap,evaluate=cost)
                self.assertEqual(r.bounds, bounds)
                self.assertEqual((r.worst,r.shifts), (min(feasible),winners(feasible)),(a,b,cap))
                count += 1
        print(count, 'short mask and cap comparisons with synthetic suffix costs')

    def test_tradeoff(self):
        a,b = '110010000101','001001101100'
        r = solve(a,b,complete=True)
        self.assertEqual(winners([row[0] for row in r.grid]), [3])
        self.assertEqual((r.grid[3][0],max(r.grid[3]),r.shifts,r.worst), (91,101,[10],96))
        self.assertEqual((r.calls,solve(a,b).calls), (60,39))
        for complete in [False, True]:
            c = solve(a,b,cap=5,complete=complete)
            self.assertEqual((c.shifts,c.worst), ([7],99))
        self.assertEqual(solve('1010000','1000100',cap=5).shifts,[1,3,6])

    def test_maximum_period(self):
        a, b = '1'+'0'*62, '1'+'0'*63
        r = solve(a,b,complete=True)
        self.assertEqual((r.period,r.calls,r.worst), (4032,64,2050))
        self.assertEqual(r.shifts,list(range(64)))
        self.assertTrue(all(max(row)==2050 for row in r.grid))
        for s,t in [(0,0),(0,1),(0,4031),(63,377),(2,190),(1,63)]:
            cfg = workload(left(a,t),left(b,t+s))
            run = capture(**cfg)
            check(cfg,run)
            audit(cfg,run)
            self.assertEqual(len(run['trace']),r.grid[s][t])
        self.assertEqual(r.grid[2][190],2050)

    def test_reject(self):
        for bad in ('', '10x', '000', '1'*65, None):
            with self.assertRaises(ValueError):
                solve(bad,'1')
        for cap in (True,-1,0,1.5,1):
            with self.assertRaises(ValueError):
                solve('1','1',cap=cap)
        with self.assertRaisesRegex(ValueError,'horizon'):
            solve('01','1',evaluate=lambda *args: 9998)
        with patch('phase_risk.capture',return_value={'trace':[dict(panel='A',valid=True,
                                                                    ready=False)]}):
            with self.assertRaisesRegex(ValueError,'immediate'):
                solve('1','1')
