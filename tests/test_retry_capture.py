"""Independent bounds and counterexamples for the paired retry sampler."""
import itertools
import random
import subprocess
import unittest

from examples.retry_capture_scan import (BINARY, FULL, PAGE, SPARSE, compare,
                                         sample, saved_groups)
from retry_capture import diagnose, index, minimum, responses, selection, target


def replay(delay, phase):
    lat = [24]*64
    lat[phase] = delay
    return compare('1',lat)


def first(pair):
    for number,row in enumerate(pair['rows'],1):
        if row[4] < row[2]:
            return number
    return 0


class RetryCapture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['make','build/flight','build/retry-sample'],
                       stdout=subprocess.PIPE,check=True)

    def test_commit_relative_collision(self):
        # The old pilot subtracted each run's commit before comparing.
        x,y = replay(60,0),replay(60,51)
        def relative(pair):
            a,b = pair['commit']
            return [(a-row[2],b-row[4]) for row in pair['rows']]
        self.assertEqual(relative(x),relative(y))
        self.assertEqual((first(x),first(y)),(0,1))

    def test_five_bit_collision(self):
        a,b = replay(56,35),replay(56,59)
        self.assertEqual([first(a),first(b)],[3,4])
        catalog = {0:responses(a),1:responses(b)}
        x,y = sample([(56,35),(56,59)],FULL,5)
        self.assertEqual(x,y)
        self.assertIsNone(minimum(catalog,5))
        self.assertEqual(diagnose(index(catalog,FULL,5),x)['candidates'],[3,4])
        self.assertEqual(len(set(sample([(56,35),(56,59)],SPARSE,6))),2)

    def test_disjoint_witnesses(self):
        # Compare full clocks directly, without using the search's masks.
        used = set()
        for lhs,rhs,expected in [
                ((26,11),(26,51),{1}), ((25,11),(26,11),{2,3,4}),
                ((28,33),(28,57),{5,10}), ((27,17),(27,41),{7}),
                ((33,27),(47,13),{14,15})]:
            a,b = replay(*lhs),replay(*rhs)
            self.assertNotEqual(first(a),first(b))
            changed = {i for i,(x,y) in enumerate(zip(a['rows'],b['rows']),1)
                       if (x[2],x[4]) != (y[2],y[4])}
            self.assertEqual(changed,expected)
            self.assertTrue(used.isdisjoint(changed))
            self.assertTrue(changed.intersection(SPARSE))
            used.update(changed)

    def test_saved_word_and_boundaries(self):
        groups = saved_groups(PAGE.read_text(encoding='utf-8'))
        self.assertEqual(len(groups),540)
        keys = [(25,0),(64,63),(60,17),(56,35),(56,59)]
        for key,bits in zip(keys,sample(keys,SPARSE,6)):
            self.assertEqual(len(bits),60)
            self.assertEqual(diagnose(groups,bits)['candidates'],[first(replay(*key))])
        self.assertEqual(diagnose(groups,'0'*60)['state'],'unknown')
        for word in ('0'*59,'0'*61,'0'*59+'x'):
            with self.assertRaises(ValueError):
                diagnose(groups,word)

    def test_invalid_packets(self):
        for line in ('24 0 6 1','65 0 6 1','60 -1 6 1','60 64 6 1','60 0 0 1',
                     '60 0 11 1','60 0 6 0','60 0 6 32768','60 0 6','60 0 6 1 extra'):
            r = subprocess.run([BINARY],input=line+'\n',text=True,capture_output=True)
            self.assertEqual((r.returncode,r.stdout),(2,''))
        for positions in ([],[True],[1,1],[3,2],[0],[16]):
            with self.assertRaises(ValueError):
                selection(positions)
        for rows in ([],[[0,0,1,0,1]]*15):
            with self.assertRaises(ValueError):
                responses(dict(rows=rows))

    def test_search_against_direct_grouping(self):
        rng = random.Random(244)
        for _ in range(32):
            bank = {k:tuple((8*i+rng.randrange(5),8*i+rng.randrange(5))
                            for i in FULL[:5])+tuple((8*i,8*i) for i in FULL[5:])
                    for k in range(12)}
            width = rng.randint(1,3)
            for contiguous in (False,True):
                expected = None
                for n in range(6):
                    for ids in itertools.combinations(range(5),n):
                        if contiguous and ids and ids[-1]-ids[0]+1!=n:
                            continue
                        groups = {}
                        for times in bank.values():
                            key = tuple(t%(2**width) for j in ids for t in times[j])
                            groups.setdefault(key,set()).add(target(times))
                        if all(len(labels)==1 for labels in groups.values()):
                            expected = tuple(i+1 for i in ids)
                            break
                    if expected is not None:
                        break
                self.assertEqual(minimum(bank,width,contiguous),expected)
