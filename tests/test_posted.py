import copy
import subprocess
import unittest

from examples.posted_study import SMALL, POLICIES, small, checked
from verify.split_k import BINARY, compare


class PostedTests(unittest.TestCase):
    def test_one_edge_boundary(self):
        for policy, delay, event, cost in [('forward',14,'R',55), ('forward',15,'Y',43),
                                           ('retain',14,'K',43), ('retain',15,'Y',43)]:
            job = small(policy,delay)
            self.assertEqual(job['cycles'],cost)
            self.assertEqual(job['events'][25][0],event)
            self.assertEqual(job['c'],[20,25,30,35,40])
            self.assertEqual(job['bytes']['R'],20 if event=='R' else 12)
            self.assertEqual(job['returns'][3], [10+delay,1,'W',2,0,6,8])

    def test_reset_on_forward_and_drain(self):
        job = small('forward',64)
        self.assertEqual(job['events'][-1][0],'Z')
        for t in (25,job['cycles']-1):
            replay = small('forward',64,t)
            self.assertEqual(replay['events'][t][0],'X')
            self.assertEqual(replay['c'], job['c'])
            self.assertTrue(replay['stale'])
            self.assertFalse(any(r[0]==t for r in replay['returns']))

    def test_tied_returns(self):
        job = checked(SMALL,posted=('global',2,(6,4,1),'0001'))
        self.assertEqual([r[:2] for r in job['returns'][:2]],[[15,0],[19,1]])
        self.assertEqual(job['peak'],2)
        self.assertIn(1,[e[5] for e in job['events'] if e[0]=='H'])

    def test_tail_reset_and_same_address(self):
        args = ([[2,3,4]],[[5],[7],[11]],1,18)
        for p in POLICIES:
            opts = dict(posted=(p,2,(23,2,7),'01'))
            for t in (-1,6,10,27):
                job = checked(args,reset=t,**opts)
                self.assertEqual(job['c'],[75])
                self.assertTrue(all(row[-1]==0 for row in job['returns']))
                self.assertEqual(checked(args,reset=t,trace=False,**opts),
                                 dict(job,events=[],returns=[]))
                self.assertEqual(job['completed'],len(job['returns']))

    def test_reset_during_panel_drain(self):
        # The old write completes while the operand queue is still draining.
        args = ([[1,2,3,4,5]], [[1,2,3]]*5, 1, 44)
        opts = dict(queue=(3,(8,5),'1'),refill='dual',posted=('retain',2,(6,1),'1'))
        clean = checked(args, **opts)
        t = next(i for i,e in enumerate(clean['events']) if e[0]=='W')
        replay = checked(args,reset=t+4,**opts)
        self.assertEqual(replay['events'][t+6][0],'D')
        self.assertEqual(replay['returns'][1][:5],[t+6,0,'W',0,1])

    def test_extremes_and_limits(self):
        for p in POLICIES:
            job = checked(([[-128]*4096], [[-128,127]]*4096,128,648),
                          posted=(p,32,(64,1),'01'))
            self.assertEqual(job['c'], [67108864,-66584576])
            self.assertEqual(job['completed'],0)
            job = checked(([[-128]*4096], [[-128,127]]*4096,128,392),
                          posted=(p,1,(64,1),'01'))
            self.assertEqual(job['c'], [67108864,-66584576])
            self.assertEqual(job['peak'],1)

    def test_mutated_receipt(self):
        job = small('retain',15)
        for field in (0,1,3,4,5):
            changed = copy.deepcopy(job)
            changed['returns'][3][field] += 1
            with self.assertRaisesRegex(ValueError, 'returns'):
                compare(changed,job)

    def test_reject(self):
        for params in ('relaxed 1 2 1','global 0 1 1','address 33 1 1','address 1 2 00',
                       'retain 1 65 1','forward 1 1, 1','retain 2 2 1','global 1 2'):
            job = subprocess.run([BINARY,'--posted',*params.split()],
                                 input='1 1 1 1 17 1 1 1 -1 0 1 2',text=True,capture_output=True)
            self.assertEqual((job.returncode,job.stdout),(2,''))
