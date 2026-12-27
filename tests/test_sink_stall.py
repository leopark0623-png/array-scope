import subprocess
import unittest

from examples.sink_stall import (BINARY, MASKS, STARTS, delays, direct, finish,
                                 load, merged, policy, windows, worst)


class SinkStall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()

    def test_pause_is_not_a_return_delay(self):
        original,safe = self.data['cases']
        base,held = original[0],original[6]
        self.assertEqual((base['joint'],held['joint'],safe[6]['joint']),(147,152,142))
        self.assertEqual(held['held'],[50])
        self.assertEqual((held['returns'][5],held['accepted'][5]),(50,51))
        self.assertEqual((base['grants'][7],held['grants'][7]),(51,53))
        self.assertEqual((base['stale'][1],held['stale'][1]),(60,62))
        self.assertEqual((base['deliveries'][5],held['deliveries'][5]),(96,101))
        self.assertEqual((base['stale'][-1],held['stale'][-1]),(108,114))
        self.assertIn([60,'peer'],held['collisions'][1])
        for group in (original,safe):
            for i,run in enumerate(group):
                for k,(returned,accepted) in enumerate(zip(run['returns'],run['accepted'],strict=True)):
                    self.assertEqual(accepted-returned,int(k+1==i))
                    if k>=2:
                        self.assertGreater(run['grants'][k],run['accepted'][k-2])
            last = group[-1]
            self.assertEqual(last['peer'],last['returns'][-1]+2)

    def test_bound(self):
        rows = self.data['rows']
        self.assertEqual([r[0] for r in rows],STARTS)
        self.assertEqual([r[0] for r in policy(rows,147)],self.data['safe'])
        for t,s in enumerate(self.data['safe']):
            best = min((p[0]-t,x) for x,j,p,_ in rows if x>=t and j[0]<=147)
            self.assertEqual(s,best[1])
        for key,expected in [('old',(152,50,20)),('safe',(147,56,0))]:
            joint,peer = [],[]
            for t,s in enumerate(self.data[key]):
                _,j,p,_ = rows[STARTS.index(s)]
                joint.append(j[0])
                peer.append(p[0]-t)
            self.assertEqual((max(joint),max(peer),sum(j>147 for j in joint)),expected)
        # To achieve 55 from arrival 49, release by 79 even on an open port.
        for s,j,p,_ in rows:
            if 49<=s<=79:
                _,phase,mask,pause,*edges = j if j[0]>147 else p
                a,b = finish(s,phase,edges,MASKS,2,delays=delays(mask),pause=pause)
                self.assertTrue(a>147 or b-49>55)
        self.assertEqual(worst(self.data,'safe',49,'peer')['turnaround'],56)

    def test_direct(self):
        group = [direct((21,0,i)) for i in range(-1,8)]
        for phase,row in enumerate(merged((21,0))):
            j,p,c = zip(*(r[phase] for r in group))
            self.assertEqual((row[0],row[5],row[10]),(max(j),max(p),sum(c)))

    def test_errors(self):
        for i in (-2,8,True,1.5):
            with self.assertRaises(ValueError):
                finish(0,1,(),MASKS,2,pause=i)
            with self.assertRaises(ValueError):
                windows(0,MASKS,depth=2,delays=delays(0),pause=i)
        for arg in [('bad',0,'joint'),('safe',55,'joint'),('old',False,'peer'),('safe',2,'bad')]:
            with self.assertRaises(ValueError):
                worst(self.data,*arg)
        for suffix in ('','-2','8'):
            line = '1 2 3 4 5 6 7 8 2 1 101 1010 1 21 65555555 '+suffix
            self.assertEqual(subprocess.run([BINARY.parent/'recovery-grid','--stall'],
                             input=line,text=True,capture_output=True).returncode,2)
