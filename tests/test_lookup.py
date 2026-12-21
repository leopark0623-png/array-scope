"""Prepared decisions, setup boundaries and finite wait optimization."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples'))
from disturbance import (CAPACITY, COST, CUT, JOBS, LAYOUTS, MASKS, WAITS,
                         capture, check, command, inputs, shift)
from joint import optimize, scenarios, audit_scenarios
from lookup import policies, load
from test_model import EXE, invoke


class LookupTests(unittest.TestCase):
    def test_edge_contract(self):
        jobs = [([[3]],[[5]])]*3
        opts = (1,'row',2,1,3,0,'1','1','1')
        table = [(2,3,w) for w in WAITS]
        local,args = command(opts,LAYOUTS[:2],188,1,0,3,table)
        # Reset at 12. History ending at 11 leaves no lookup clock.
        for gap in (8,9):
            flags = [*args,'--repeat-after',str(gap)]
            ideal = json.loads(invoke(inputs(jobs),*flags).stdout)
            proc = invoke(inputs(jobs),*flags,'--prepare-pair','1')
            if gap==9:
                self.assertEqual((proc.returncode,proc.stdout),(2,''))
                self.assertIn('before pair ready',proc.stderr)
            else:
                run = json.loads(proc.stdout)
                check(run,jobs,local,12,LAYOUTS,0,WAITS[12],(3,2,table,1),repeat=8,prepare=True)
                self.assertEqual(run.pop('prepared')['ready'],12)
                self.assertEqual(run,ideal)

    def test_admission(self):
        for bits,count in [(0,2),(2,4),(2,12)]:
            _,args = command(MASKS,LAYOUTS[:2],CAPACITY,CUT,COST,bits,[(2,3,1)]*count)
            self.assertEqual(invoke(inputs(JOBS),*args,'--prepare-pair','1').returncode,2)
        for val in ('1','-1','2',''):
            self.assertEqual(invoke(inputs(JOBS),'--prepare-pair',val).returncode,2)

    def test_both_rows_and_metadata(self):
        actions = [(2,3,w) for w in WAITS]
        caps = policies()['pair'][1]
        for key in [(0,0,0),(0,1,0)]:
            local,_ = command(shift(MASKS,key),LAYOUTS[:2],CAPACITY,CUT,COST,3,actions)
            run = capture(EXE,key,repeat=6,caps=caps,prepare=True)
            idx = run['observation']['index']
            self.assertEqual(idx,2+key[1])
            self.assertEqual(run['prepared']['ready'],10)
            for field in ('base','ready','rows'):
                changed = json.loads(json.dumps(run))
                if field=='rows':
                    changed['prepared'][field][1-idx%2][-1] ^= 1
                else:
                    changed['prepared'][field] += 1
                with self.assertRaisesRegex(ValueError,'prepared pair'):
                    check(changed,JOBS,local,run['reset_at'],LAYOUTS,COST,WAITS[idx],
                          (3,2,actions,CUT),repeat=6,caps=caps,prepare=True)

    def test_nonuniform_layout(self):
        actions = [(2,3,1),(3,4,2),(4,2,3),(5,0,0)]
        for w in range(2):
            local,args = command(shift(MASKS,(0,w,0)),LAYOUTS[:2],512,CUT,COST,1,actions)
            args += ['--prepare-pair','1','--retry-caps','/'.join(','.join([str(s)]*5)
                     for _,s,_ in actions)]
            run = json.loads(invoke(inputs(JOBS),*args).stdout)
            idx = run['reset_at']%2
            slots,space,wait = actions[idx]
            check(run,JOBS,local,run['reset_at'],(*LAYOUTS[:2],(slots,space)),COST,wait,
                  (1,2,actions,CUT),caps=[[s]*5 for _,s,_ in actions],prepare=True)

    def test_joint_minima(self):
        cases = load('disturbance','study')['cases']
        self.assertEqual(scenarios(cases),audit_scenarios(cases))
        results = optimize(cases)
        for cost,protect,late,new,name in [(0,False,224,5,'pair'),(0,True,267,0,'protected'),
                                            (1,False,319,80,'shared'),(1,True,319,80,'shared')]:
            best = results[cost,protect]
            self.assertEqual(len(best),12)
            self.assertEqual(sum(v[0] for v in best.values()),late)
            self.assertEqual(sum(v[1] for v in best.values()),new)
            waits,caps,_ = policies()[name]
            for addr,(_,_,_,wait,limits) in best.items():
                self.assertEqual((wait,list(limits)),(waits[addr],caps[addr]))


if __name__=='__main__':
    unittest.main()
