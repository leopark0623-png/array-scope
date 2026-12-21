"""Logical read alignment, cap admission and held offers across the last MAC."""
import json
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples'))
from cap_search import FULL, finish, search
from pressure import parts, match, transfers
from disturbance import (CAPACITY, COST, CUT, JOBS, LAYOUTS, MASKS, WAITS,
                         capture, check, command, inputs, read, shift)
from replay_repairs import load
from test_model import EXE, invoke, operands, layout
from test_replace import calendar
from verify.pins import replay


class PressureTests(unittest.TestCase):
    key = (0,0,0)
    actions = [(2,3,w) for w in WAITS]

    def test_admission(self):
        _,args = command(MASKS,LAYOUTS[:2],CAPACITY,CUT,COST,3,self.actions)
        row = '2,3,2,3,2'
        for value in ('','-1,0,0,0,0','2,3,2,3','4,0,0,0,0','0,0,0,0,0,0',
                      row+'/',row+'/'+row,'/'.join([row]*15+['0,0,0,0,4'])):
            with self.subTest(value=value):
                proc = invoke(inputs(JOBS),*args,'--retry-caps',value)
                self.assertEqual((proc.returncode,proc.stdout),(2,''))
        self.assertEqual(invoke(inputs(JOBS),'--retry-caps',row).returncode,2)

    def test_full_equivalence_and_zero(self):
        base = capture(EXE,self.key,repeat=6)
        full = capture(EXE,self.key,repeat=6,caps=[FULL])
        self.assertEqual(full.pop('retry_caps'),list(FULL))
        self.assertEqual(base,full)
        zero = capture(EXE,self.key,repeat=6,caps=[(0,)*5])
        self.assertFalse(any(e['early'] for e in zero['trace'] if e['generation']==2))
        self.assertEqual(base['footprint']['capacity'],zero['footprint']['capacity'])
        match(transfers(base),zero)

    def test_reject_mismatches(self):
        ref = capture(EXE,self.key,repeat=6)
        plan = [(2,3,2,2,1)]
        changed = capture(EXE,self.key,repeat=6,caps=plan)
        reference = transfers(ref)
        actual = match(reference,changed)
        self.assertTrue(any(actual[k]['cycle']!=v['cycle'] for k,v in reference.items()))
        changed['retry_caps'][0] = 0
        local,_ = command(shift(MASKS,self.key),LAYOUTS[:2],CAPACITY,CUT,COST,3,self.actions)
        with self.assertRaisesRegex(ValueError,'wrong tile limits'):
            check(changed,JOBS,local,ref['reset_at'],LAYOUTS,COST,ref.get('retry_wait',0),
                  (3,2,self.actions,CUT),repeat=6,caps=plan)
        beat = list(actual.values())[-1]
        beat['data'] = 'ff' if beat['data']!='ff' else '00'
        with self.assertRaisesRegex(ValueError,'payload'):
            match(reference,changed)
        beat['data'] += '00'
        with self.assertRaisesRegex(ValueError,'split'):
            match(reference,changed)
        beat['ready'] = False
        with self.assertRaisesRegex(ValueError,'missing'):
            match(reference,changed)

    def test_wide_beat_and_unused_row(self):
        # A cap of one cannot issue half a two-byte beat.
        opts = MASKS[:3]+(2,)+MASKS[4:]
        local,args = command(opts,LAYOUTS[:2],CAPACITY,4,COST,3,self.actions)
        proc = invoke(inputs(JOBS),*args,'--retry-caps','1,1,1,1,1')
        self.assertEqual(proc.returncode,0,proc.stderr)
        run = json.loads(proc.stdout)
        check(run,JOBS,local,run['reset_at'],LAYOUTS,COST,run.get('retry_wait',0),
              (3,2,self.actions,4),caps=[(1,)*5])
        for e in run['trace']:
            if e['generation']==2 and e['early']:
                self.assertEqual(len(e['data']),2)

    def test_variable_retry_shapes(self):
        rng = random.Random(2517)
        for i in range(72):
            size = 1+i%4
            order = ('snake','row','col')[i%3]
            width = rng.randint(1,5)
            m,k,n = rng.randint(size+1,9),rng.randint(1,6),rng.randint(1,8)
            jobs = [*JOBS[:2],operands(m,k,n,rng)]
            opts = (size,order,2,width,3,i%2,'10100','01011','001')
            actions = [(rng.randint(2,5),rng.randint(0,10),rng.randint(0,3)) for _ in range(4)]
            cut = min(4*size*size,width)
            local,args = command(opts,LAYOUTS[:2],1024,cut,COST,1,actions)
            transitions = len(list(layout(m,n,size,order)))-1
            caps = [[rng.randint(0,s) for _ in range(transitions)] for _,s,_ in actions]
            first = calendar(jobs[0],0,0,*local)[2]
            update = calendar(jobs[1],len(first),1,*local)[2]
            reset = next(e['cycle']+1 for e in update if e['panel']=='C' and e['ready'])
            slots,space,wait = actions[2+reset%2]
            table = '/'.join(','.join(map(str,row)) for row in caps)
            for ports,priority in ((1,False),(2,False),(2,True)):
                with self.subTest(seed=i,ports=ports,priority=priority):
                    flags = ['--write-priority','1'] if priority else []
                    proc = invoke(inputs(jobs),*args,'--retry-caps',table,'--retry-ports',str(ports),'--inspect','1','--tap','1',*flags)
                    self.assertEqual(proc.returncode,0,proc.stderr)
                    run = json.loads(proc.stdout)
                    result,_,_ = replay(run,jobs)
                    self.assertIsNone(result['first'])
                    self.assertEqual(result['tap']['input_errors']+result['tap']['latch_errors'],0)
                    check(run,jobs,local,reset,(*LAYOUTS[:2],(slots,space)),
                          COST,wait,(1,2,actions,cut),caps=caps,dual=ports==2,priority=priority)

    def test_search_and_timing(self):
        cases = load('disturbance','study')['cases']
        plans = search(cases)
        for plan,late,lost in zip(plans,[267,224],[0,5]):
            from cap_search import targets
            pairs = [(old,finish(plan[i],*args)) for i,args,old,_ in targets(cases)]
            self.assertEqual(len(pairs),3250)
            self.assertEqual(sum(y>479 for x,y in pairs),late)
            self.assertEqual(sum(x<=479<y for x,y in pairs),lost)
        for caps in [[FULL],*plans]:
            run = capture(EXE,self.key,repeat=6,caps=caps)
            for event in transfers(run).values():
                if event['generation']!=2 or not event['early']:
                    continue
                other = capture(EXE,self.key,event['cycle'],repeat=6,caps=caps)
                self.assertEqual(len(other['trace']),run['reset_at']+1+
                                 run.get('retry_wait',0)+101+sum(parts(other)))
