import json
import subprocess
import unittest

from examples.latency_jitter import (BINARY, DATA, LIMITS, MASKS, STARTS, baseline,
                                     delays, direct, finish, policy, replay, search,
                                     windows, witness)


class LatencyJitter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(DATA.read_text().split(' = ')[1][:-2])
        cls.src = baseline()

    def test_tables(self):
        self.assertEqual([d['limit'] for d in self.data],list(LIMITS))
        for d in self.data:
            self.assertEqual([v[0] for v in d['rows']],STARTS)
            for t,s in enumerate(d['starts']):
                best = min((p[0]-t,x) for x,j,p,_ in d['rows'] if x>=t and j[0]<=147)
                self.assertEqual(s,best[1])
        for d,misses in zip(self.data,[[0,23,26],[0,0,7],[0,0,0]],strict=True):
            for traffic,count in zip(self.data,misses,strict=True):
                outcomes = [traffic['rows'][STARTS.index(s)] for s in d['starts']]
                self.assertEqual(sum(j[0]>147 for _,j,p,c in outcomes),count)
                self.assertTrue(all(p[0]-t<=65 for t,(_,j,p,c) in enumerate(outcomes)))

    def test_mixed_is_worse_than_both_endpoints(self):
        for s,expected in [(47,[144,149,144]),(48,[144,144,144])]:
            runs = [replay(self.src,s,3,(13,84),depth=2,delays=delays(m))
                    for m in (0,64,255)]
            self.assertEqual([r['joint'] for r in runs],expected)
            if s==47:
                self.assertEqual(runs[0]['grants'],runs[1]['grants'])
                self.assertEqual([r['returns'][6] for r in runs[:2]],[74,76])
                self.assertEqual([r['deliveries'][3] for r in runs[:2]],[78,83])
                self.assertIn([76,'peer'],runs[1]['collisions'][1])

    def test_exact_counts(self):
        for start in (0,47,93):
            reference = [direct((start,m)) for m in [0]+[1<<i for i in range(8)]]
            for n in (0,1):
                merged = search((start,n))
                for phase,row in enumerate(merged):
                    raw = [v[phase] for v in reference[:1+8*n]]
                    self.assertEqual((row[0],row[4],row[8]),
                                     (max(v[0] for v in raw),max(v[1] for v in raw),
                                      sum(v[2] for v in raw)))
        rows = search((47,8))
        self.assertEqual(witness(rows,0),[149,3,64,13,84])

    def test_robust_bound(self):
        table = self.data[-1]
        chosen = policy(table['rows'],147)
        self.assertEqual(max(v[2][0]-t for t,v in enumerate(chosen)),48)
        self.assertEqual(max(v[0]-t for t,v in enumerate(chosen)),7)
        # Arrival 25 rules out a 47-clock peer contract. Any later
        # release needs at least 25 clocks even with the port all open.
        for s,j,p,_ in table['rows']:
            if 25<=s<=47:
                w = j if j[0]>147 else p
                a,b = finish(s,w[1],w[3:],MASKS,2,delays=delays(w[2]))
                self.assertTrue(a>147 or b-25>47)

    def test_invalid(self):
        for bad in (-1,256,True):
            with self.assertRaises(ValueError):
                delays(bad)
        for bad in ((5,)*7,(6,)*9,(5,)*7+(7,),(5,)*7+(True,)):
            with self.assertRaises(ValueError):
                finish(0,0,(),MASKS,2,delays=bad)
            with self.assertRaises(ValueError):
                windows(0,MASKS,depth=2,delays=bad)
        for line in ('','0 0','-1 0 0','95 0 8','0 5 1','0 0 2','0 0 8 x'):
            self.assertEqual(subprocess.run([BINARY],input=line,text=True,
                                             capture_output=True).returncode,2)
        for word in ('','5555555','55555557','666666666'):
            self.assertEqual(subprocess.run([BINARY.parent/'recovery-grid','--jitter'],
                             input='1 2 3 4 5 6 7 8 2 1 101 1010 0 47 '+word,
                             text=True,capture_output=True).returncode,2)
