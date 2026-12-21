"""Drive the bounded ring through tag wrap, backpressure and same-edge refill."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
import random
import shlex
import subprocess
import tempfile
import unittest
import json

from test_model import operands
from verify import late, reorder

A = [[2,3,4,5,6,7],[-3,5,0,9,1,-2]]
B = [[4,5],[2,-4],[3,1],[-1,3],[9,-7],[2,8]]
WRAP = 1,0,'1',[(-1,[3,5],[[2,3]],[[4],[5]]),(2,[2],[[7,-8]],[[-2],[6]])]


class ReorderTests(unittest.TestCase):
    def test_same_edge_and_gap(self):
        case = 2,0,'1',[(-1,[6,1,1,1],A,B)]
        run = reorder.simulate(case,4)
        self.assertEqual(run['c'],[[89,31],[-6,-31]])
        self.assertEqual((run['gap_clocks'],run['overtakes']),(6,3))
        for t in range(2,6):
            self.assertFalse(run['trace'][t]['advance'])
            self.assertTrue(run['trace'][t]['gap'])
        e = run['trace'][6]
        self.assertEqual((e['offer'],e['retire'],e['issue'],e['ring'][0]),(0,0,4,[6,0]))
        for t,k,v in [(4,'ring',[]),(5,'gap',0),(6,'retire',1),(6,'slot',3),
                      (6,'cells',[]),(7,'issue',4),(8,'action','drop')]:
            bad = deepcopy(run)
            bad['trace'][t][k] = v
            with self.assertRaisesRegex(ValueError,'clock '+str(t)):
                reorder.check(bad,case,4,'1')

    def test_constant_latency_bound(self):
        # With no stalls the next group is limited by either the link
        # width (one per cycle) or the wait for the first slot to recycle.
        for depth,delay in product(range(1,5),[1,2,3,4,5,6,15,64]):
            run = reorder.simulate((2,0,'1',[(-1,[delay],A,B)]),depth)
            first = [i//depth*max(delay,depth)+i%depth for i in range(7)]
            trace = run['trace']
            self.assertEqual([t for t,e in enumerate(trace) if e['issue']>=0],first)
            self.assertEqual([t for t,e in enumerate(trace) if e['retire']>=0],
                             [t+delay for t in first])
            self.assertEqual(run['finish'],first[-1]+delay+1)

    def test_slowdown(self):
        for ready,pattern,expected in [('001',[1,1,6,1,1,1,6],[28,22,25,25]),
                                       ('111',[6],[44,26,20,16])]:
            case = 2,0,ready,[(-1,pattern,A,B)]
            runs = [reorder.simulate(case,d) for d in range(1,5)]
            self.assertEqual([r['finish']+1 for r in runs],expected)
            self.assertTrue(all(r['c']==runs[0]['c'] for r in runs))

    def test_reset_full_ring(self):
        jobs = [(-1,[1],A,B),(5,[1],A,B)]
        run = reorder.simulate((2,1,'1',jobs),4,'0000001')
        self.assertEqual(run['buffered_peak'],4)
        self.assertEqual(run['trace'][4]['ring'],[[i,1] for i in range(4)])
        self.assertEqual(run['trace'][5]['ring'],[[-1,0]]*4)
        self.assertEqual(run['dropped'],0)
        self.assertTrue(all(not e['advance'] for e in run['trace'][:6]))

    def test_stale_tail(self):
        jobs = [(-1,[64],A,B),(4,[64],A,B),(9,[64],A,B),(14,[1],A,B)]
        run = reorder.simulate((2,2,'1',jobs),4)
        self.assertEqual((run['dropped'],run['quiet']),(12,77))
        self.assertLess(run['finish'],64)
        self.assertEqual([r['retire'] for r in run['trace'] if r['retire']>=0],list(range(15,22)))
        jobs[-1]=(14,[64],A,B)
        self.assertEqual(reorder.simulate((2,2,'1',jobs),4)['resident_peak'],16)

    def test_every_cut(self):
        for depth in range(1,5):
            base = [(-1,[4,1,6,1],A,B)]
            end = reorder.simulate((2,0,'101',base),depth,'0101')['finish']
            for cut in range(end+1):
                case = 2,0,'101',base+[(cut,[1,2],[row[::-1] for row in A],B)]
                run = reorder.simulate(case,depth,'0101')
                self.assertEqual(run['trace'][cut]['action'],'reset')
                self.assertEqual(run['c'],[[82,23],[60,-64]])

    def test_seeded(self):
        rng = random.Random(42019)
        for i in range(192):
            d = rng.randint(1,6)
            h,k,w = rng.randint(1,d),rng.randint(6,13),rng.randint(1,d)
            cuts = [-1]
            for _ in range(i%10):
                cuts.append(cuts[-1]+rng.randint(1,6))
            jobs = [(t,[rng.choice([1,1,2,8,15,64]) for _ in range(5)],*operands(h,k,w,rng))
                    for t in cuts]
            ready,mesh = rng.choices(['1','010','0001','11001'],k=2)
            depth,bits = 1+i%4,i%3
            with self.subTest(i=i):
                run = reorder.simulate((d,bits,ready,jobs),depth,mesh)
                self.assertLessEqual(run['resident_peak'],depth*(1<<bits))
                self.assertLessEqual(run['buffered_peak'],depth)

    def test_legacy(self):
        for bits,mask in product(range(3),('1','001','101')):
            jobs = [(-1,7,A,B),(3,3,A,B),(6,2,A,B)]
            old = late.simulate((2,bits,mask,jobs))
            new = reorder.simulate((2,bits,mask,[(t,[v],a,b) for t,v,a,b in jobs]),1)
            for key in old.keys()-{'trace'}:
                self.assertEqual(old[key],new[key])
            for old_row,new_row in zip(old['trace'],new['trace']):
                self.assertEqual(old_row,{k:new_row[k] for k in old_row})

    def test_limits(self):
        data = reorder.encode(WRAP)
        for opts in ([],['2'],['0','1'],['5','1'],['21','1'],['2','0'],['3','1x'],['2','1'*65]):
            p = subprocess.run([late.EXE,'--window',*opts],input=data,text=True,capture_output=True)
            self.assertEqual((p.returncode,p.stdout),(2,''))
        for pattern in ['0','1,65',',1','1,,1','1,','1,'*64+'1','2.0','x']:
            p = subprocess.run([late.EXE,'--window','2','1'],input=data.replace('3,5',pattern),
                               text=True,capture_output=True)
            self.assertEqual((p.returncode,p.stdout),(2,''))
        worst = 1,0,'1',[(-1,[64]*64,[[-128]*128],[[-128]]*128)]
        self.assertEqual(reorder.simulate(worst,4)['c'],[[2097152]])

    def test_partial_guard_fault(self):
        # The first reply is gone, but memory still owns slot 1 of the old tag.
        safe = reorder.simulate(WRAP,2)
        self.assertEqual((safe['c'],safe['finish'],safe['waits']),([[-62]],9,3))
        root = Path(__file__).resolve().parents[1]/'src'
        source = (root/'late.cpp').read_text()
        match = 'return p.tag==tag;'
        self.assertEqual(source.count(match),1)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'broken.cpp'
            exe = Path(tmp)/'broken'
            src.write_text(source.replace(match,'return p.tag==tag && p.slot==0;'))
            subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O0',
                            '-I',str(root),str(src),'-o',str(exe)],check=True)
            raw = subprocess.check_output([exe,'--window','2','1'],text=True,input=reorder.encode(WRAP))
        bad = json.loads(raw)
        self.assertEqual((bad['c'],bad['finish']),([[1]],6))
        with self.assertRaisesRegex(ValueError,'clock 3'):
            reorder.check(bad,WRAP,2,'1')
