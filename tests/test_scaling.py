"""Compare budget breakpoints with exhaustive byte splits and port calendars."""
import json
import random
from itertools import product
import unittest

from scaling import profiles, best
from test_model import operands, encode, invoke
from test_stream import oracle


class ScalingTests(unittest.TestCase):
    def test_no_pruning_reference(self):
        rng = random.Random(3001)
        trials = 0
        for m,k,n,p,width,cap in [(3,1,4,1,2,10),(5,2,4,2,3,23),(3,3,8,3,5,36),
                                  (6,2,5,2,1,24),(7,3,5,3,16,32),(2,4,3,1,3,21)]:
            a,b = operands(m,k,n,rng)
            table = {}
            # Try even byte counts that never reach a complete packed beat.
            for slots in range(2,cap//(p*k)+1):
                for stage,order in product(range(cap-slots*p*k+1),('row','col','snake')):
                    _,_,log,stats = oracle(a,b,p,order,slots,width,stage,0,'1','1',-1)
                    cost = p*k*slots+stage
                    key = len(log),cost,stats['read_bytes'],slots,order
                    table[cost] = min(table.get(cost,key),key)
                    trials += 1
            curve = profiles(m,k,n,p,width,cap)
            for budget in range(cap+1):
                truth = min((x for cost,x in table.items() if cost<=budget),default=None)
                feasible = [x for x in curve if x['used']<=budget]
                got = tuple(feasible[-1][key] for key in ('cycles','used','reads','slots','order')) if feasible else None
                self.assertEqual(got,truth,(m,k,n,p,width,budget))
        self.assertGreater(trials,300)

    def test_exact_switch(self):
        for cap,fast,slow in [(256,1994,2062),(273,1994,1998),(274,1994,1990)]:
            rows = best(24,16,24,2,cap)
            self.assertEqual((rows[5]['cycles'],rows[7]['cycles']),(fast,slow))
            self.assertEqual(min(rows,key=lambda x:x['cycles'])['p'],8 if cap==274 else 6)
        self.assertEqual((rows[5]['stage'],rows[7]['stage']),(52,18))
        self.assertEqual((rows[5]['hidden'],rows[7]['hidden']),(390,72))

    def test_compiled_with_irregular_panels(self):
        rng = random.Random(307)
        for idx in range(48):
            m,k,n = [rng.randint(1,22) for _ in range(3)]
            p = idx%16+1
            width = rng.choice([1,2,3,5,7,16,65536])
            a,b = operands(m,k,n,rng)
            points = profiles(m,k,n,p,width,rng.randint(2*p*k,7*p*k))
            for x in (points[0],rng.choice(points),points[-1]):
                args = ['--resume','1','--size',str(p),'--order',x['order'],'--cache',str(x['slots']),
                        '--stage',str(x['stage']),'--bandwidth',str(width)]
                proc = invoke(encode(a,b),*args)
                self.assertEqual(proc.returncode,0,proc.stderr)
                stats = json.loads(proc.stdout)['stats']
                self.assertEqual((stats['cycles'],stats['read_bytes'],stats['peak_bytes']),
                                 (x['cycles'],x['reads'],x['stage']))
                self.assertEqual(x['compute']*p*p,m*k*n+x['clipped']+x['wave'])

    def test_limits(self):
        self.assertEqual(best(1,1,1,1,1),[])
        self.assertEqual(profiles(1,128,1,16,1,4095),[])
        self.assertEqual(profiles(1,128,1,16,65536,4096)[0]['cycles'],131)
        for i,bad in enumerate([129,0,False,17,65537,-1]):
            args = [1,1,1,1,1,2]
            args[i] = bad
            with self.assertRaises(ValueError):
                profiles(*args)
