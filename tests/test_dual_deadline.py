import json
from pathlib import Path
import subprocess
import sys
import unittest

from examples.dual_deadline import (ARRIVALS, DATA, MASKS, baseline, budget, evaluate,
                                    finish, policy, replay, starts, validate, windows)


class Deadlines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = validate(json.loads(DATA.read_text().split(' = ')[1][:-2]))
        cls.single = next(d for d in cls.data if d[0]==1 and tuple(d[1:3])==MASKS)
        cls.paired = cls.data[-1]
        cls.src = baseline()

    def test_frontier(self):
        self.assertEqual(len(self.data),19)
        for limit,one,two in [(144,None,None),(145,None,52),(146,71,44),
                              (147,71,43),(148,69,41),(149,65,40)]:
            options = [budget(d,limit) for d in self.data[:-1]]
            self.assertEqual(min(filter(None,options),default=None),one)
            self.assertEqual(budget(self.paired,limit),two)

    def test_rejection_certificates(self):
        # For each failed contract, find one arrival at which every
        # possible release has a counterexample in the event calendar.
        for depth,q,r,rows in self.data:
            limits = [(147,70),(148,68),(149,64)] if depth==1 else [(147,42)]
            for joint,peer in limits:
                t = next(i for i,v in enumerate(policy(rows,joint)) if not v or v[2][0]-i>peer)
                options = {s:(j,p) for s,j,p,_ in rows}
                for release in range(t,t+peer-(48 if depth==1 else 25)+1):
                    s = next(k for k in range(release,release+3) if q[k%3]=='1')
                    if s-t+(48 if depth==1 else 25)>peer:
                        continue
                    j,p = options[s]
                    which = int(j[0]<=joint)
                    _,phase,*edges = (j,p)[which]
                    clocks = finish(release,phase,tuple(edges),(q,r),depth)
                    self.assertGreater(clocks[which],(joint,t+peer)[which])

    def test_overlapping_reads(self):
        a = policy(self.paired[-1],147)
        self.assertEqual(max(v[0]-t for t,v in enumerate(a)),5)
        self.assertEqual(a[34][0],39)
        self.assertEqual(a[34][2],[77,3,38,57])
        run = replay(self.src,39,3,(38,57),MASKS,depth=2)
        self.assertEqual(run['peer']-34,43)
        self.assertEqual(run['grants'][:3],[39,42,45])
        self.assertEqual(run['returns'][0],44)
        self.assertEqual(finish(39,3,(38,57),MASKS,2),(134,77))

    def test_wait_counts(self):
        self.assertEqual(policy(self.single[-1],147)[0][0],11)
        self.assertEqual(policy(self.single[-1],147)[0][2][0],71)
        for depth in (1,2):
            for s in (0,54):
                self.assertEqual(evaluate((depth,*MASKS,s,False)),
                                 next(v for v in (self.single,self.paired)[depth-1][-1] if v[0]==s))
        self.assertEqual(starts(1,'101')[-1],77)
        self.assertEqual(starts(2,'101')[-1],93)

    def test_nonmonotone_completion(self):
        rows = [[1,[147],[71],1],[4,[148],[60],1],[6,[147],[68],1],[7,[147],[68],1]]
        result = policy(rows,147)
        self.assertEqual([v[0] if v else None for v in result[:9]],[6]*7+[7,None])

    def test_errors(self):
        for bad in (True,0,-1):
            with self.assertRaises(ValueError):
                policy([],bad)
            with self.assertRaises(ValueError):
                windows(0,MASKS,depth=bad)
            with self.assertRaises(ValueError):
                finish(0,0,(),MASKS,bad)
        cmd = [sys.executable,'-B',str(Path('examples/dual_deadline.py')),'--replay']
        for args in ('2 101 1010 147 55 peer','2 011 0101 147 1 joint',
                     '1 101 1010 144 0 peer','1 101 1010 147 1 wrong'):
            self.assertEqual(subprocess.run(cmd+args.split(),capture_output=True).returncode,2)
