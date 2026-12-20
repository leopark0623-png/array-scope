"""Adversarial packed reads and route remapping for multi-PE reduction."""
from dataclasses import replace
import json
import random
import unittest

from test_model import EXE, encode, invoke, operands
from verify.lineage import WrongRead, locate
from verify.shrink import Case, execute, signature


def matrices(m,k,n,rng):
    return tuple(tuple(map(tuple,x)) for x in operands(m,k,n,rng))


class PackedTests(unittest.TestCase):
    def test_random_crops(self):
        rng = random.Random(2221)
        for _ in range(48):
            size = rng.randint(1,4)
            m,n = (rng.randint(1,3*size) for _ in range(2))
            k = rng.randint(1,8)
            route = list(range(((m+size-1)//size)*((n+size-1)//size)))
            rng.shuffle(route)
            a,b = matrices(m,k,n,rng)
            case = Case(a,b,tuple(route),(),(),size,rng.randint(1,16),rng.randint(2,6),
                        rng.randint(0,16),rng.randrange(2))
            r,w = case.counts()
            case = replace(case,reads=(1,)*r,writes=(2,)*w)
            cuts = list(case.cuts())
            for cut in cuts:
                cut.validate()
                rows,terms,cols = cut.labels()
                self.assertEqual(cut.a,tuple(tuple(a[i][q] for q in terms) for i in rows))
                self.assertEqual(cut.b,tuple(tuple(b[q][j] for j in cols) for q in terms))
                self.assertLess(sum(cut.shape),sum(case.shape))
            for item in [case]+rng.sample(cuts,min(2,len(cuts))):
                result = execute(EXE,item)
                self.assertIsNone(result['first'])
                self.assertTrue(result['output_matches'])

    def test_duplicate_values_cannot_substitute_coordinates_or_lanes(self):
        a = ((1,1),(1,1))
        f = dict(row=1,col=0,fields=['east'],sources={
            'A':dict(byte=1,observed=0,coord=[1,0],lane=2,hit=True,early=True),
            'B':dict(byte=1,observed=1,coord=[0,0],lane=0,hit=False,early=False)})
        result = dict(first=f,output_matches=False)
        case = Case(a,a,(0,),(),(),size=2,bandwidth=3)
        want = signature(result,case)
        shifted = replace(case,axes=((0,3),(0,1),(0,1)))
        self.assertNotEqual(signature(result,shifted),want)
        f['sources']['A']['lane'] = 1
        self.assertNotEqual(signature(result,case),want)
        f['sources']['A']['lane'] = 2
        f['row'] = 0
        self.assertNotEqual(signature(result,case),want)

    def test_abort_and_replace_packed_word(self):
        jobs = [([[6,5,4],[3,2,1]],[[1],[2],[3]]),
                ([[-128,127],[44,55],[3,9]],[[0,3],[2,4]])]
        proc = invoke(''.join(encode(*job) for job in jobs),'--resume','1','--trace','1',
                      '--inspect','1','--size','2','--bandwidth','3','--replace','1',
                      '--reset-at','1','--read-ready','001')
        self.assertEqual(proc.returncode,0,proc.stderr)
        run = json.loads(proc.stdout)
        events = run['trace']
        self.assertFalse(events[0]['ready'])
        self.assertEqual(events[0]['data'],'060504')
        self.assertEqual(events[1]['phase'],'reset')
        self.assertEqual(events[2]['data'],'807f2c')
        self.assertIsNone(locate(run,jobs))
        events[2]['data'] = '807f04'
        with self.assertRaises(WrongRead) as caught:
            locate(run,jobs)
        item = caught.exception.source
        self.assertEqual((item['generation'],item['lane'],item['accepted']),(1,2,2))
        self.assertEqual((item['coord'],item['expected'],item['byte']),([1,0],44,4))

    def test_bad_configuration(self):
        case = Case(((1,),),((1,),),(0,),(0,0),(0,),size=4,bandwidth=16)
        case.validate()
        for delta in [dict(size=5),dict(size=0),dict(bandwidth=17),dict(bandwidth=0),
                      dict(axes=((0,),(1,),(-1,))),dict(axes=((0,),)),dict(cache=1)]:
            with self.assertRaises(ValueError):
                replace(case,**delta).validate()
