"""Shared-port staging and irrevocable prefetch offers."""
from copy import deepcopy
from random import Random
import subprocess
import unittest

from examples.staging_watch import cases, crossings, EXE, JOB, LAYOUT, run
from test_model import operands
from test_stream import oracle
from verify.staging import audit, staged


class StagingWatchTests(unittest.TestCase):
    def baseline(self,job,layout,policy,budget):
        size,cache,order = layout
        width,read,write,reset,holds = policy
        got = run(job,layout,policy,budget)
        want = oracle(*job,size,order,cache,width,budget,holds,read,write,reset)
        self.assertEqual((got['trace'],got['stats']),want[2:])
        return got

    def test_crossings(self):
        count = 0
        for job,layout,policy in cases():
            width = policy[0]
            for budget in (width-1,width,2*width,32):
                self.baseline(job,layout,policy,budget)
                run(job,layout,policy,budget,True)
                for t,_ in crossings(list(staged(job,layout,policy,budget))):
                    count += 1
                    for reset in range(t,t+3):
                        self.baseline(job,layout,(*policy[:3],reset,True),budget)
        self.assertEqual(count,28)

    def test_phase_reverses_ranking(self):
        for write,expected in [('10',[27,25,27,25]),('01',[28,28,26,28])]:
            policy = (1,'101',write,-1,False)
            runs = [run(JOB,LAYOUT,policy,b,s) for b,s in
                    [(0,False),(1,False),(2,False),(2,True)]]
            self.assertEqual([r['stats']['cycles'] for r in runs],expected)
            self.assertEqual([r['stats']['drain'] for r in runs],[0,0,1,0])
            for r in runs:
                self.assertEqual(r['c'],[[4,6]])
                self.assertEqual((r['stats']['read_bytes'],r['stats']['write_bytes']),(6,8))

    def test_held_before_last(self):
        # t=4 offers the first byte. It remains held through t=8.
        for skip in (False,True):
            policy = (1,'111100000', '1',-1,False)
            r = run(JOB,LAYOUT,policy,2,skip)
            rows = r['trace'][4:10]
            self.assertEqual([e['ready'] for e in rows],[False]*5+[True])
            self.assertEqual({(e['panel'],e['offset'],e['data'],e['target'],e['early'])
                              for e in rows},{('B',0,'03',1,True)})
            self.assertEqual(r['stats']['drain'],4)
            for reset in range(len(r['trace'])+2):
                run(JOB,LAYOUT,(*policy[:3],reset,False),2,skip)

    def test_full_beat_and_resume(self):
        job = operands(3,5,3,Random(215))
        layout = (2,2,[0,3,2,1])
        policy = (3,'10000','001',-1,True)
        low = self.baseline(job,layout,policy,2)
        self.assertEqual(low['stats']['prefetched'],0)
        for budget in (3,4,5,7,8,10,4096):
            got = self.baseline(job,layout,policy,budget)
            self.assertLessEqual(got['stats']['peak_bytes'],budget)
            other = run(job,layout,policy,budget,watch=0)
            got.pop('advance_watch')
            got.pop('skip_final_prefetch')
            self.assertEqual(got,other)
        self.assertGreater(got['stats']['resumed'],0)

    def test_random_layouts(self):
        rng = Random(215)
        for i in range(100):
            size = rng.choice((1,2,4,8,16))
            job = operands(rng.randint(1,9),rng.randint(1,12),rng.randint(1,10),rng)
            job[0][0][0],job[1][-1][-1] = -128,127
            layout = (size,rng.choice([2,3,5,128]),rng.choice(['row','col','snake']))
            masks = ['1','001','01011','10000']
            policy = (rng.choice([1,2,5,16]),rng.choice(masks),rng.choice(masks),
                      rng.choice([-1,0,1,47,100]),bool(i%2))
            budget = rng.choice([1,3,7,8,13,4096])
            self.baseline(job,layout,policy,budget)
            run(job,layout,policy,budget,True)

    def test_capture_integrity(self):
        policy = (1,'101','10',-1,False)
        good = run(JOB,LAYOUT,policy,2)
        for e in good['trace']:
            e.update(phase='ignore',tile=100,step=7,fill=999)
        audit(good,JOB,LAYOUT,policy,2)
        for key,value in [('offset',0),('panel','C'),('target',0),('early',False),
                          ('ready',False),('data','00'),('data','0303'),('cycle',7)]:
            bad = deepcopy(good)
            bad['trace'][8][key] = value
            with self.assertRaises(ValueError):
                audit(bad,JOB,LAYOUT,policy,2)
        for cut in ('sample','tail','policy'):
            bad = deepcopy(good)
            if cut=='sample':
                bad['flight']['samples'].pop(1)
            elif cut=='tail':
                bad['trace'].pop()
            else:
                bad['skip_final_prefetch'] = True
            with self.assertRaises(ValueError):
                audit(bad,JOB,LAYOUT,policy,2)

    def test_reject(self):
        for flags in ('--check-advance 2 --stage 1','--check-advance 3 --skip-final-prefetch 1',
                      '--skip-final-prefetch 1 --stage 1','--check-advance 3 --skip-final-prefetch 2'):
            p = subprocess.run([EXE,'--trace','1','--resume','1',*flags.split()],
                               input='1 1 1 1 1',text=True,capture_output=True)
            self.assertNotEqual(p.returncode,0)
            self.assertFalse(p.stdout)
