"""Compare bank grants, held responses, PE signatures and external bytes."""
from copy import deepcopy
from random import Random
import subprocess
import unittest

from examples.bank_watch import EXE, SMALL, Policy, audit, operands, run, schedule


class BankTests(unittest.TestCase):
    def test_small(self):
        for mode,mask,cycles in [('', '1',6),('serial','1',8),('elastic','1',7),('elastic','01',8)]:
            p = Policy(size=2,banks=2,width=2,mode=mode,mask=mask)
            r = run(SMALL,p)
            self.assertEqual(r['stats']['cycles'],cycles)
            self.assertEqual(r['c'],[[5]])
            r.pop('advance_watch')
            self.assertEqual(r,run(SMALL,p,watch=0))

    def test_conflicts(self):
        job = operands(4,5,4,Random(216))
        for mode in ('','serial','elastic'):
            runs = [run(job,Policy(mode=mode,a=i)) for i in range(4)]
            self.assertEqual(runs[0]['banking']['rounds_max'],4)
            self.assertLess(runs[1]['banking']['rounds_max'],4)
            for r in runs:
                self.assertEqual(r['banking']['reads'],40)
        job = operands(16,1,16,Random(0))
        r = run(job,Policy(size=16,banks=16,width=16))
        self.assertTrue(any(g[0]==31 for e in r['trace'] for g in e.get('grants',[])))

    def test_cancel(self):
        job = operands(3,3,3,Random(9))
        for mode in ('serial','elastic'):
            p = Policy(size=2,banks=2,width=2,mode=mode,mask='001',stalls=True,
                       read='10',write='01')
            n = len(list(schedule(job,p)))
            cancelled = 0
            for reset in range(n+2):
                r = run(job,p._replace(reset=reset))
                self.assertEqual('cancelled' in r,reset<n)
                cancelled += r.get('cancelled',{}).get('issued',-1)>=0
            self.assertGreater(cancelled,0)

    def test_mixed(self):
        rng = Random(216)
        for _ in range(75):
            s = rng.choice((1,2,3,4,8))
            b = rng.choice((1,2,3,4,6,8,16))
            job = operands(rng.randint(1,8),rng.randint(1,11),rng.randint(1,8),rng)
            job[0][0][0],job[1][-1][-1] = -128,127
            mode = rng.choice(('','serial','elastic'))
            p = Policy(s,b,rng.choice([x for x in range(1,b+1) if b%x==0]),
                       rng.randrange(b),rng.randrange(b),mode,'10100' if mode else '1',
                       '101','001',bool(rng.randrange(2)),rng.choice([-1,12,55]) if mode else -1)
            run(job,p)

    def test_tamper(self):
        p = Policy(size=2,banks=2,width=2,mask='01')
        r = run(SMALL,p)
        for e in r['trace']:
            e.update(phase='ignore',tile=-10,step=33)
        audit(r,SMALL,p)
        for keys,value in [
                (('trace',3,'grants',0,1),0),(('trace',3,'grants',0,3),-1),
                (('trace',3,'grants',1,0),0),(('trace',4,'response','issued'),2),
                (('trace',4,'response','ready'),0),(('trace',4,'response','lanes',0,1),2),
                (('trace',5,'response','ready'),False),(('trace',5,'stale'),{}),
                (('flight','samples',1,4),7),(('flight','samples',1,3),False),
                (('advance_watch','matched'),0), (('trace',2,'offset'),False)]:
            bad = deepcopy(r)
            target = bad
            for key in keys[:-1]:
                target = target[key]
            target[keys[-1]] = value
            with self.assertRaises(ValueError):
                audit(bad,SMALL,p)

    def test_reject(self):
        base = '--resume 1 --trace 1 --order snake --check-advance 4 --bandwidth 2'
        banks = ' --banks 2 --copy-width 2 --response elastic'
        for flags in ('',banks+' --stage 2',banks+' --split-words 1',
                      banks+' --return-path tagged --latency 2',banks+' --recycle 1'):
            proc = subprocess.run([EXE,*(base+flags).split()],input='1 1 1 1 1',text=True,
                                  capture_output=True)
            self.assertNotEqual(proc.returncode,0)
            self.assertFalse(proc.stdout)
