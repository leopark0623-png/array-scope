"""Independent complete grant calendars for small prefix-cost checks."""
from itertools import combinations, product
import unittest

from test_model import EXE, invoke
from examples.launch_study import capture, stimulus
from examples.regret_study import GRID, replay, study
from verify.launch import Job
from verify.prediction import decisions
from verify.regret import attribute


def calendar(job,grants):
    # Schedule the entire set of replies by due order, then reconstruct
    # in-order retirement, slot reuse and all voluntary waits.
    transfer = {}
    t = -1
    for due,i in sorted((i+job.flight[i%len(job.flight)],i) for i in grants):
        t = max(t+1,due)
        while job.ready[t%len(job.ready)]=='0':
            t += 1
        transfer[i] = t
    retire = -1
    free = [0,0]
    used = [[],[]]
    for s,end in job.history:
        used[s].append(end)
    pref = 1-job.history[-1][0] if job.rotate and job.history else 0
    depth = 1<<job.bits
    waits = []
    cursor = job.begin
    for i in grants:
        earliest = [max(cursor,free[s],used[s][-depth]+job.guard if len(used[s])>=depth else 0)
                    for s in (0,1)]
        if min(earliest)>i:
            return None
        waits.extend(range(min(earliest),i))
        s = pref if earliest[pref]<=i else 1-pref
        retire = max(retire+1,transfer[i])
        used[s].append(transfer[i])
        free[s] = retire
        if job.rotate:
            pref = 1-s
        cursor = i+1
    return retire,tuple(waits)


class RegretTests(unittest.TestCase):
    def test_exhaustive(self):
        checked = 0
        for f,m,b,r,h in product(((1,3),(3,1,2)),('1','101'),(0,1),(False,True),
                                 ((),((0,4),(1,3)))):
            job = Job(3,4,f,m,3,b,r,h)
            paths = {}
            best = {}
            for grants in combinations(range(job.begin,job.begin+11),4):
                result = calendar(job,grants)
                if result is None or result[0]>job.begin+11:
                    continue
                end,waits = result
                paths[waits] = end
                for edge in range(job.begin,grants[-1]+2):
                    key = edge,tuple(i for i in grants if i<edge)
                    best[key] = min(best.get(key,end),end)
            self.assertTrue(paths)
            for waits,end in paths.items():
                opt,rows = attribute(job,end,waits)
                self.assertEqual(opt,min(paths.values()))
                grants = []
                for t,x,y,left,right in rows:
                    self.assertEqual(x,best[t,tuple(grants)])
                    if t not in waits:
                        grants.append(t)
                    self.assertEqual(y,best[t+1,tuple(grants)])
                    self.assertEqual((paths[left],paths[right]),(x,y))
                checked += 1
        self.assertGreater(checked,500)

    def test_inclusive_age(self):
        args = GRID[444][0]
        for limit,expected in ((5,'issue'),(6,'defer')):
            run = capture(EXE,*args,predict=(1,0),sample='range',max_age=limit)[2]
            self.assertEqual(next(e[-1] for e in decisions(run) if e[0]==23),expected)
        self.assertEqual(next(e for e in decisions(run) if e[0]==24)[-1],'forced')

    def test_hold_and_reset(self):
        args = (8,(1,),'0001',7,2,1,True)
        run = capture(EXE,*args,predict=(0,4),sample='range',max_age=2)[2]
        self.assertEqual(run['training'][0],[19,15,1,1])
        self.assertEqual([e for e in decisions(run) if 7<e[0]<=19],
                         [(15,0,0,'issue'),(16,0,0,'issue'),(19,0,0,'issue')])

    def test_invalid(self):
        raw,flags = stimulus(*GRID[444][0])
        for opt in ('--max-age 1','--predict-from 1 --max-age 4',
                    '--predict-from 1 --sample-at range --max-age 0',
                    '--predict-from 1 --sample-at range --max-age 65'):
            p = invoke(raw,*flags,*opt.split())
            self.assertEqual((p.returncode,p.stdout),(2,''))
        run = replay(EXE,444,'expire')[2]
        for value in (True,0,65,None):
            with self.assertRaises(ValueError):
                list(decisions(dict(run,max_age=value)))
        job = Job(3,4,(1,),'1',1,0,False)
        for end,delays in ((3,()),(9,(3,3)),(9,(11,)),(6,()),(300,())):
            with self.assertRaises(ValueError):
                attribute(job,end,delays)

    def test_witnesses(self):
        row,policies = study(EXE,445)
        self.assertEqual(row[9:17],[85,109,20,0,4,0,12,23])
        self.assertEqual([(t,y-x) for t,_,_,_,_,_,x,y,*_ in policies['range'] if y>x][:3],
                         [(23,2),(25,2),(30,2)])
        self.assertEqual(len(GRID),984)
        self.assertEqual(len(set(args for args,_,_ in GRID)),984)
