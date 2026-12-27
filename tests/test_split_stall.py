"""Check the transfer budget, delayed offers and admission tables."""
from itertools import product
import subprocess
import unittest

from examples.split_stall import (STARTS, baseline, holds, load, patterns, placement,
                                  policy, single, verify, witness)
from examples.sink_stall import BINARY, MASKS, delays, finish, windows


class SplitStall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = baseline()
        cls.data = load()

    def test_budget(self):
        decoded = []
        for code in range(-1,24*17):
            try:
                decoded.append(holds(code))
            except ValueError:
                continue
        self.assertCountEqual(decoded,list(patterns()))
        self.assertEqual(len(set(decoded)),109)
        self.assertEqual(holds(289),(1,1,(3,2)))
        for code in (-2,True,24,408,24*10+8):
            with self.assertRaises(ValueError):
                holds(code)

    def test_queued_second_offer(self):
        # Return 2 at edge 32 coincides with acceptance of word 1.
        # The second hold must therefore act at 33, one clock after return.
        for output in (False,True):
            run = verify(self.src,24,3,(29,84),4,0,2,output,(1,1))
            self.assertEqual(run['returns'][:2],[30,32])
            self.assertEqual(run['held'],[30,31,33])
            self.assertEqual(run['accepted'][:2],[32,34])
            self.assertEqual(run['grants'][2],32 if output else 33)

    def test_placements(self):
        for output,group in enumerate(self.data['cases']):
            self.assertEqual(len(group),64)
            for one,two in product(range(8),repeat=2):
                r = placement(self.src,one,two,bool(output))
                self.assertEqual(group[8*one+two],{k:r[k] for k in group[8*one+two]})
                self.assertEqual(r['joint'],149 if not output and (one,two)==(1,3) else 144)
                # Recover the pause length per word from observable events.
                prev = -1
                for k,(returned,taken) in enumerate(zip(r['returns'],r['accepted'],strict=True)):
                    self.assertEqual(taken-max(returned,prev+1),int(k==one)+2*int(k==two))
                    prev = taken
        a,b = [placement(self.src,1,i,False) for i in (1,3)]
        self.assertEqual([a['grants'][5],b['grants'][5]],[68,69])
        self.assertEqual([a['collisions'][1][0],b['collisions'][1][0]],[[76,'trace'],[76,'peer']])
        self.assertEqual([a['deliveries'][3],b['deliveries'][3]],[78,83])

    def test_latency_and_reset_controls(self):
        # Vary every read delay and delete either or both original resets.
        # Keep phase and start fixed. Only replies 2 and 4 are targeted.
        misses = []
        for edges,mask in product([(),(29,),(84,),(29,84)],range(256)):
            a = verify(self.src,48,3,edges,mask,1,3)
            b = verify(self.src,48,3,edges,mask,1,1,False,(3,2))
            self.assertLessEqual(a['joint'],148)
            late = len(edges)==2 and b['delays'][3:6]==[6,5,6]
            self.assertEqual(b['joint']>148,late,(edges,mask))
            if late:
                misses.append(mask)
                self.assertEqual((a['joint'],b['joint']),(144,149))
        self.assertEqual(len(misses),32)
        self.assertEqual([m for m in misses if m.bit_count()<=2],[40])

    def test_limits(self):
        for output,(old,new) in enumerate(zip(single.load()['tables'],self.data['tables'],strict=True)):
            self.assertEqual([r[0] for r in new],STARTS)
            worse = [[a[0] for a,b in zip(old,new) if a[i][0]<b[i][0]] for i in (1,2)]
            self.assertEqual(worse[0],[] if output else [48,56,68])
            self.assertEqual(len(worse[1]),0 if output else 21)
            self.assertEqual(single.bounds(new),single.bounds(old))
            for limit,bound in enumerate(single.bounds(new),145):
                best = [min((p[0]-t for s,j,p,_ in new if s>=t and j[0]<=limit),default=999)
                        for t in range(55)]
                self.assertEqual(bound,max(best) if max(best)<=65 else None)
                if bound is not None:
                    self.assertEqual([r[0] for r in policy(old,limit)],[r[0] for r in policy(new,limit)])
            for start,j,p,_ in new:
                for entry,key in [(j,'joint'),(p,'peer')]:
                    self.assertEqual(witness(self.src,start,entry,bool(output))[key],entry[0])

    def test_errors(self):
        for second in [(0,1),(1,2),(1,0),(8,1),(True,1),[1,1],()]:
            for f in (lambda: finish(0,0,(),MASKS,2,pause=0,duration=2,second=second),
                      lambda: windows(0,MASKS,depth=2,delays=delays(0),pause=0,duration=2,second=second)):
                with self.assertRaises(ValueError):
                    f()
        for suffix in ('0 2 0 0 1','1 2 1 2 2','-1 1 0 2 1','1 1 1 2'):
            line = '1 2 3 4 5 6 7 8 2 1 101 1010 0 24 55555555 '+suffix
            self.assertEqual(subprocess.run([BINARY.parent/'recovery-grid','--split'],
                             input=line,text=True,capture_output=True).returncode,2)
