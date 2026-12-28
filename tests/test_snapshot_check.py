"""Full accepted and visible byte images serve as an independent test oracle."""
from itertools import combinations, product
import json
import os
from pathlib import Path
import shlex
import subprocess
from tempfile import TemporaryDirectory
import random
import unittest

from examples.snapshot_check import CASES, EXE, FLAGS, JOB, run, variant
from test_model import encode, invoke, layout, matmul, operands
from test_replace import calendar

BASE = ([[1],[2],[-1],[1]], [[4,5,6,7]])


def packed(matrix, route):
    data = []
    for i,j,h,w in route:
        for r in range(i,i+h):
            for c in range(j,j+w):
                for lane,value in enumerate(matrix[r][c].to_bytes(4,'little',signed=True)):
                    data.append((r,c,lane,value))
    return data


def images(job, flips, swap, lane):
    ref = matmul(*job)
    accepted = [row[:] for row in ref]
    def point(z):
        return divmod(z,len(ref[0]))
    for z in flips:
        r,c = point(z)
        accepted[r][c] ^= 1 << (8*lane)
    visible = [row[:] for row in accepted]
    if swap:
        r,c = point(swap[0])
        i,j = point(swap[1])
        visible[r][c],visible[i][j] = visible[i][j],visible[r][c]
    return ref,accepted,visible


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ctx = variant()
        cls.exe = ctx.__enter__()
        cls.addClassCleanup(ctx.__exit__,None,None,None)

    def check_images(self, result, budget, flips=(), swap=(), job=BASE, route=None, lane=0):
        ref,accepted,visible = images(job,flips,swap,lane)
        self.assertEqual(result['c'],visible)
        if route is None:
            route = list(layout(4,4,2,'snake'))
        x,y,z = [packed(matrix,route) for matrix in (ref,accepted,visible)]
        bad = [i for i in range(len(x)) if x[i]!=y[i]]
        changed = [i for i in range(len(x)) if y[i]!=z[i]]
        s = result['snapshot_check']
        self.assertEqual(s['extra_budget'],budget)
        p, = s['publications']
        self.assertEqual(p['clock'],result['stats']['cycles']-1)
        self.assertEqual(p['accepted_wrong'],len(bad))
        self.assertEqual(p['visible_wrong'],sum(a!=b for a,b in zip(x,z)))
        self.assertEqual(p['dot_products'],len(x)//4)
        self.assertEqual(p['saved'],min(budget+1,len(bad)))
        known = len(x) if len(bad)<=budget+1 else bad[budget]+1
        self.assertEqual(p['known_prefix'],known)
        self.assertLessEqual(p['changed_min'],len(changed))
        self.assertGreaterEqual(p['changed_max'],len(changed))
        if known==len(x):
            self.assertEqual((p['changed_min'],p['changed_max']),(len(changed),)*2)
        first = None
        if changed and changed[0]<known:
            i = changed[0]
            r,c,lane,v = y[i]
            first = dict(position=i,row=r,col=c,lane=lane,accepted=v,visible=z[i][-1])
        self.assertEqual(p['first_in_prefix'],first)
        return p

    def test_all_word_pairs(self):
        baseline = run(EXE,budget=None)
        self.assertNotIn('snapshot_check',baseline)
        counts = {True:0,False:0}
        for pair in combinations(range(16),2):
            result = run(self.exe,swap=pair)
            self.assertEqual(result['stats'],baseline['stats'])
            self.assertEqual(result['store_reference'],baseline['store_reference'])
            p = self.check_images(result,0,swap=pair)
            counts[p['changed_min']>0] += 1
        self.assertEqual(counts,{True:116,False:4})

    def test_indistinguishable_histories(self):
        for budget in range(3):
            cases = []
            for _,flips,swap in CASES:
                result = run(self.exe,flips,swap,budget)
                self.check_images(result,budget,flips,swap)
                cases.append(result)
            a,b = cases[3:5]
            self.assertEqual(a['c'],b['c'])
            self.assertEqual(a['store_reference'],b['store_reference'])
            self.assertEqual(a==b,budget==0)
            p,q = [v['snapshot_check']['publications'][0] for v in (a,b)]
            self.assertEqual((p['changed_min'],p['changed_max']),(0,0 if budget else 2))
            self.assertEqual((q['changed_min'],q['changed_max']),(2 if budget else 0,2))
            self.assertEqual(cases[5]['c'],cases[0]['c'])

    def test_clipping_and_capacity(self):
        rng = random.Random(420)
        job = operands(7,6,5,rng)
        for order in ('row','col','snake','custom'):
            ids = [4,3,1,5,2,0]
            flags = '--resume 1 --size 3 --bandwidth 5 --write-ready 010'.split()
            if order=='custom':
                route = list(layout(7,5,3,'row'))
                route = [route[i] for i in ids]
                flags += ['--path',','.join(map(str,ids))]
            else:
                route = list(layout(7,5,3,order))
                flags += ['--order',order]
            for lane in range(4):
                flips = rng.sample(range(35),6)
                swap = rng.sample(range(35),2)
                lo,hi = 0,140
                for budget in range(6):
                    r = run(self.exe,flips,swap,budget,mode=1+lane%2,
                            flags=flags,job=encode(*job),lane=lane)
                    p = self.check_images(r,budget,flips,swap,job,route,lane)
                    self.assertLessEqual(lo,p['changed_min'])
                    self.assertGreaterEqual(hi,p['changed_max'])
                    lo,hi = p['changed_min'],p['changed_max']

    def test_last_address(self):
        job = ([[1]]*128,[list(range(128))])
        route = list(layout(128,128,16,'row'))
        flags = '--resume 1 --size 16 --bandwidth 65536'.split()
        for count in (65,66):
            flips = list(range(count-1))+[16383]
            pair = (16382,16383)
            r = run(self.exe,flips,pair,64,job=encode(*job),flags=flags,lane=3)
            self.check_images(r,64,flips,pair,job,route,3)

    def test_aborted_commit_and_new_shape(self):
        new = ([[3],[-4]],[[6,7,2]])
        opts = 2,'snake',2,3,0,1,'1','001','00001'
        trace = calendar(BASE,0,0,*opts)[2]
        flags = FLAGS+['--replace','1','--commit-ready','00001','--reset-at']
        for clock in range(len(trace)):
            r = run(self.exe,(0,1),(0,1),1,job=JOB+encode(*new),flags=flags+[str(clock)])
            p = self.check_images(r,1,job=new,route=list(layout(2,3,2,'snake')))
            self.assertEqual(p['generation'],1)
            self.assertEqual(p['clock'],calendar(new,clock+1,1,*opts)[2][-1]['cycle'])
        self.assertEqual(r['store_reference']['wrong_bytes'],2)
        self.assertIsNone(r['store_reference']['final_job_first'])

    def test_retained_and_cancelled(self):
        flags = FLAGS+' --retain 1 --trace 1 --reset-after 6 --replace 1 --commit-ready 001'.split()
        for gen in (0,1,2):
            result = run(self.exe,(0,1),(0,1),1,job=JOB*3,flags=flags,generation=gen)
            ps = result['snapshot_check']['publications']
            clocks = [e['cycle'] for e in result['trace'] if e['phase']=='commit' and e['ready']]
            self.assertEqual([p['clock'] for p in ps],clocks)
            self.assertEqual([p['generation'] for p in ps],[0,2])
            for p in ps:
                self.assertEqual(p['visible_wrong'],0)
                self.assertEqual(p['accepted_wrong'],2 if gen==p['generation'] else 0)
                self.assertEqual(p['changed_min'],p['accepted_wrong'])
                self.assertEqual(p['changed_max'],p['accepted_wrong'])

    def test_tight_bounds(self):
        # Independently enumerate what a reader could infer with the retained
        # exceptions, error count and visible word. No interval formula here.
        words = list(product(range(3),repeat=4))
        requests, keys, extrema = [], [], {}
        for budget,accepted,visible in product(range(4),words,words):
            errors = tuple((i,x) for i,x in enumerate(accepted) if x)
            key = (budget,errors[:1+budget],len(errors),visible)
            keys.append(key)
            changed = sum(a!=b for a,b in zip(accepted,visible))
            low,high = extrema.get(key,(4,0))
            extrema[key] = min(low,changed),max(high,changed)
            requests.append(' '.join(map(str,(budget,int.from_bytes(bytes(visible),'little'),*accepted))))
        root = Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as temp:
            exe = Path(temp)/'domain'
            subprocess.run([*shlex.split(os.getenv('CXX','c++')),'-std=c++17','-I',str(root/'src'),
                            str(root/'tests'/'snapshot_domain.cpp'),'-o',str(exe)],check=True)
            lines = subprocess.check_output([exe],input='\n'.join(requests)+'\n',
                                            text=True,timeout=30).splitlines()
        self.assertEqual(len(lines),26244)
        for key,line in zip(keys,lines):
            p, = json.loads(line)['snapshot_check']['publications']
            self.assertEqual((p['changed_min'],p['changed_max']),extrema[key],key)

    def test_invalid_budget(self):
        for args in ([],['--check-store','0']):
            p = invoke(JOB,*FLAGS,*args,'--snapshot-extra','0')
            self.assertNotEqual(p.returncode,0)
            self.assertIn('--snapshot-extra',p.stderr)
        for bad in ('-1','65','1x'):
            p = invoke(JOB,*FLAGS,'--check-store','1','--snapshot-extra',bad)
            self.assertNotEqual(p.returncode,0)
            self.assertIn('--snapshot-extra',p.stderr)
