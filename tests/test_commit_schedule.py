"""Use actual clock scans and subset enumeration as independent references."""
from collections import Counter
from itertools import combinations
from random import Random
import unittest

from commit_demo import compare, generate, check_page
from commit_schedule import fit, optimize, project, spacing


def exhaustive(n,locks,arm,deadline):
    answers = []
    for bits in combinations(range(n),n//8):
        def first(start):
            return next(t for t in range(start,start+n) if t%n in bits)
        if any(first(a)!=b for a,b in locks):
            continue
        fire = first(arm)
        if fire<=deadline:
            worst = max(y-x for x,y in zip(bits,bits[1:]+(n+bits[0],)))
            answers.append((fire,worst))
    return min(answers,default=None)


class CommitTests(unittest.TestCase):
    def test_enumeration(self):
        locks = [(68,74),(269,274),(329,330),(68,74),(266,266)]
        rng = Random(301)
        for n in (8,16,24,32):
            cases = [(locks,323,330),([],10,15)]
            for _ in range(10):
                windows = [(a,a+rng.randrange(10)) for a in
                           (rng.randrange(150) for _ in range(rng.randrange(1,4)))]
                cases.append((windows,150,160))
            for fixed,arm,end in cases:
                ref = exhaustive(n,fixed,arm,end)
                got = optimize(n,fixed,arm,end)
                self.assertEqual(got and got[:2],ref)
                if got:
                    fire,worst,mask = got
                    self.assertEqual(mask.count('1'),n//8)
                    self.assertEqual(len(mask),n)
                    self.assertEqual(spacing(mask),worst)
                    for a,b in fixed+[(arm,fire)]:
                        self.assertEqual(next(k for k in range(a,a+n) if mask[k%n]=='1'),b)

    def test_long_plans(self):
        # For a fixed gap limit, jump as far as possible toward each
        # mandatory opening. This minimizes the number of slots required.
        locks = [(68,74),(269,274),(329,330),(266,266)]
        for n in range(32,65,8):
            fire,gap,mask = optimize(n,locks,323,330)
            self.assertEqual(fire,323)
            required = sorted({b%n for a,b in locks}|{323%n})
            banned = {t%n for a,b in locks for t in range(a,b)}
            self.assertEqual(len(mask),n)
            self.assertEqual(mask.count('1'),n//8)
            self.assertEqual(spacing(mask),gap)
            self.assertTrue(all(mask[k]=='1' for k in required))
            self.assertTrue(all(mask[k]=='0' for k in banned))
            count = 0
            cursor = required[0]
            for stop in required[1:]+[cursor+n]:
                while cursor < stop:
                    reach = min(stop,cursor+gap-1)
                    possible = [i for i in range(cursor+1,reach+1) if i%n not in banned]
                    if not possible:
                        count = n
                        break
                    cursor = max(possible)
                    count += 1
                if count > n//8:
                    break
            self.assertGreater(count,n//8)

    def test_boundaries(self):
        self.assertIsNone(fit(8,[(0,8)]))
        self.assertIsNone(fit(16,[(2,2),(18,19)]))
        self.assertIsNone(fit(8,[(0,0),(1,1)]))
        self.assertEqual(fit(8,[(7,14)]),'00000010')
        self.assertEqual(fit(64,[(63,63)]),'00000001'*8)
        self.assertEqual(project(3,264,'00100000'),(266,270,294,309,321,330))
        for n in (0,7,9,72,8.0):
            with self.assertRaises(ValueError):
                fit(n,[])
            with self.assertRaises(ValueError):
                optimize(n,[],0,7)
        for a,b in ((-1,0),(2,1),(0,False)):
            with self.assertRaises(ValueError):
                fit(8,[(a,b)])
            with self.assertRaises(ValueError):
                optimize(8,[],a,b)
        for gap,mask in ((33,'1'),(2,'0'),(4,'1'*65)):
            with self.assertRaises(ValueError):
                project(gap,35,mask)

    def test_prefix_guard(self):
        def stub(slot,ready):
            return dict(trace=[dict(panel='C',cycle=0,commit_slot=slot,ready=ready)],
                        reader=dict(owner=0),snapshots=[[0,0,[[1]]]])
        compare(stub(True,True),stub(False,True),True)
        with self.assertRaisesRegex(AssertionError,'prefix'):
            compare(stub(True,True),stub(False,False),True)

    def test_sweep(self):
        data = generate()
        check_page(data)
        self.assertEqual([(t,g) for t,g,_ in data['plan']],
                         [(330,8)]*3+[(323,k) for k in (9,9,11,12,9)])
        counts,transfer = Counter(),Counter()
        for a,b in data['sweep']:
            for row in (a,b):
                transfer[row['finish']-row['changed']] += 1
            self.assertEqual(a['first']-b['first'],a['last'][2]-b['last'][2])
            if a['grant']==b['grant']:
                counts['same byte']+=1
            elif a['pubs'][1]==b['pubs'][1]:
                counts['middle commit']+=1
            elif a['first']==b['first']:
                counts['input slot']+=1
            elif a['finish']==b['finish']:
                counts['last commit']+=1
            else:
                self.assertEqual(a['finish']-b['finish'],8)
                counts['earlier']+=1
        self.assertEqual(counts,{'same byte':1,'middle commit':1,'input slot':26,
                                 'last commit':1,'earlier':4})
        self.assertEqual(transfer,{0:43,7:3,-1:20})
        print('Reader shift',dict(counts),'Mask change',dict(transfer))
