"""Periodic reconstruction, counterexamples and the reset boundary."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples'))
from disturbance import (CAPACITY, COST, CUT, JOBS, LAYOUTS, MASKS, WAITS,
                         capture, check, command, inputs, read, shift)
from test_model import EXE, invoke


class WindowTests(unittest.TestCase):
    def test_collision(self):
        for key,tick,first,second,time in [
                ((3,0,4),0,1,5,476),((0,0,4),3,1,1,471),((3,0,4),6,5,1,476)]:
            run = capture(EXE,key,tick,repeat=6)
            obs = run['observation']
            self.assertEqual((obs['first'],obs['second'],obs['history']),(first,second,first|second))
            if tick!=6:
                self.assertEqual(run['reset_at'],280)
                self.assertEqual(len(run['trace']),time)
        old = capture(EXE,(3,0,4),0)
        self.assertEqual(set(old['observation']),{'history','bits','index','modulus'})

    def test_other_read_masks(self):
        for pattern in ['101','1100','10100','1000101','10010001']:
            masks = MASKS[:6]+(pattern,)+MASKS[7:]
            gap = len(pattern)
            for i in range(gap):
                key = (i,0,0)
                clean = capture(EXE,key,masks=masks)
                for tick in [0,1,2,gap,gap+1,gap+2]:
                    if not read(clean['trace'][tick]):
                        continue
                    run = capture(EXE,key,tick,repeat=gap,masks=masks)
                    self.assertTrue(all(e['panel'] in ('A','B') for e in run['trace'][:gap+3]))
                    self.assertEqual(run['observation']['history'],clean['observation']['history'])

    def test_capture_bounds(self):
        for n in range(1,7):
            waits = tuple(i%2 for i in range(2<<n))
            for gap in (n,64):
                run = capture(EXE,(0,0,0),bits=n,repeat=gap,waits=waits)
                self.assertEqual(run['observation']['repeat_after'],gap)

    def test_metadata_mutation(self):
        key = (3,0,4)
        table = [(2,3,w) for w in WAITS]
        local,_ = command(shift(MASKS,key),LAYOUTS[:2],CAPACITY,CUT,COST,3,table)
        for field in ('first','second','repeat_after','history','index'):
            run = capture(EXE,key,0,repeat=6)
            run['observation'][field] ^= 1
            with self.assertRaisesRegex(ValueError,'observation'):
                check(run,JOBS,local,280,LAYOUTS,COST,0,(3,2,table,CUT),0,6)

    def test_short_burst_and_last_legal_edge(self):
        jobs = [([[3]],[[5]])]*3
        opts = (1,'row',2,1,3,0,'1','1','1')
        table = [(2,3,w) for w in WAITS]
        local,args = command(opts,LAYOUTS[:2],188,1,0,3,table)
        for gap,tick,history,reset in [(3,None,6,12),(3,0,3,13),(9,None,6,12)]:
            deny = [] if tick is None else ['--deny-read-at',str(tick)]
            run = json.loads(invoke(inputs(jobs),*args,'--repeat-after',str(gap),*deny).stdout)
            self.assertEqual(run['observation']['history'],history)
            check(run,jobs,local,reset,LAYOUTS,0,WAITS[2*history+reset%2],(3,2,table,1),tick,gap)
        for gap in [-1,0,1,2,10,65]:
            proc = invoke(inputs(jobs),*args,'--repeat-after',str(gap))
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
        self.assertEqual(invoke(inputs(jobs),'--repeat-after','6').returncode,2)
