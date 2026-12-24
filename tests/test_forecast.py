from copy import deepcopy
import subprocess
import unittest

from examples.forecast import NOMINAL, replay, witness
from examples.fetch import case
from examples.reshape import checked_bounds
from verify.descriptor import audit_setup
from verify.restart_bound import gap, restart_bound, phase_bound
from verify.split_k import BINARY, expected, run


def fixture(ack,edges=(),**kw):
    a,o = case(resets=edges,fetch=None,ack=ack)
    return a,dict(o,tags=(2,4,4),**kw)


class ForecastTests(unittest.TestCase):
    def test_deadline_and_first_missing_grant(self):
        shifted = '00010000'
        lost = NOMINAL+'00000000'+NOMINAL*2
        self.assertEqual([gap(s) for s in (NOMINAL,shifted,lost)],[8,8,16])
        self.assertEqual(replay(NOMINAL,'forecast'),[28,[0,3,11],[7,15,23]])
        self.assertEqual(replay(shifted,'forecast'),[32,[0,3,12],[11,19,27]])
        self.assertEqual(replay(lost,'forecast'),[36,[0,3,11],[7,23,31]])
        for kw in [dict(feedback=3),dict(forecast=NOMINAL)]:
            a,b = [checked_bounds(*fixture(s,(2,),**kw))[0] for s in (NOMINAL*4,lost)]
            self.assertEqual(a['events'][:15],b['events'][:15])
            self.assertEqual((a['events'][15][6],b['events'][15][6]),(1,0))
            self.assertEqual(a['c'],b['c'])

    def test_latest_service(self):
        for mode in ('forecast','feedback'):
            for g in range(1,9):
                mask,row = witness(mode,[g-1]*3)
                self.assertEqual(gap(mask),g)
                self.assertEqual(replay(mask,mode),row)
        for waits in [(0,1),(0,1,8),(-1,0,0)]:
            with self.assertRaises(ValueError):
                witness('forecast',waits)

    def test_no_future_grant_knowledge(self):
        # Vary the entire future after t. Until t, issued requests,
        # held offers and consumed replies must be indistinguishable.
        for kw in [dict(feedback=3),dict(forecast=NOMINAL)]:
            base,_ = checked_bounds(*fixture(NOMINAL*4,(2,),**kw))
            for t in range(1,23):
                mask = (NOMINAL*4)[:t]+'1'*(32-t)
                alt,_ = checked_bounds(*fixture(mask,(2,),**kw))
                self.assertEqual(alt['events'][:t],base['events'][:t],(t,kw))

    def test_observed_release_and_timeout(self):
        args,opts = fixture('1',feedback=12)
        job,_ = checked_bounds(args,opts)
        self.assertEqual([i for i,e in enumerate(job['events']) if e[0]=='G' and e[4]],[0,5])
        corrupt = deepcopy(job)
        corrupt['events'][4][2:5] = [8,1,1]
        with self.assertRaisesRegex(ValueError,'clock 4 tag offer'):
            audit_setup(corrupt,args,opts)
        self.assertEqual(replay(NOMINAL,'feedback',4)[1],[0,3,8,16])
        self.assertEqual(replay(NOMINAL,'forecast',4)[0],26)
        self.assertEqual(replay(NOMINAL,'feedback',4)[0],34)

    def test_stale_transfer_on_issue_edge(self):
        # X at 3, new A issues as the cancelled A retires at 4.
        args,opts = fixture('1',(3,),feedback=32)
        job,_ = checked_bounds(args,opts)
        self.assertEqual(job['events'][4][4:8],[1,0,1,0])
        self.assertEqual(job['events'][5][2:5],[8,0,1])

    def test_compatibility_and_reset_train(self):
        for ack in ('1','00101','0'*31+'1'):
            for kw,prior in [(dict(forecast=ack),dict(defer=True)),(dict(feedback=1),{})]:
                a,o = fixture(ack,tuple(range(2,258)),**kw)
                j,_ = checked_bounds(a,o)
                baseline = checked_bounds(*fixture(ack,o['reset'],**prior))[0]
                self.assertEqual(j,baseline)
                self.assertEqual(run(*a,**o,trace=False),expected(*a,**o,trace=False))

    def test_invalid_options(self):
        for key,v in [('forecast','0'),('forecast','x1'),('forecast','1'*33),
                      ('feedback',0),('feedback',33),('feedback',-1)]:
            args,opts = fixture('1',**{key:v})
            with self.assertRaises(ValueError):
                expected(*args,**opts)
            for fn in (restart_bound,phase_bound):
                extra = {'scratch':20} if fn==phase_bound else {}
                with self.assertRaises(ValueError):
                    fn((1,1,1,1),args[4],opts['posted'],'1',descriptor=True,
                       tags=opts['tags'],**extra,**{key:v})
            cmd = [BINARY,'--posted','address','2','1','1','--reshape','overlap','1',
                   '--descriptor','--tags','2','4','4','--'+key,str(v)]
            p = subprocess.run(cmd,input='1 1 1 1 20 1 1 1 -1 1 2 3',text=True,capture_output=True)
            self.assertEqual((p.returncode,p.stdout),(2,''))
        for kw in [dict(defer=True,feedback=1),dict(forecast='1',feedback=1)]:
            with self.assertRaises(ValueError):
                expected(*fixture('1')[0],**fixture('1',**kw)[1])
