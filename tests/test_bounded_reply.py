"""Check the grant, the cost of cancellation and the one-pass limit."""
from copy import deepcopy
import subprocess
import unittest

from examples.bounded_reply import FAST, LIMIT, SLOW, PROGRAM, replay, timeline
from examples.payload import experiment
from examples.split_reply import Capture, JobDelays, workload
from verify.spill_arrivals import check, simulate
from verify.split_k import run
from verify.split_reply import audit_split


def audit(job):
    enabled = [t for t,r in enumerate(job['coupled']) if r[19]]
    audit_split(job,2,4,enabled,bounded=True)


class BoundedReply(unittest.TestCase):
    def test_forward_eliminates_request(self):
        a,b = replay(FAST)
        self.assertEqual([j['publication_clocks'] for j in (a,b)],[113,100])
        self.assertEqual(a['arrivals'][:-1],b['arrivals'])
        self.assertEqual(timeline(b)[87],['','R8','J',['W6','W7']])
        self.assertEqual([r[1] for r in b['returns'][-3:]],[8,6,7])
        self.assertEqual(b['events'][93],['Y',2,6,8,1,-4,23])
        self.assertEqual(a['events'][104][:3],['R',2,6])

    def test_second_read_must_wait(self):
        a,b = replay(LIMIT)
        self.assertEqual([j['publication_clocks'] for j in (a,b)],[97,97])
        r = timeline(b)
        self.assertEqual(r[80],['R8','R8','J',['W7']])
        self.assertEqual(r[84][0],'R9')
        self.assertEqual(r[85][1],'W7')
        self.assertEqual(r[90][1],'R9')
        # Force R9 to pass W7 for a second time.
        x,y = b['returns'][-2:]
        x[1:],y[1:] = y[1:],x[1:]
        with self.assertRaisesRegex(ValueError,'clock 85 repeated bypass'):
            audit(b)

    def test_reset_reverses_gain(self):
        a,b = replay(SLOW)
        self.assertEqual([j['publication_clocks'] for j in (a,b)],[107,112])
        self.assertEqual(timeline(b)[40][-1],['W3'])
        self.assertEqual(b['events'][43][0],'R')
        self.assertEqual(timeline(b)[45][1:3],['','X'])
        self.assertEqual([r[:5] for r in b['returns'][4:6]],
                         [[50,3,'W',6,1],[55,5,'R',4,1]])
        self.assertEqual([j['events'][t][0] for j,t in [(a,61),(b,66)]],['I','I'])

    def test_address_and_owner_mutations(self):
        _,b = replay()
        for index,field,value in [(84,2,4),(87,5,7)]:
            bad = deepcopy(b)
            bad['events'][index][field] = value
            with self.assertRaisesRegex(ValueError,'clock 87 changed reply order'):
                audit(bad)

    def test_granted_order_is_required(self):
        args,opts = workload(35,JobDelays(((1,64),(1,1))),'10000000001')
        with self.assertRaises(ValueError):
            check(replay()[0],args,opts,Capture(1,0,12),2,'bounded')

    def test_panel_contention(self):
        args,opts = experiment([(2,6,4,2)]*2,(35,),tags=(2,4,1))
        opts.update(refill='dual',queue=(2,(1,3),'1001'),
                    posted=('guarded',4,JobDelays(((1,1),(4,1))),'1001'))
        for lane in ('rr','rr-all','panel','spill'):
            j = simulate((*args[:3],60),dict(opts,lane=lane),Capture(1,0,12),2,PROGRAM,'bounded')
            self.assertEqual(j['contests'],3)
            self.assertEqual(timeline(j)[91][-1],['W10'])
            self.assertTrue(all(row[0]!=91 for row in j['lane']))

    def test_held_ingress_and_depth(self):
        args,opts = workload()
        for n in (1,2,32):
            j = simulate(args,opts,Capture(1,0,64),n,PROGRAM,'bounded')
            self.assertEqual(j['reply_state'][64],[4,0,-1])
            self.assertEqual(j['publication_clocks'],131)
        for n in (0,33):
            with self.assertRaises(subprocess.CalledProcessError) as err:
                run(*args,**opts,observe='data',capture=Capture(1,0,12).prefix(),
                    reserve='bounded',return_buffer=n,capture_errors=True,binary=PROGRAM)
            self.assertEqual(err.exception.returncode,2)

    def test_cancelled_head_blocks_younger_read(self):
        _,b = replay((44,'1000000',64,14,2,12))
        self.assertEqual(b['reply_state'][110],[2,2,4])
        self.assertEqual([r[:5] for r in b['returns'] if 119<=r[0]<=133],
                         [[119,8,'W',6,0],[126,4,'R',2,1],[133,10,'R',2,0]])

    def test_two_resets_preserve_stale_owners(self):
        small = (1,4,3,2)
        a,o = experiment([(2,4,4,2),small,small],(35,62),tags=(2,4,1))
        o['posted'] = ('guarded',4,JobDelays(((1,64),(1,64),(1,40))),'1')
        j = simulate((*a[:3],44),o,Capture(1,0,12),2,PROGRAM,'bounded')
        self.assertEqual(j['c'],[96,-39,54])
        self.assertEqual(j['publication_clocks'],142)
        self.assertEqual([r[4] for r in j['returns'][-3:]],[1,1,0])
