import unittest

from examples.reset_train import checked
from examples.return_lane import CASE
from examples.spill_banks import POLICIES, audit, case, measure
from verify.split_k import run


class SpillBankTests(unittest.TestCase):
    def test_single_reset(self):
        a,b = [measure(p,18) for p in POLICIES]
        self.assertEqual((a['recovery'],b['recovery']),(26,18))
        self.assertEqual((a['stalls'],b['stalls']),(10,0))
        self.assertEqual(b['transfers'],[[7,25,0,'W',0,10],
                                         [16,17,1,'W',256,-16256],
                                         [20,21,1,'R',256,-16256]])
        self.assertEqual(b['commit'],26)  # publication still waits for the old store

    def test_wrap_and_same_edge(self):
        b = measure('alternate',12,9)
        self.assertEqual(b['transfers'][1],[20,21,2,'W',0,-16256])
        self.assertEqual(b['transfers'][2],[24,25,2,'R',0,-16256])
        # A store due on X cannot return until X ends.
        self.assertEqual(measure('alternate',1,9)['transfers'][0][1],10)
        self.assertEqual(measure('alternate',10,9)['transfers'][1][0],18)

    def test_reversal(self):
        a,b = [measure(p,64,17) for p in POLICIES]
        self.assertEqual((a['commit'],b['commit']),(80,143))
        self.assertEqual(b['transfers'][-1],[76,140,2,'R',0,-16256])
        self.assertEqual(b['transfers'][1],[16,18,1,'W',256,77])
        self.assertEqual(measure('alternate',64,17,True)['commit'],
                         measure('address',64,17,True)['commit'])

    def test_full_external_range_and_no_trace(self):
        args = ([[127,-128]]*16, [[127]*16,[-128]*16],1,48)
        opts = dict(posted=('alternate',2,(3,1),'01'),reset=(0,))
        j = checked(args,**opts)
        self.assertEqual(j['c'],[32513]*256)
        self.assertEqual({e[2] for e in j['events'] if e[0]=='W'},set(range(256,512,2)))
        self.assertEqual(checked(args,trace=False,**opts),dict(j,events=[],returns=[]))

    def test_shared_lane_and_wrap(self):
        opts = dict(refill='dual',queue=(5,(1,),'0001'),
                    posted=('alternate',10,(11,),'0001'),lane='rr')
        for edges in [(37,39,43,44,45,47),(37,),tuple(range(256))]:
            j = checked(CASE,reset=edges,**opts)
            self.assertEqual(j['c'],[-55504,3052,-44434,2314,-12372,552])

    def test_no_slots_to_overlap(self):
        results = []
        for policy in POLICIES:
            args,opts = case(policy,32)
            opts['posted'] = (policy,1,(32,1,1),'1')
            j = checked((*args[:3],10,args[4]),**opts)
            results.append(j['commit'])
        self.assertEqual(*results)

    def test_detect_bad_bank_and_data(self):
        args,opts = case('alternate',18)
        j = run(*args,**opts)
        j['events'][16][2] = 0
        with self.assertRaisesRegex(ValueError,'wrong spill bank'):
            audit(j,opts)
        j['events'][16][2] = 256
        j['returns'][1][5] = 10
        with self.assertRaisesRegex(ValueError,'wrong first product'):
            audit(j,opts)

    def test_invalid(self):
        for bad in [('other',1),('address',0),('alternate',65),('alternate',2,8),
                    ('alternate',2,25),('address',True)]:
            with self.assertRaises(ValueError):
                case(*bad)
