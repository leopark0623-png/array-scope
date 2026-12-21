"""One response register, independent ready clocks and retirement before slot reuse."""
from copy import deepcopy
import random
import unittest

import test_banking
from test_copy import fixture
from test_model import encode, invoke, operands
from verify import recycle, residency


class ResponseTests(unittest.TestCase):
    def setUp(self):
        self.compare = test_banking.BankingTests().compare

    def test_refill_and_throttling(self):
        job = fixture('scale-24x9x24')
        args = [8,8,1,0,5,3,20,'idle','1','1',0,True,False]
        for mask,serial,elastic in [('1',935,800),('01',935,935),('11110000',1190,935)]:
            for mode,cycles in [('serial',serial),('elastic',elastic)]:
                run = self.compare(job,*args,mode,mask)
                self.assertEqual(run['stats']['cycles'],cycles)
                response = run['responses']
                self.assertEqual(response['packets'],144)
                self.assertEqual(response['overlap'],135 if mode=='elastic' else 0)
                self.assertEqual(response['bytes'],16)
                self.assertEqual(cycles,791+144-response['overlap']+response['blocked'])

    def test_final_response_owns_slot(self):
        job = operands(3,4,4,random.Random(38))
        run = self.compare(job,3,3,0,0,2,2,0,'idle','1','1',0,True,False,'elastic','001')
        trace = run['trace']
        self.assertEqual(trace[47]['phase'],'mac')
        self.assertEqual([g[0] for g in trace[47]['grants']],[2,5])
        for t in (48,49,50):
            self.assertEqual(trace[t]['response'],dict(issued=47,ready=t==50,lanes=[[2,8],[5,-54]]))
            self.assertFalse(trace[t]['valid'])
            self.assertEqual(trace[t]['phase'],'mac' if t==50 else 'stall')
        self.assertEqual((trace[51]['panel'],trace[51]['offset'],trace[51]['fill']),('B',0,2))
        for fault in ('drop','data','early','tag','overwrite','repeat'):
            bad = deepcopy(run)
            events = bad['trace']
            if fault=='drop':
                del events[48]['response']
            elif fault=='data':
                events[49]['response']['lanes'][1][1] ^= 1
            elif fault=='early':
                events[48]['response']['ready'] = True
            elif fault=='tag':
                events[50]['response']['issued'] += 1
            elif fault=='overwrite':
                events[49]['grants'] = events[47]['grants']
            else:
                events[51]['response'] = events[50]['response']
            with self.subTest(fault=fault):
                with self.assertRaises(ValueError):
                    recycle.check(bad)
                with self.assertRaises(ValueError):
                    residency.check(bad,[job])

    def test_seeded_schedules(self):
        rng = random.Random(3838)
        seen = set()
        for i in range(96):
            d,f = 1+i%8,1+rng.randrange(16)
            job = operands(rng.randint(1,12),rng.randint(1,11),rng.randint(1,12),rng)
            args = [d,f,rng.randrange(f),rng.randrange(f),rng.randint(1,f),rng.randint(1,f),
                    rng.randint(0,20),rng.choice(['first','defer','fixed','idle']),
                    '00101','0101',rng.randrange(2),True,rng.choice([True,False])]
            mask = rng.choice(['1001','0001','1','01101'])
            for mode in ('serial','elastic'):
                with self.subTest(i=i,mode=mode):
                    run = self.compare(job,*args,mode,mask)
                    for e in run['trace']:
                        if 'response' in e and not e['response']['ready']:
                            self.assertNotIn('grants',e)
                            self.assertEqual(e['phase'],'stall')
                            if e['valid']:
                                seen.add('accept' if e['ready'] else 'block')
                            seen.update(e.keys() & {'copy'})
        self.assertEqual(seen,{'accept','block','copy'})

    def test_fragment_during_response_hold(self):
        # A narrow right tile releases B while A still has pending lanes.
        job = operands(12,6,7,random.Random(38))
        run = self.compare(job,6,4,0,0,3,2,0,'idle','1','1',0,True,False,'elastic','001')
        row = run['trace'][229]
        self.assertEqual(row['fragment'],dict(panel='B',target=3,offset=8,data='6c'))
        self.assertEqual(row['response'],dict(issued=227,ready=False,lanes=[[5,-46]]))
        self.assertFalse(row['valid'])
        self.assertNotIn('grants',row)

    def test_refill_misses_early_read(self):
        job = operands(3,2,9,random.Random(38))
        for mode,cycles,early in [('serial',223,6),('elastic',226,4)]:
            run = self.compare(job,5,6,0,0,2,4,7,'first','10000','100',0,True,False,mode,'1')
            self.assertEqual((run['stats']['cycles'],run['stats']['prefetched']),(cycles,early))
            self.assertEqual(run['responses']['packets'],11)
            self.assertEqual(run['responses']['blocked'],0)
            reads = [e['cycle'] for e in run['trace'] if e['panel']=='B' and e['ready']
                     and e['target']==1 and e['offset']==4]
            self.assertEqual(reads,[50 if mode=='serial' else 140])

    def test_minimal_long_hold_and_extremes(self):
        for mode in ('serial','elastic'):
            run = self.compare(([[-128]],[[127]]),1,1,0,0,response=mode,response_ready='000'+'1'+'0'*60)
            self.assertEqual(run['c'],[[-16256]])
            self.assertEqual(run['responses']['packets'],1)
            self.assertEqual(run['responses']['overlap'],0)
            run = self.compare(([[-128]],[[127]]),1,1,0,0,response=mode,response_ready='001'+'0'*61)
            self.assertEqual(run['responses']['blocked'],63)
            self.assertEqual(run['trace'][66]['phase'],'mac')

    def test_fixed_slot_and_bad_capture(self):
        job = operands(16,3,17,random.Random(1))
        run = self.compare(job,16,4,3,1,2,4,4,'fixed','01','110',1,False,False,'elastic','01')
        self.assertEqual(run['responses']['bytes'],8)
        for key,value in [('mode','unknown'),('mask','0'),('mask','1a'),('mask','1'*65)]:
            bad = deepcopy(run)
            bad['responses'][key] = value
            with self.assertRaises(ValueError):
                recycle.check(bad)
            with self.assertRaises(ValueError):
                residency.check(bad,[job])

    def test_reject_invalid_channel(self):
        for tail in ['--response serial','--response-ready 1','--response bypass',
                     '--banks 8 --copy-width 1 --response elastic --response-ready 000',
                     '--banks 8 --copy-width 1 --response serial --response-ready 1x',
                     '--banks 8 --copy-width 1 --response elastic --response-ready '+'1'*65]:
            result = invoke(encode([[1]],[[1]]),'--resume','1','--order','snake',*tail.split())
            self.assertNotEqual(result.returncode,0)
            self.assertFalse(result.stdout)
