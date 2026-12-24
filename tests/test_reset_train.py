import subprocess
import unittest

from examples.reset_train import DOT, GLOBAL, checked, history
from examples.return_lane import CASE
from verify.split_k import BINARY, schedule


class ResetTrainTests(unittest.TestCase):
    def test_two_resets_do_not_restore_old_store(self):
        job = checked(DOT, reset=(12,13), **GLOBAL)
        self.assertEqual((job['c'],job['cycles']), ([10],47))
        self.assertEqual(history(job)[2],(11,31,0,2,2))
        self.assertEqual(job['events'][18],['H',0,0,4,0,3,1])
        self.assertEqual(job['returns'][4],[37,4,'R',0,0,-28,0])
        job['returns'][2][4] = 0
        with self.assertRaisesRegex(ValueError,'clock 31 wrong cancellation flag'):
            history(job)

    def test_two_cancelled_generations_live_at_once(self):
        args = ([[1,2,3]], [[1,2,3],[4,5,6],[7,8,9]], 1, 28)
        job = checked(args,posted=('address',3,(1,60,48,1,1),'1'),reset=(9,17))
        self.assertEqual(history(job)[1:4],[(16,64,1,2,2),(65,66,2,2,3),(8,68,0,2,1)])
        self.assertEqual(job['c'],[30,36,42])
        self.assertEqual(job['stale'],2)

    def test_reset_during_panel_drain_and_shared_grant(self):
        opts = dict(refill='dual',queue=(5,(1,),'0001'),posted=('retain',10,(11,),'0001'),
                    lane='rr',reset=(37,39,43,44,45,47))
        job = checked(CASE,**opts)
        self.assertEqual([t for t,e in enumerate(job['events']) if e[0]=='X'],list(opts['reset']))
        self.assertEqual([row[0] for row in job['returns'][:3]],[55,63,71])
        self.assertEqual(job['events'][38][0],'D')
        self.assertEqual(job['events'][48][0],'D')
        self.assertEqual(job['stale'],3)
        self.assertEqual(checked(CASE,trace=False,**opts),dict(job,events=[],returns=[],lane=[]))

    def test_old_blocking_fence_survives_reset(self):
        for policy,cost in [('drain',48),('fence',47)]:
            opts = dict(spill=(policy,(20,1,1,1,1),'1'),reset=(5,10,11,24,25))
            job = checked((*DOT[:3],2),**opts)
            self.assertEqual(job['cycles'],cost)
            self.assertEqual(job['stale_completion'],26)
            self.assertEqual(job['events'][26][0],'F' if policy=='drain' else 'A')
            self.assertEqual(job['c'],[10])

    def test_reset_on_delayed_read_and_cancelled_return(self):
        for p in ('address','forward','retain','global'):
            # A read is pending when reset arrives. The old read cannot
            # satisfy the second attempt even if both addresses match.
            opts = dict(posted=(p,2,(1,20,1,1),'1'),reset=(10,11,28,29))
            job = checked(DOT,**opts)
            self.assertEqual(job['c'],[10])
            self.assertEqual(job['resets'],4)
            if p!='retain':
                self.assertIn([30,1,'R',0,1,-28,0],job['returns'])

    def test_upper_limit_and_unreached_edges(self):
        job = checked(DOT,reset=range(256),**GLOBAL)
        one = checked(DOT,**GLOBAL)
        self.assertEqual(job['cycles'],one['cycles']+256)
        self.assertEqual(job['resets'],256)
        self.assertEqual(checked(DOT,reset=(one['cycles'],100000000),**GLOBAL),one)
        self.assertEqual(checked(DOT,reset=[],**GLOBAL),one)
        self.assertEqual(checked(DOT,reset=[3],**GLOBAL),checked(DOT,reset=3,**GLOBAL))

    def test_bad_schedule(self):
        for value in ('3,2','1,1','-1,3',',2','1,','-0','0,,1','1.2','2x','1,100000001',
                      ','.join(map(str,range(257)))):
            r = subprocess.run([BINARY],input=f'1 1 1 1 2 1 1 1 {value} 1 1 1',
                               text=True,timeout=5,capture_output=True)
            self.assertEqual((r.returncode,r.stdout),(2,''))
        for edges in ((3,2),(1,1),(-1,3),(0,100000001),range(257)):
            with self.assertRaises(ValueError):
                schedule(edges)
