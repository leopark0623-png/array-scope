"""Backpressure at the compute/store and store/drain boundaries."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples'))
from burst_bound import MASK, study
from disturbance import (CAPACITY, COST, CUT, JOBS, LAYOUTS, MASKS, WAITS,
                         capture, check, command, inputs, shift)
from lookup import policies
from test_model import EXE, invoke


class PortTests(unittest.TestCase):
    actions = [(2,3,w) for w in WAITS]

    def test_cli_and_default(self):
        _,args = command(MASKS,LAYOUTS[:2],CAPACITY,CUT,COST,3,self.actions)
        def run(*flags):
            return invoke(inputs(JOBS),*flags)
        original = run(*args)
        self.assertEqual(original.returncode,0)
        self.assertEqual(run(*args,'--retry-ports','1').stdout,original.stdout)
        for bad in ('0','3','-1','2.0',''):
            p = run(*args,'--retry-ports',bad)
            self.assertEqual((p.returncode,p.stdout),(2,''))
        self.assertEqual(run('--retry-ports','2').returncode,2)

    def test_zero_limits(self):
        opts = dict(repeat=6,prepare=True,caps=[(0,)*5])
        a = capture(EXE,(2,1,3),**opts)
        b = capture(EXE,(2,1,3),dual=True,**opts)
        self.assertEqual(b.pop('retry_ports'),2)
        self.assertEqual(a,b)

    def test_drain_after_store(self):
        masks = MASKS[:6]+('1'+'0'*38,'1','1')
        run = capture(EXE,(0,0,0),repeat=6,prepare=True,dual=True,masks=masks)
        frames = run['trace']
        i = next(e['cycle'] for e in frames if e['generation']==2 and e['phase']=='drain')
        last = frames[i-1]
        self.assertEqual((last['panel'],last['ready'],last['input']['ready']),('C',True,False))
        while True:
            e = frames[i]
            self.assertEqual(e['phase'],'drain')
            for k in ('target','panel','offset','data'):
                self.assertEqual(e[k],last['input'][k])
            if e['ready']:
                break
            i += 1
        self.assertEqual(frames[i+1]['tile'],last['tile']+1)

    def test_independent_holds_and_corruption(self):
        key = (0,1,2)
        caps = policies()['pair'][1]
        opts = dict(repeat=6,prepare=True,dual=True,masks=MASK,caps=caps)
        clean = capture(EXE,key,**opts)
        run = capture(EXE,key,334,**opts)
        local,_ = command(shift(MASK,key),LAYOUTS[:2],CAPACITY,CUT,COST,3,self.actions)
        def verify():
            check(run,JOBS,local,run['reset_at'],LAYOUTS,COST,run.get('retry_wait',0),
                  (3,2,self.actions,CUT),334,6,caps,True,True)
        self.assertTrue(clean['trace'][334]['input']['ready'])
        e = run['trace'][334]
        self.assertEqual((e['ready'],e['input']['ready'],e['input']['data']),(True,False,'53'))
        self.assertEqual(len(run['trace']),478)
        states = {(f['ready'],f['input']['ready']) for f in run['trace'] if 'input' in f}
        self.assertEqual(states,{(True,True),(True,False),(False,True),(False,False)})
        for obj,k,bad in [(e['input'],'data','ff'),(e['input'],'ready',True),(e,'ready',False),
                          (run,'retry_ports',1),(run['stats'],'blocked',0),(e,'fill',0)]:
            old,obj[k] = obj[k],bad
            with self.assertRaises(ValueError):
                verify()
            obj[k] = old
        verify()

    def test_informed_bound(self):
        rows = study()
        self.assertEqual(len(rows),1080)
        for clean,expected in [(True,[32,30]),(False,[677,633])]:
            self.assertEqual([sum(row[i]>479 for row in rows if (row[1]<0)==clean)
                              for i in (2,3)],expected)
