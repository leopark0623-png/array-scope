"""One data path, independent offers and priority on accepted writes."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples'))
from arbitration import budgets
from disturbance import (CAPACITY,COST,CUT,JOBS,LAYOUTS,MASKS,WAITS,
                         capture,check,command,inputs)
from lookup import policies
from test_model import EXE,invoke


class ArbitrationTests(unittest.TestCase):
    caps = policies()['pair'][1]
    actions = [(2,3,w) for w in WAITS]
    masks = MASKS[:6]+('01','01','00001')

    def priority(self,read='01',write='01',deny=None):
        masks = MASKS[:6]+(read,write,'00001')
        return capture(EXE,(0,0,0),deny,repeat=6,masks=masks,prepare=True,
                       dual=True,priority=True,caps=self.caps)

    def args(self):
        local,args = command(self.masks,LAYOUTS[:2],CAPACITY,CUT,COST,3,self.actions)
        caps = '/'.join(','.join(map(str,row)) for row in self.caps)
        return local,args+['--repeat-after','6','--prepare-pair','1','--retry-caps',caps]

    def test_admission_and_lost_grant(self):
        _,args = self.args()
        def run(*flags):
            return invoke(inputs(JOBS),*args,*flags)
        dual = ('--retry-ports','2')
        normal = run(*dual)
        self.assertEqual(normal.returncode,0)
        self.assertEqual(normal.stdout,run(*dual,'--write-priority','0').stdout)
        for flags in [('--write-priority','1'),(*dual,'--write-priority','2'),
                      (*dual,'--write-priority','1','--deny-read-at','333')]:
            p = run(*flags)
            self.assertEqual((p.returncode,p.stdout),(2,''))
        self.assertEqual(json.loads(normal.stdout)['stats']['cycles'],480)

    def test_phase_lock(self):
        v = self.priority()
        self.assertEqual(v['stats']['cycles'],485)
        frames = v['trace']
        for e in frames[332:364]:
            beat = e['input']
            self.assertEqual((beat['target'],beat['panel'],beat['offset'],beat['data']),
                             (2,'B',0,'53'))
            self.assertFalse(beat['ready'])
            self.assertEqual(beat['contended'],bool(e['cycle']%2))
        self.assertEqual([(e['phase'],e['ready'],e['data']) for e in frames[364:366]],
                         [('drain',False,'53'),('drain',True,'53')])
        denied = self.priority(deny=365)['trace']
        self.assertEqual(denied[:365],frames[:365])
        self.assertEqual([e['ready'] for e in denied[365:368]],[False,False,True])

    def test_contention_is_not_a_mask_stall(self):
        run = self.priority()
        local,_ = self.args()
        for path,value in [('contended',False),('ready',True),('offset',1)]:
            bad = copy.deepcopy(run)
            bad['trace'][333]['input'][path] = value
            with self.assertRaisesRegex(ValueError,'clock 333'):
                check(bad,JOBS,local,282,LAYOUTS,COST,WAITS[4],(3,2,self.actions,CUT),
                      repeat=6,caps=self.caps,prepare=True,dual=True,priority=True)

    def test_held_write_and_injected_loss(self):
        v = self.priority('000111')
        e = next(f for f in v['trace'] if f.get('input',{}).get('ready'))
        self.assertFalse(e['ready'])
        t = e['cycle']
        denied = self.priority('000111',deny=t)['trace']
        self.assertEqual(v['trace'][:t],denied[:t])
        self.assertEqual(denied[t]['input'],dict(e['input'],ready=False,contended=False))
        self.assertEqual(denied[t+1]['data'],e['data'])

    def test_long_stalls(self):
        for r,w in [('1'+'0'*63,'1'),('01','1'),('001101','0'*63+'1')]:
            frames = self.priority(r,w)['trace']
            self.assertFalse(any(e['ready'] and e.get('input',{}).get('ready') for e in frames))
            self.assertEqual((frames[-1]['panel'],frames[-1]['visible']),('K',2))

    def test_slot_bound(self):
        for pattern,counts in [('000111',[6,3]),('00001111',[8,4]),('001101',[7,3]),('01',[2,1])]:
            self.assertEqual(budgets(pattern),[[counts[0],4],[counts[1],3]])
