"""Test early slot release, downstream stability, and the deadline boundary."""
from dataclasses import replace
from itertools import product
import unittest

from examples.output_buffer import bounds, load, replay_case, witness
from examples.sink_stall import baseline, finish, MASKS, delays, verify
from examples.shared_deadline import setting
from verify.coupled import measure
from verify.two_clients import validate


class OutputBuffer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = baseline()
        cls.data = load()

    def test_stall_and_refill(self):
        direct,buffer = self.data['cases']
        for d in range(4):
            for output,case in [(False,direct[d]),(True,buffer[d])]:
                run = verify(self.src,24,3,(29,84),4,0 if d else -1,d or 1,output)
                self.assertEqual(run,case)
                self.assertEqual(run['held'],list(range(30,30+d)))
        self.assertEqual(direct[0],buffer[0])
        for r in (direct[3],buffer[3]):
            self.assertEqual(r['returns'][:2],[30,32])
            self.assertEqual(r['accepted'][:2],[33,34])
        self.assertEqual([r['grants'][2] for r in (direct[3],buffer[3])],[35,32])
        self.assertEqual([r['joint'] for r in (direct[3],buffer[3])],[149,144])
        self.assertIn([42,'peer'],direct[3]['collisions'][1])
        self.assertEqual(buffer[2]['returns'][1],buffer[2]['accepted'][0])

    def test_periodic_stress(self):
        # Full split-K. The independent predictor checks every peer payload,
        # occupancy, arbitration event and held transfer, including final drain.
        cfg = replace(setting((2,'Head',*MASKS),3),resets=(29,84))
        peak = 0
        for depth,gap,ready in product((1,2,3),(0,2),('1','001','00000000001','10100')):
            peer = ('rr',16,0,2,gap,depth,ready,'ordered',(2,1,6,1),'buffer')
            job = measure(*self.src,replace(cfg,peer=peer))
            sinks = job['peer_sink']
            self.assertEqual([s[0] for s in sinks if s[2]],list(range(16)))
            for prev,nxt in zip(sinks,sinks[1:]):
                if prev[0]>=0 and not prev[2]:
                    self.assertEqual(prev[:2],nxt[:2])
            self.assertEqual(sinks[-1][3:], [0,0])
            self.assertLessEqual(max(s[3] for s in sinks),depth+1)
            peak = max(peak,max(s[4] for s in sinks))
        self.assertEqual(peak,4)

    def test_deadline_frontier(self):
        direct,buffer = self.data['tables']
        self.assertEqual(bounds(direct),[None,None,None,None,50,50])
        self.assertEqual(bounds(buffer),[None,60,56,51,48,48])
        for table in (direct,buffer):
            for limit,bound in enumerate(bounds(table),145):
                best = [min((p[0]-t for s,j,p,_ in table if s>=t and j[0]<=limit),default=999)
                        for t in range(55)]
                self.assertEqual(bound,max(best) if max(best)<=65 else None)
        # Even with no contention the burst needs at least 25 clocks.
        for extra,t,limit in [(False,13,148),(True,40,145)]:
            for s,j,p,_ in self.data['tables'][extra]:
                if t<=s<=t+40:
                    entry = j if j[0]>limit else p
                    run = witness(self.src,s,entry,extra)
                    self.assertTrue(run['joint']>limit or run['peer']-t>65)
        self.assertEqual(replay_case(self.data,'buffer',147,0,'peer')['turnaround'],56)

    def test_invalid(self):
        for suffix in [('tagged',(5,),'buffer'),('ordered',(5,),'bad')]:
            with self.assertRaises(ValueError):
                validate(('rr',8,0,5,0,2,'1',*suffix))
        for d in (False,0,4,-1):
            with self.assertRaises(ValueError):
                finish(0,0,(),MASKS,2,delays=delays(0),duration=d)
        for args in [('direct',148,13,'joint'),('buffer',145,40,'peer'),('other',147,2,'peer')]:
            with self.assertRaises(ValueError):
                replay_case(self.data,*args)
