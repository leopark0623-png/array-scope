import subprocess
import unittest

from examples.return_lane import MODES, checked, replay
from verify.return_lane import audit
from verify.split_k import BINARY


class ReturnLaneTests(unittest.TestCase):
    def test_distinct_timing_identical_dots(self):
        jobs = [replay(mode) for mode in MODES]
        self.assertEqual([(j['cycles'],j['bytes']['R']) for j in jobs],
                         [(145,40),(97,16),(74,0),(157,40)])
        for job in jobs:
            self.assertEqual(job['scratch'],140)
            self.assertEqual(job['c'],[-55504,3052,-44434,2314,-12372,552])
        self.assertNotIn('lane',jobs[0])

    def test_late_rival_and_fairness(self):
        job = replay('spill')
        self.assertEqual([r for r in job['lane'] if 36<=r[0]<=39],
                         [[36,1,-1,1,0],[37,1,0,1,0],[38,1,0,1,0],[39,1,0,1,1]])
        self.assertEqual([t for t,p,s,owner,f in job['lane'] if f and p>=0 and s>=0],
                         [39,43,47,51])
        self.assertEqual([o for t,p,s,o,f in replay()['lane'] if f and min(p,s)>=0],
                         [1,0,1])
        next(r for r in job['lane'] if r[0]==37)[3] = 0
        with self.assertRaisesRegex(ValueError,'clock 37 source changed'):
            audit(job,(5,(1,),'0001'),('retain',10,(11,),'0001'),'spill')

    def test_reset_during_contest(self):
        job = replay(reset=43)
        self.assertEqual(job['events'][43][0],'X')
        self.assertFalse(any(r[0]==43 for r in job['lane']+job['returns']))
        self.assertEqual(job['events'][47][0],'D')
        self.assertIn([47,2,0,1,1],job['lane'])
        self.assertEqual(job['returns'][0][:5],[51,0,'W',0,1])
        self.assertEqual(job['c'],replay()['c'])

    def test_trace_omission(self):
        for mode in MODES[1:]:
            self.assertEqual(replay(mode,trace=False),
                             dict(replay(mode),events=[],returns=[],lane=[]))

    def test_odd_tail_and_stalls(self):
        args = ([[127,-128,3,0,-1]],[[1,-2,3]]*5,2,48,('10','100','01'))
        for policy in ('global','address','forward','retain'):
            for mode in MODES[1:]:
                opts = dict(refill='shared',queue=(2,(4,1),'01'),
                            posted=(policy,3,(6,2,1),'01'),lane=mode)
                job = checked(args,**opts)
                self.assertEqual(job['c'],[1,-2,3])
                self.assertEqual(checked(args,reset=job['returns'][0][0],**opts)['c'],job['c'])

    def test_single_slot_and_sparse_ready(self):
        mask = '0'*31+'1'
        job = checked(([[-128]], [[-128]], 1, 18),refill='dual',
                      queue=(1,(64,),mask),posted=('address',1,(1,),mask),lane='rr')
        self.assertEqual((job['contests'],job['c']),(0,[16384]))

    def test_malformed(self):
        queue = '--refill dual --queue 2 1 01 '
        posted = '--posted address 1 1 01 '
        for args in [queue+posted+'--lane wrong', posted+'--lane rr', queue+'--lane rr',
                     queue+posted.replace('01','1')+'--lane spill',queue+posted+'--lane']:
            result = subprocess.run([BINARY,*args.split()],input='1 1 1 1 26 1 1 1 -1 1 1 1',
                                    text=True,capture_output=True,timeout=5)
            self.assertEqual((result.returncode,result.stdout),(2,''))
