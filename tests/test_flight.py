"""Cross-check the triggered window against independently replayed mesh snapshots."""
from copy import deepcopy
import json
from pathlib import Path
import random
import subprocess
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples'))
from pin_study import record, JOBS
from retain_study import inputs, JOBS as DEMO, OPTS, flags
from test_model import EXE, encode, operands, matmul
from verify import flight
from verify.retention import check

FLIGHT = EXE.with_name('flight')


def execute(exe,data,args):
    return json.loads(subprocess.check_output([exe,*args],input=data,text=True,timeout=15))


class FlightTests(unittest.TestCase):
    def test_requires_clock_map(self):
        for args in ([],['--resume','1'],['--trace','1']):
            p = subprocess.run([FLIGHT,*args],text=True,capture_output=True,input='1 1 1 1 1')
            self.assertNotEqual(p.returncode,0)
            self.assertIn('flight requires',p.stderr)

    def test_reset_sweep(self):
        for reset in range(33,94):
            args = flags(OPTS,reset)
            base = execute(EXE,inputs(DEMO),args+['--inspect','1','--tap','1'])
            check(base,DEMO,OPTS,reset)
            observed = execute(FLIGHT,inputs(DEMO),args)
            self.assertNotIn('inspection',observed)
            self.assertEqual(observed['c'],base['c'])
            self.assertEqual(flight.check(base,observed,DEMO),[])

    def test_signed_and_clipped(self):
        rng = random.Random(211)
        for size in range(1,17):
            a,b = operands(size+1,5,size+1,rng)
            a[0][0],b[0][0] = -128,127
            args = ['--size',str(size),*'--resume 1 --trace 1 --stalls 1 --order snake'.split()]
            base = execute(EXE,encode(a,b),args+['--inspect','1'])
            observed = execute(FLIGHT,encode(a,b),args)
            self.assertEqual(observed['c'],matmul(a,b))
            self.assertEqual(flight.check(base,observed,[(a,b)]),[])

    def test_tagged_return_holds(self):
        from examples.store_reference import INPUT, C
        resets = ','.join(str(99*i-1) for i in range(1,33))
        data = (INPUT+'\n')*33
        for width in (1,3,5,8,16):
            args = ['--bandwidth',str(width),'--reset-list',resets]
            args += ('--resume 1 --size 4 --stage 8 --stalls 1 --read-ready 101 --write-ready 001 '
                     '--replace 1 --order snake --credits 2 --tags 4 --return-path tagged '
                     '--latency 2 --response elastic --banks 16 --copy-width 4 '
                     '--split-words 1 --trace 1').split()
            base = execute(EXE,data,args+['--inspect','1'])
            observed = execute(FLIGHT,data,args)
            samples = [[f['cycle'],f['generation'],f['tile'],
                        int(base['trace'][f['cycle']]['phase']=='mac'),flight.word(f['cells'])]
                       for f in base['inspection']]
            self.assertEqual({s[1] for s in samples},set(range(33)))
            self.assertTrue(any(not s[3] for s in samples))
            self.assertEqual(observed['flight'],dict(trigger=-1,samples=samples,window=[]))
            self.assertEqual(observed['trace'],base['trace'])
            self.assertEqual(observed['c'],C)

    def test_blocked_read(self):
        base = record(EXE,'000111',(0,1,2),335)
        actual = record(FLIGHT,'000111',(0,1,2),335)
        self.assertEqual(flight.check(base,actual,JOBS),[])
        self.assertIn(366,[s[0] for s in actual['flight']['samples']])

    def test_malformed_stream(self):
        base = record(EXE)
        good = record(FLIGHT)
        for field,value in enumerate([999,3,200,True,511]):
            bad = deepcopy(good)
            bad['flight']['samples'][1][field] = value
            with self.assertRaises(ValueError):
                flight.check(base,bad,JOBS)
        for key,value in [('samples',[]),('trigger',0),('window',[{}])]:
            bad = deepcopy(good)
            bad['flight'][key] = value
            with self.assertRaises(ValueError):
                flight.check(base,bad,JOBS)

    def test_window_corruption(self):
        base = record(EXE)
        good = record(FLIGHT)
        # Fabricate a consistent capture, then corrupt only one side.
        frames = good['inspection']
        frames[40]['cells'][0][4] += 1
        data = good['flight']
        data['samples'][40][4] = flight.word(frames[40]['cells'])
        data['trigger'] = 368
        data['window'] = [dict(cycle=f['cycle'],cells=deepcopy(f['cells'])) for f in frames[38:43]]
        self.assertEqual(flight.check(base,good,JOBS),[368])
        for mutation in ('shift','missing','residue','link','trigger'):
            bad = deepcopy(good)
            w = bad['flight']['window']
            if mutation=='shift':
                w[0]['cycle'] += 1
            elif mutation=='missing':
                w.pop()
            elif mutation=='residue':
                w[2]['cells'][0][4] += 257
            elif mutation=='link':
                w[2]['cells'][0][0] ^= 1
            else:
                bad['flight']['trigger'] = 369
            with self.assertRaises(ValueError):
                flight.check(base,bad,JOBS)
