"""External acceptance, internal word writes and a held beat crossing into stores."""
from copy import deepcopy
import random
import unittest

import test_banking
from test_model import encode, invoke, operands
from verify import recycle


class FragmentTests(unittest.TestCase):
    def setUp(self):
        self.compare = test_banking.BankingTests().compare

    def test_all_word_and_bus_widths(self):
        rng = random.Random(37)
        seen = set()
        for f in range(1,17):
            for width in range(1,f+1):
                d = rng.randint(2,6)
                job = operands(d+1, rng.randint(2,10), d+2, rng)
                args = [d,f,rng.randrange(f),rng.randrange(f),width,rng.randint(1,f),
                        rng.randrange(20),rng.choice(['fixed','idle','defer','first']),
                        '00101','0101',rng.randrange(2)]
                for align in (False,True):
                    with self.subTest(banks=f,width=width,aligned=align):
                        result = self.compare(job,*args,True,align)
                        self.assertEqual(result['split']['aligned'],align)
                        if align:
                            self.assertEqual(result['split']['beats'],0)
                        seen.update(e['phase'] for e in result['trace'] if 'fragment' in e)
        self.assertTrue({'mac','fragment','store'} <= seen)

    def test_calendar_reversal(self):
        job = operands(8,16,1,random.Random(37))
        for mask,pair in [('11110000',(112,98)),('01010101',(90,102)),('1',(73,66))]:
            for align,cycles in enumerate(pair):
                run = self.compare(job,8,8,0,0,5,3,0,'idle',mask,'1',0,True,bool(align))
                self.assertEqual(run['stats']['cycles'],cycles)
                self.assertEqual(run['split']['peak'],0 if align else 4)
                self.assertEqual(run['split']['loads'],0 if align else 13)
                self.assertEqual(run['stats']['read_bytes'],144)
                self.assertEqual(run['stats']['write_bytes'],32)
                self.assertEqual(run['banking']['waits'],0)

    def test_drain_and_corrupted_tail(self):
        job = operands(3,4,4,random.Random(37))
        run = self.compare(job,3,3,0,0,2,2,0,'idle','00101','0101',0,True)
        hold,fire,store = run['trace'][43:46]
        self.assertEqual([x['phase'] for x in (hold,fire,store)],['mac','drain','store'])
        self.assertEqual([x['ready'] for x in (hold,fire,store)],[False,True,True])
        self.assertEqual(hold['data'],fire['data'])
        self.assertEqual(store['fragment'],dict(panel='B',target=1,offset=3,data=hold['data'][2:]))
        for key,value in [('panel','A'),('target',0),('offset',2),('data','00')]:
            bad = deepcopy(run)
            bad['trace'][45]['fragment'][key] = value
            with self.assertRaisesRegex(ValueError,'corrupt fragment'):
                recycle.check(bad)
        for mode in ['drop','repeat','copy','capacity']:
            bad = deepcopy(run)
            if mode=='drop':
                del bad['trace'][45]['fragment']
            elif mode=='repeat':
                bad['trace'][46]['fragment'] = store['fragment']
            elif mode=='copy':
                bad['trace'][45]['copy'] = dict(offset=0,data='ff')
            else:
                bad['split']['capacity'] = 0
            with self.assertRaisesRegex(ValueError,'fragment'):
                recycle.check(bad)

    def test_copy_boundaries_and_held_store(self):
        job = operands(24,9,24,random.Random(37))
        run = self.compare(job,8,8,1,0,5,3,20,'idle','00101','0001',0,True)
        self.assertTrue(any('fragment' in e and e['phase']=='store' and not e['ready']
                            for e in run['trace']))
        self.assertTrue(any('copy' in e for e in run['trace']))
        for e in run['trace']:
            if 'copy' in e:
                x = e['copy']
                self.assertLessEqual(x['offset']%8+len(x['data'])//2,8)

    def test_aligned_compatibility(self):
        job = operands(6,7,9,random.Random(37))
        args = [4,8,3,1,4,2,8,'first','101','001',1]
        baseline = self.compare(job,*args)
        for align in (False,True):
            actual = self.compare(job,*args,True,align)
            self.assertEqual(actual.pop('split')['capacity'],0)
            self.assertEqual(actual,baseline)

    def test_invalid(self):
        for args in ['--align-reads 1','--split-words 1','--split-words 1 --banks 4',
                     '--split-words 1 --banks 4 --copy-width 5 --bandwidth 2',
                     '--split-words 1 --banks 4 --copy-width 2 --bandwidth 5',
                     '--split-words 2','--align-reads 2']:
            result = invoke(encode([[1]],[[1]]),'--resume','1','--order','snake',*args.split())
            self.assertNotEqual(result.returncode,0)
            self.assertFalse(result.stdout)
