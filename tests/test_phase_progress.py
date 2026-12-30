"""Exercise the planner, frozen decision boundary and a sign reversal."""
import json
from itertools import product
import subprocess
import unittest

from examples.phase_progress import (NEW, READY, DELAYS, MOVES, SHAPES, MASKS, SLOW,
                                     STABLE, d, grant, operands, packets, planned_grants, replay, setup)
from examples.phase_policy import CAL, TEST
from examples.phase_hint import STEPS
from verify.banking import rounds
from verify.phase_learning import Adaptive


class ProgressTest(unittest.TestCase):
    def test_split(self):
        self.assertTrue(set(NEW).isdisjoint(SHAPES))
        for masks,slow,cuts in (CAL,TEST,(MASKS,SLOW,STEPS)):
            self.assertTrue(set(DELAYS).isdisjoint(slow))
            self.assertTrue({t for t,_ in MOVES[1:]}.isdisjoint(cuts))
            for new,old in product(READY,masks):
                self.assertNotIn(new*3,old*128)

    def test_no_opportunity_and_corruption(self):
        mask = READY[0]
        job,a,b,p = setup((1,1,1),mask,False)
        lat = [24]*64
        lat[p] = 59
        run = replay((1,1,1),mask,False,0,59,STABLE)[2]
        meta = run['probe_wait']
        self.assertEqual(meta,dict(policy='progress',planned=1,prior=-1,bucket=-1,decision=-1,clock=-1))
        for key,value in [('planned',True),('planned',2),('prior',0),('bucket',0),('decision',1)]:
            run['probe_wait'] = dict(meta,**{key:value})
            with self.assertRaisesRegex(AssertionError,'wrong probe record'):
                d.check(run,job,4,mask,lat,a,b,'all','elastic',False,p,'accept',0,
                        STABLE,'restart','progress')

    def test_hidden_first_reply(self):
        for n in (0,-1,True):
            with self.assertRaises(ValueError):
                Adaptive(0,'accept',1,'1','restart',False,True,n)
        h = Adaptive(0,'accept',1,'1','restart',False,True,3)
        h.previous = {0}
        h.edge = 64
        h.pairs = [(0,64)]
        self.assertTrue(h.block(64))
        self.assertEqual((h.prior,h.bucket,h.probe_clock()),(1,1,-1))

    def test_same_history_reverses_outcome(self):
        x,y = [replay(NEW[1],READY[1],False,0,59,m) for m in (STABLE,(133,1))]
        for a,b in zip(x,y):
            self.assertEqual(a['trace'][:572],b['trace'][:572])
        self.assertEqual(x[2]['probe_wait'],dict(policy='progress',planned=32,prior=19,
                                                bucket=2,decision=571,clock=571))
        self.assertEqual([[r['transaction']['commit_cycle'] for r in group] for group in (x,y)],
                         [[925,925,951],[957,957,925]])

    def test_mesh_and_bank_limits(self):
        mask = READY[0]
        for size,banks in [(1,4),(2,4),(3,4),(4,8),(8,8),(16,16)]:
            job = operands(size,3,size)
            # The cold transfer helper assumes a 2x2 mesh. A single lane
            # with the same panel byte count gives identical launch beats.
            proxy = operands(1,3*size,1)
            a = grant(4,('10',mask),d.DEMO,proxy,0)+1
            b = grant(4,('10',mask),d.DEMO,proxy,a)+1
            lat = [24]*64
            lat[13] = 59
            args = d.command(4,mask,lat,a,b,'all') + [
                '--avoid-phase','13','--learn-phase','accept','--latency-step','199,63',
                '--phase-recovery','restart','--probe-wait','progress']
            for key,value in [('--size',size),('--banks',banks)]:
                args[args.index(key)+1] = str(value)
            run = json.loads(subprocess.check_output(args,input=d.encode(*job)*2,text=True,timeout=10))
            expected = [(0,step,g) for step,groups in enumerate(rounds(*job,size,banks,0,0))
                        for g in groups if g]
            self.assertEqual(run['probe_wait']['planned'],len(expected))
            self.assertEqual(packets(run),expected)

    def test_skew_and_clipped_tiles(self):
        mask = READY[0]
        job,a,b,p = setup((3,5,3),mask,False)
        left,right = job
        lat = [24]*64
        lat[p] = 59
        args = d.command(4,mask,lat,a,b,'all') + [
            '--avoid-phase',str(p),'--learn-phase','accept','--latency-step','133,63',
            '--phase-recovery','restart','--probe-wait','progress']
        totals = set()
        for sa,sb in product(range(4),repeat=2):
            cmd = args+['--skew-a',str(sa),'--skew-b',str(sb)]
            r = json.loads(subprocess.check_output(cmd,input=d.encode(*job)*2,text=True,timeout=10))
            expected = []
            for tile,(i,j) in enumerate(((0,0),(0,2),(2,2),(2,0))):
                top = [row[j:j+2] for row in right]
                for step,groups in enumerate(rounds(left[i:i+2],top,2,4,sa,sb)):
                    expected.extend((tile,step,g) for g in groups if g)
            n = planned_grants(job,2,4,sa,sb)
            self.assertEqual(r['probe_wait']['planned'],n)
            self.assertEqual(len(expected),n)
            self.assertEqual(packets(r),expected)
            self.assertEqual(r['c'],[[sum(x*y for x,y in zip(row,col))
                                      for col in zip(*right)] for row in left])
            totals.add(n)
        self.assertGreater(len(totals),1)
        for key,bad in [('--learn-phase','valid'),('--phase-recovery','disable'),
                        ('--probe-wait','fraction')]:
            cmd = args.copy()
            cmd[cmd.index(key)+1] = bad
            fail = subprocess.run(cmd,input=d.encode(*job)*2,text=True,capture_output=True,timeout=10)
            self.assertGreater(fail.returncode,0)
            self.assertFalse(fail.stdout)


if __name__=='__main__':
    unittest.main()
