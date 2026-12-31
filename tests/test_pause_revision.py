"""Independent search with cached uninterrupted runs and explicit sensor errors."""
from functools import lru_cache
from itertools import combinations
import subprocess
import unittest

from examples.pause_revision import (ROOT, PHASE, PERIOD, batch, compile_plans,
                                     replay, stationary, table, timeline)


def oracle(calendars,phase=PHASE):
    plans = list(combinations(range(3,64),3))
    columns = []
    for cut in range(2,65):
        rows = batch(calendars,1,cut)

        @lru_cache(None)
        def run(start,end,q):
            elapsed = 0
            for j in range(start,end):
                elapsed += rows[j][(q+elapsed)%PERIOD][3 if not j else 1]
            return elapsed

        def cost(a,b,c):
            t = run(0,a,phase)+2
            t += run(a,b,(phase+t)%PERIOD)+2
            t += run(b,c,(phase+t)%PERIOD)+2
            return t+run(c,64,(phase+t)%PERIOD)

        columns.append([cost(*p) for p in plans])
        run.cache_clear()
    minimum = list(map(min,columns))
    losses = [tuple(t-best for t,best in zip(row,minimum)) for row in zip(*columns)]
    return minimum,plans,losses


def search(calendars,plans,losses,m,k,width,wait):
    # An inverted index from reachable bin to compatible cuts, built separately
    # for every prefix. Re-simulate the prefix, including spent gaps.
    groups = {}
    for p,row in zip(plans,losses):
        prefix = tuple(j for j in p if j <= k)
        if not wait or not prefix:
            groups.setdefault(prefix,[]).append((p,row))
    answer = []
    for group in groups.values():
        compatible = {}
        for cut in range(2,65):
            t = timeline(batch(calendars,1,cut),PHASE,True,group[0][0])[m-1][1]
            for e in range(-2,3):
                compatible.setdefault((t+e)//width,set()).add(cut-2)
        # Binary search a feasible threshold. Each bin needs at least one
        # completion whose failure mask misses every compatible cut.
        masks = [sum(1 << i for i in ids) for ids in compatible.values()]
        def feasible(limit):
            todo = masks[:]
            for _,row in group:
                fail = sum(1 << i for i,x in enumerate(row) if x > limit)
                todo = [b for b in todo if b & fail]
                if not todo:
                    return True
            return False
        lo,hi = -1,min(max(row) for _,row in group)
        while hi-lo > 1:
            mid = (lo+hi)//2
            if feasible(mid):
                hi = mid
            else:
                lo = mid
        answer.append(hi)
    return min(answer)


class Revision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = table(),stationary()
        cls.queries = [(3,3,16,0),(15,15,16,0),(15,15,16,1),(15,21,16,0),
                       (15,15,1024,0),(63,63,16,0)]
        cls.ideal,cls.p = compile_plans(cls.c,cls.queries)

    def test_independent_minimax(self):
        ideal,plans,losses = oracle(self.c)
        self.assertEqual(len(plans),35990)
        self.assertEqual(ideal,self.ideal)
        self.assertEqual(min(zip(map(max,losses),plans)),(744,(26,41,44)))
        for q,p in zip(self.queries[:4],self.p):
            self.assertEqual(search(self.c,plans,losses,*q),p['peak'])

    def test_replay_every_offset(self):
        self.assertEqual([p['peak'] for p in self.p],[626,546,594,562,744,744])
        for p in self.p:
            for plan in [p['fallback'],*p['branches'].values()]:
                self.assertEqual([j for j in plan if j<=p['locked']],
                                 [j for j in p['fallback'] if j<=p['locked']])
            self.assertEqual(max(replay(self.c,p,i,e)[0]-self.ideal[i-2]
                                 for i in range(2,65) for e in range(-2,3)),p['peak'])

    def test_direct_jobs(self):
        p = self.p[1]
        self.assertEqual(replay(self.c,p,35,2,True),(58312,[5,31,41],926))
        self.assertEqual(replay(self.c,p,7,1,True),(57500,[5,18,29],943))
        self.assertEqual(replay(self.c,p,7,2,True)[1:],([5,16,22],944))
        self.assertEqual(replay(self.c,dict(p,branches={}),11,0,True)[0]-self.ideal[9],884)

    def test_one_clock_early(self):
        # Use the existing policy verbatim. Recompute only the reference.
        rows = batch(self.c,1,15)
        phase = PHASE-1
        p = self.p[1]
        t = timeline(rows,phase,True,p['fallback'])[14][1]
        self.assertEqual(t,924)
        plan = p['branches'][str(t//16)]
        self.assertEqual(plan,[5,31,41])
        def duration(path,direct=False):
            trace = timeline(rows,phase,True,path,self.c if direct else None)
            return trace[-1][2]+1-phase
        best,path = min((duration(a),a) for a in combinations(range(3,64),3))
        self.assertEqual(best,57501)
        self.assertEqual(duration(path,True),best)
        self.assertEqual(duration(plan,True)-best,1452)
        self.assertEqual(duration(p['common'],True)-best,818)

    def test_pair_and_boundaries(self):
        ideal,plans = compile_plans(self.c,[(3,3,16,0),(3,3,16,1),(3,3,65535,0),
                                             (60,60,1,1)],pair=True)
        self.assertEqual(ideal,[57500,58178])
        self.assertEqual([(p['frozen'],p['peak']) for p in plans[:3]],
                         [(150,44),(182,44),(150,150)])
        self.assertEqual(plans[3]['fallback'],[61,62,63])
        ideal,plans = compile_plans(self.c,[(3,3,1,0)],True,0,0,0)
        for cut,v in zip((2,64),ideal):
            rows = batch(self.c,0,cut)
            self.assertLessEqual(v,timeline(rows,0,False,plans[0]['common'])[-1][2]+1)

    def test_bad_input(self):
        for q in [(2,3,16,0),(15,14,16,0),(3,64,16,0),(3,3,0,0),(3,61,1,1),(4,4,1,2)]:
            with self.assertRaises(subprocess.CalledProcessError):
                compile_plans(self.c,[q],pair=True)
        for raw in ('2112 1 1 1','0 1 1 1 2','0 1 1 1 65534','0 1 1 1 4'):
            self.assertEqual(subprocess.run([ROOT/'build/pause-revision'],input=raw,text=True).returncode,2)
