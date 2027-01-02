"""Verify all price tuples, masks, cutoffs and branch transitions."""
from itertools import islice
import subprocess
import unittest

import batch_pair
from decision_work import check_prefix
from hybrid_grant import (FULL, PRICES, boundaries, capture, cost, demand, experiment,
                          finish, mixed, prior, replay, run, sync)
from test_tile_forecast import rectangles, validate


class Hybrid(unittest.TestCase):
    def test_deadlines(self):
        expected = [[515,512,512],[515,515,512],[278,278,297],[371,371,684]]
        for i,(pairs,pause,space) in enumerate(boundaries()):
            k, = pairs
            case = replay(pairs,pause,space)
            self.assertEqual([row[0] for row in case],expected[i])
            for policy,row in enumerate(case):
                for limit in (row[0]-1,row[0],512):
                    rows,logs,info = run(pairs,pause,policy,limit=limit,space=space)
                    self.assertEqual(finish(rows[k]),row[5] if row[0]>limit else row[4])
                    self.assertEqual(cost(logs[k]),min(limit,row[0]))
            if i==3:
                for policy,mask in enumerate((1,1,2)):
                    rows,_,info = run(pairs,pause,policy,space=space)
                    self.assertEqual(info[k][4],mask)
                    self.assertEqual(finish(rows[k]),634 if policy==2 else 610)
            if i==2:
                self.assertEqual([r[1:4] for r in case],[[0,60,7]]*3)
                self.assertEqual([r[6] for r in case],[6,6,17])

    def test_price_grid(self):
        jobs = dict(islice(mixed(),32))
        for p,pause,space in boundaries():
            jobs.update(p)
        fixed = capture(jobs,7,-1,3,matrix=True,drain=True)
        ref = capture(jobs,7,0,7,matrix=True,drain=True)
        validate(jobs,7,0,ref)
        for policy in range(3):
            unit,logs,info = run(jobs,7,policy,limit=FULL)
            self.assertEqual(unit,ref)
            for prices in PRICES:
                rows,trace,report = run(jobs,7,policy,prices)
                for k in jobs:
                    n = demand(cost(logs[k]),info[k][9:],prices)
                    self.assertEqual(rows[k],fixed[k] if n>512 else unit[k])
                    self.assertEqual(cost(trace[k]),min(n,512))
                    if n<=512:
                        self.assertEqual(report[k],info[k])

    def test_interruptions(self):
        case,pause,space = list(boundaries())[2]
        job, = case.values()
        prices = (1,2,16)
        pairs = dict.fromkeys(range(513),job)
        fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
        for policy in (0,2):
            full = run(pairs,pause,policy,prices,FULL,space)
            limits = {k:k for k in pairs}
            clipped = run(pairs,pause,policy,prices,limits,space)
            check_prefix(fixed,full[:2],clipped[:2],limits)
            last = (0,0,0)
            for k,v in clipped[2].items():
                self.assertEqual(sum(v[9:]),v[8])
                self.assertTrue(all(x>=y for x,y in zip(v[9:],last)))
                spent = sum(x*y for x,y in zip(v[9:],prices))
                self.assertLessEqual(spent+v[1]+v[6]+v[7],k)
                last = v[9:]
            self.assertEqual(last,(0,60,7))

    def test_advance(self):
        pairs = dict(rectangles())
        pairs.update(islice(mixed(),64))
        sizes = {k:i%193 for i,k in enumerate(pairs)}
        for ahead in (0,16,192):
            old = prior(pairs,2,1,sizes,FULL,ahead)
            late,hybrid,locked = [run(pairs,2,p,limit=FULL,space=sizes,advance=ahead)
                                  for p in range(3)]
            self.assertEqual(late[:2],old[:2])
            for k in pairs:
                self.assertEqual(late[2][k][:9],old[2][k])
                complete = sum(map(len,k[3:6]))<=ahead
                expected = locked if complete else late
                for j in range(3):
                    self.assertEqual(hybrid[j][k],expected[j][k])
                self.assertEqual(locked[0][k],old[0][k])
                self.assertEqual(locked[2][k][6],0)
                self.assertLessEqual(locked[2][k][5],sizes[k])

    def test_unseen_suffix(self):
        case,pause,space = list(boundaries())[2]
        a,b = next(iter(case.values()))
        jobs = {i:(a,dict(b,write='1'*10+i)) for i in ('1'*7,'0'*7)}
        for policy in (1,2):
            for ahead in (16,23):
                _,_,info = run(jobs,pause,policy,limit=0,space=space,advance=ahead)
                expected = [0,0] if policy==1 else [2,2] if ahead==16 else [1,2]
                self.assertEqual([v[4] for v in info.values()],expected)

    def test_contract(self):
        a,b = next(iter(next(boundaries())[0].values()))
        for p,prices in ((3,'1 1 1'),(-1,'1 1 1'),(0,'0 1 1'),(1,'1 -1 1'),(2,'1 1 17')):
            header = f'1\n0 0 7 1 1 1 1 1 1 1 1 1 3 2 3 512 {p} 16 57 {prices}\n'
            data = header+batch_pair.request(a)+batch_pair.request(b)
            out = subprocess.run([batch_pair.EXE,'--priced-pair'],input=data,text=True,capture_output=True)
            self.assertEqual(out.returncode,1)
            self.assertIn('placement policy' if p not in range(3) else 'grant price',out.stderr)
        for prices in ((1,1),(1,True,1),(1,1,1,1)):
            with self.assertRaises(ValueError):
                run({},0,1,prices)

    def test_sweep(self):
        data = experiment(validate)
        self.assertEqual([g['count'] for g in data['groups']],[25200,1200,1200,1200])
        self.assertEqual([g['series'][0][0][0] for g in data['groups'][:3]],[41794,1161,645])
        sync(data)
