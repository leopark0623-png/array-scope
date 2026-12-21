"""A single missing read grant in a retained update and retry."""
from pathlib import Path
import json
import random
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples'))
from disturbance import (CAPACITY, COST, CUT, JOBS, LAYOUTS, MASKS, WAITS, capture,
                         check, command, compare, fit, inputs, read, shift)
from test_model import EXE, invoke, operands
from verify.retention import allocation


class LostReadTests(unittest.TestCase):
    key = (3,0,2)

    def test_first_read_and_pinned_decision(self):
        clean = capture(EXE,self.key)
        self.assertNotIn('denied_read_at',clean)
        self.assertEqual((clean['reset_at'],clean['observation']['index'],len(clean['trace'])),
                         (276,10,473))
        self.assertEqual(compare(EXE,self.key,clean,0),[0,2,280,2,483,478,0,0])

    def test_last_read_and_prefetch(self):
        key = (5,1,4)
        clean = capture(EXE,key)
        self.assertEqual(len(clean['trace']),466)
        self.assertEqual(compare(EXE,key,clean,267),[267,268,279,9,481,481,1,1])
        tick = max(e['cycle'] for e in clean['trace'] if read(e))
        event = compare(EXE,key,clean,tick)
        self.assertGreater(event[1],tick)
        self.assertEqual(event[6],2)
        self.assertEqual(event[2],clean['reset_at'])

    def test_reject_ineligible_targets(self):
        actions = [(2,3,w) for w in WAITS]
        _,args = command(shift(MASKS,self.key),LAYOUTS[:2],CAPACITY,CUT,COST,3,actions)
        trace = capture(EXE,self.key)['trace']
        write,commit = (next(e['cycle'] for e in trace if e['ready'] and e['panel']==p)
                        for p in ('C','K'))
        for tick in (-1,1,write,commit,276,len(trace),99999,100000):
            with self.subTest(tick=tick):
                result = invoke(inputs(JOBS),*args,'--deny-read-at',str(tick))
                self.assertEqual((result.returncode,result.stdout),(2,''))
        self.assertEqual(invoke(inputs(JOBS),'--deny-read-at','0').returncode,2)
        with self.assertRaises(ValueError):
            compare(EXE,self.key,dict(trace=trace),1)

    def test_auditor_rejects_mutations(self):
        actions = [(2,3,w) for w in WAITS]
        local,_ = command(shift(MASKS,self.key),LAYOUTS[:2],CAPACITY,CUT,COST,3,actions)
        for field,value in [('denied_read_at',2),('ready',True),('data','ffff')]:
            run = capture(EXE,self.key,0)
            target = run if field=='denied_read_at' else run['trace'][0]
            target[field] = value
            with self.assertRaises(ValueError):
                check(run,JOBS,local,280,LAYOUTS,COST,1,(3,2,actions,CUT),0)

    def test_observation_collision(self):
        for key,tick,cycles in [((3,0,4),0,[476,481]),((0,0,4),3,[481,471])]:
            for w,time in enumerate(cycles):
                run = capture(EXE,key,tick,w,6,[w]*128)
                self.assertEqual((run['observation']['history'],run['reset_at'],len(run['trace'])),
                                 (0b001001,280,time))

    def test_fit_ties_protection_and_clean_lock(self):
        a = ('001001',280,[476,481],(3,0,4),0)
        b = ('001001',280,[481,471],(0,0,4),3)
        c = ('001001',280,[478,483],(3,0,2),0)
        self.assertEqual(fit([a,b],5,False)[8],1)
        self.assertEqual(fit([a,b,c],5,True)[8],1)
        self.assertEqual(fit([a,b,c],5,False)[8],0)
        self.assertEqual(fit([a,c,(*b[:-1],None)],5,False)[8],1)

    def test_seeded_wider_beats(self):
        rng = random.Random(3190)
        for j in range(32):
            jobs = [operands(rng.randint(1,5),rng.randint(1,5),rng.randint(1,4),rng)
                    for _ in range(3)]
            width = (2,4,8,3)[j%4]
            d = 1 if width==8 else 2
            cut = min(width,4)  # One accepted beat, including a short 1 × 1 store.
            stage = j%5
            layout = (2,stage)
            ready = rng.choice(['1','00001','1011','010'])
            opts = (d,['row','snake','col'][j%3],2,width,stage,j%2,ready,'0101','001')
            table = [(2,stage,rng.randrange(3)) for _ in range(16)]
            budget = allocation(jobs,d,2,stage)['capacity']
            local,args = command(opts,[layout]*2,budget,cut,0,3,table)
            clean = invoke(inputs(jobs),*args)
            self.assertEqual(clean.returncode,0,clean.stderr)
            reads = [e for e in json.loads(clean.stdout)['trace'] if read(e)]
            tick = rng.choice(reads)['cycle']
            result = invoke(inputs(jobs),*args,'--deny-read-at',str(tick))
            self.assertEqual(result.returncode,0,result.stderr)
            run = json.loads(result.stdout)
            check(run,jobs,local,run['reset_at'],[layout]*3,0,run.get('retry_wait',0),
                  (3,2,table,cut),tick)
