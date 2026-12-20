"""Retain a committed result across reset, including partial updates and retries."""
from copy import deepcopy
from itertools import groupby
import json
from pathlib import Path
import random
import sys
import unittest

from test_model import EXE, invoke, operands, layout
from test_replace import calendar
from verify.edges import expected
from verify.retention import allocation, check

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'examples'))
from retain_study import JOBS, OPTS, capture, flags, inputs


class RetentionTests(unittest.TestCase):
    def test_every_update_edge(self):
        self.assertEqual(inputs(JOBS),(ROOT/'examples/retain.txt').read_text())
        for reset in range(33,94):
            r = capture(EXE,JOBS,OPTS,reset,96)
            self.assertEqual(r['initial'],[[-11,-12,-13],[47,54,61]])
            self.assertEqual(r['footprint']['capacity'],96)
            self.assertEqual(r['transaction']['generation'],2 if reset<93 else 1)
            self.assertTrue(all(e['visible']==0 for e in r['trace'][32:-1]))
            if reset<93:
                self.assertEqual(r['trace'][reset]['live'],24)
                self.assertEqual(r['c'],[[253,-764],[11,-8],[19,-12],[27,-16]])
            if reset in (33,70,92,93):
                self.assertEqual((r['footprint']['peak_live'],r['transaction']['discarded_bytes'],
                                  r['transaction']['commit_cycle']),
                                 {33:(68,0,74),70:(76,31,110),92:(87,48,134),93:(87,0,92)}[reset])

    def test_admission(self):
        args = flags(OPTS,70)
        for cap in (0,76,95):
            p = invoke(inputs(JOBS),*args,'--capacity',str(cap))
            self.assertEqual((p.returncode,p.stdout),(2,''))
            self.assertIn('96 bytes',p.stderr)
        self.assertEqual(capture(EXE,JOBS,OPTS,70,96),capture(EXE,JOBS,OPTS,70,97))
        for bad in [flags(OPTS,32),flags(OPTS,0),['--retain','1'],['--capacity','1'],
                    args+['--retain','1']]:
            p = invoke(inputs(JOBS),*bad)
            self.assertEqual((p.returncode,p.stdout),(2,''))
        for data in [inputs(JOBS[:2]),inputs(JOBS)+'1']:
            self.assertEqual(invoke(data,*args).returncode,2)

    def test_seeded_sequences(self):
        rng = random.Random(604)
        for i in range(96):
            jobs = [operands(*(rng.randint(1,6) for _ in range(3)),rng) for _ in range(3)]
            def mask():
                return '0'*rng.randrange(3)+'1'+'0'*rng.randrange(3)
            opts = (rng.randint(1,4),rng.choice(['row','col','snake']),rng.randint(2,6),
                    rng.choice([1,2,3,7,65536]),rng.choice([0,3,7,32]),i%2,mask(),mask(),mask())
            start = len(calendar(jobs[0],0,0,*opts)[2])
            end = start+len(calendar(jobs[1],start,1,*opts)[2])
            t = rng.randint(start,end)
            capacity = allocation(jobs,opts[0],opts[2],opts[4])['capacity']
            p = invoke(inputs(jobs),*flags(opts,t),'--capacity',str(capacity),'--inspect','1')
            self.assertEqual(p.returncode,0,p.stderr)
            r = json.loads(p.stdout)
            check(r,jobs,opts,t)
            frames = iter(r['inspection'])
            compute = (e for e in r['trace'] if e['phase'] in ('mac','stall'))
            for (g,tile),events in groupby(compute,lambda e:(e['generation'],e['tile'])):
                samples = list(events)
                a,b = jobs[g]
                d = opts[0]
                row,col,_,_ = list(layout(len(a),len(b[0]),d,opts[1]))[tile]
                epoch = dict(a=a[row:row+d],b=[v[col:col+d] for v in b],
                             enable=''.join('1' if e['phase']=='mac' else '0' for e in samples))
                cells = expected(dict(size=d,epochs=[epoch]))
                next(cells)
                for e in samples:
                    f = next(frames)
                    self.assertEqual((f['generation'],f['cycle'],f['resident'],f['cells']),
                                     (g,e['cycle'],e['cache_bytes'],next(cells)[3]))
            self.assertIsNone(next(frames,None))

    def test_reject_bad_accounting(self):
        r = capture(EXE,JOBS,OPTS,70)
        for clock,key in [(69,'cache_bytes'),(69,'fill'),(69,'pending'),(70,'visible'),
                          (70,'reserved_bytes'),(71,'visible_bytes'),(110,'live')]:
            bad = deepcopy(r)
            bad['trace'][clock][key] += 1
            with self.assertRaises(ValueError):
                check(bad,JOBS,OPTS,70)
        for key in r['footprint']:
            bad = deepcopy(r)
            bad['footprint'][key] -= 1
            with self.assertRaises(ValueError):
                check(bad,JOBS,OPTS,70)

    def test_single_word_banks(self):
        jobs = [([[x]],[[y]]) for x,y in [(-128,-128),(-128,127),(127,127)]]
        opts = (1,'row',2,1,0,0,'1','1','1')
        for t in range(8,17):
            r = capture(EXE,jobs,opts,t,10)
            self.assertEqual(r['initial'],[[16384]])
            self.assertEqual(r['c'],[[16129 if t<16 else -16256]])
