"""Hardware-style read response state before each edge, including reset."""
from copy import deepcopy
from itertools import product
import unittest

from examples.read_state import CASES, audit, inputs
from examples.reload_wait import MASKS
from verify.reload_wait import interrupted


class ReadState(unittest.TestCase):
    def test_reset_priority(self):
        before,at,after = [audit(*inputs((t,),(7,3))) for t in (20,21,22)]
        for j,r in (before,at):
            self.assertEqual(r['reads'][0][-1],1)
            self.assertEqual(j['read_state'][23],[23,0,-1,0,0])
        self.assertEqual(at[1]['reads'][0],[1,14,22,0,1])
        self.assertEqual(after[1]['reads'][0],[1,14,21,0,0])
        self.assertEqual(after[0]['read_state'][22],[22,0,1,72,0])
        self.assertEqual(at[1]['timeline'].count('D'),6)
        self.assertEqual(after[1]['timeline'].count('D'),7)
        self.assertEqual(at[0]['c'],after[0]['c'])
        issue,result = audit(*inputs((14,),(7,3)))
        self.assertEqual(issue['stale'],0)
        self.assertEqual(len(result['reads']),1)

    def test_three_outstanding(self):
        j,r = audit(*inputs(*CASES['nested']))
        self.assertEqual((r['slots'],r['union'],r['peak']),(99,64,3))
        self.assertEqual([r['timeline'].count(c) for c in 'XDSJZ'],[2,0,32,5,25])
        self.assertEqual([e[1] for e in j['returns'] if e[2]=='R'],[5,3,1])
        for t in (52,61,79):
            self.assertEqual(j['read_state'][t],[t,0,5,-18,0])

    def test_reserved_vs_free(self):
        args,opts = inputs(*CASES['reserved'])
        j,r = audit(args,opts)
        self.assertEqual(r['bookings'],[[18,1]])
        self.assertEqual(r['reads'][0][2],19)
        self.assertEqual(audit(*inputs(*CASES['priority']))[1]['reads'][0][2],18)
        with self.assertRaisesRegex(ValueError,'descriptor grant at 18'):
            interrupted(j,*opts['posted'][2:])

    def test_faults(self):
        args,opts = inputs(*CASES['busy'])
        j,r = audit(args,opts)
        self.assertEqual(j['read_state'][33],[33,1,-1,0,0])
        for key,t,index,value,reason in (
                ('read_state',33,1,0,'register mismatch at edge 33'),
                ('read_state',33,2,1,'register mismatch at edge 33'),
                ('read_state',33,4,False,'register mismatch at edge 33'),
                ('events',31,5,1,'lost wait at 31'),
                ('returns',1,0,28,'wrong lane owner at 27')):
            bad = deepcopy(j)
            bad[key][t][index] = value
            with self.assertRaisesRegex(ValueError,reason):
                interrupted(bad,*opts['posted'][2:],1)
        j['read_state'].pop()
        with self.assertRaisesRegex(ValueError,'missing register sample'):
            interrupted(j,*opts['posted'][2:],1)

    def test_both_lanes_and_consecutive_resets(self):
        args,opts = inputs((15,16),(20,8,3))
        _,_,jobs,_ = opts['replace']
        for a,b in jobs:
            b[0].append(4)
            b[1].append(7)
        j,r = audit((*args[:3],27),opts)
        self.assertEqual(j['c'],[2,-27])
        self.assertEqual(r['timeline'][15:17],'XX')
        self.assertEqual(j['read_state'][-1][3:],[-18,8])

    def test_phases_and_shared_lane(self):
        for mask,burst,delay in product(MASKS,(None,1,2),(1,12,64)):
            base,_ = audit(*inputs((),(delay,),mask,burst))
            t = next(i for i,e in enumerate(base['events']) if e[0]=='R')
            j,r = audit(*inputs((t+1,),(delay,4),mask,burst))
            self.assertEqual(r['reads'][0][3:],[0,1])
            clocks = [set(range(a+1,b+1)) for _,a,b,_,_ in r['reads']]
            self.assertEqual(len(set.union(*clocks)),r['union'])
            self.assertEqual(sum(map(len,clocks)),r['slots'])
            self.assertEqual(r['timeline'].count('D'),0)
