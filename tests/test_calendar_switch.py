"""Cross-check a single mid-batch change, including true C++ job replays."""
from itertools import product
import subprocess
import unittest

from examples.calendar_switch import (ROOT, ambiguity, batch, controller, forward,
                                      observe, replay, stationary, sweep, table, timeline)


class Switch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = table(),stationary()
        cls.results = sweep(cls.c)

    def test_boundaries(self):
        self.assertEqual([r[:3] for r in self.results],
                         list(product(range(2),range(1,65),range(3))))
        for start,expected in enumerate([(1234,1248,1248),(546,454,454)]):
            self.assertEqual(tuple(r[4] for r in self.results if r[:2]==(start,64)),expected)
        for i,expected in enumerate([(1686,50556,5225881),(1686,40610,2807605),
                                     (1398,31775,0)]):
            v = [r for r in self.results if r[2]==i and r[1]<64]
            self.assertEqual((max(r[4] for r in v),sum(r[5] for r in v),
                              sum(r[6] for r in v)),expected)

    def test_direct_witnesses(self):
        for direction,cut,p,d,e,f,loss,first in [
                (1,1,1484,True,0,0,[1686,1686,1182],2),
                (1,2,2016,True,0,0,[1590,1590,1254],3),
                (0,48,1054,True,0,0,[750,1338,1338],49),
                (0,63,1730,True,0,0,[1228,1300,898],64),
                (1,63,668,False,-2,2,[266,432,264],None)]:
            result = replay(self.c,direction,cut,p,d,e,f,direct=True)
            self.assertEqual(result['losses'],loss)
            self.assertEqual(result['first_change'],first)
            if cut==48:
                self.assertEqual(result['changed_job'],(44956,924,45879))
                self.assertEqual(result['original_job'],(44956,892,45847))

    def test_identical_prefix(self):
        x,y = [replay(self.c,1,k,2016,True) for k in (2,64)]
        self.assertEqual(x['actual'],(932,924))
        self.assertEqual(x['actual'],y['actual'])
        self.assertEqual(x['plans'][:3],y['plans'][:3])
        self.assertEqual(ambiguity(self.c),(35990,57500,58178,(150,(3,29,52),132,150)))

    def test_uncompressed_offsets(self):
        # Check C++ weighted bin counting with all 25 offsets, including cut 1.
        for direction,cut in ((1,1),(0,48)):
            rows = batch(self.c,direction,cut)
            cases = []
            for p,d in product(range(2112),(False,True)):
                t = rows[0][p][3 if d else 1]
                u = rows[1][(p+t)%2112][1]
                cases.append((p,d,t,u))
            keys = sorted({(t+e,u+f) for _,_,t,u in cases for e,f in product(range(-2,3),repeat=2)})
            mapped = dict(zip(keys,controller(keys,compare=True)))
            count = [0,0]
            for p,d,t,u in cases:
                fixed = timeline(rows,p,d,(17,32,51))[-1][-1]
                cache = {}
                for e,f in product(range(-2,3),repeat=2):
                    for i,s in enumerate(mapped[t+e,u+f][1:]):
                        if s not in cache:
                            cache[s] = timeline(rows,p,d,s)[-1][-1]
                        count[i] += cache[s]>fixed
            self.assertEqual(count,[r[6] for r in self.results if r[:2]==(direction,cut) and r[2]<2])

    def test_invalid(self):
        for i,n in [(0,0),(1,65),(2,1),(True,3),(0,3.5)]:
            with self.assertRaises(ValueError):
                batch(self.c,i,n)
        rows = batch(self.c,1,1)
        with self.assertRaises(ValueError):
            forward(rows,2112,True)
        with self.assertRaises(ValueError):
            observe(rows,0,True,-3,0)
        for plan in [(0,1,2),(4,4,5),(1,2,64),(1,2.5,4)]:
            with self.assertRaises(ValueError):
                timeline(rows,0,True,plan)
        raw = ''.join(f'{r[1]} {r[3]}\n' for data in self.c for r in data)
        for bad in ('',raw+'1',raw[:80],'3 4\n'+raw,'65534 4\n'+raw):
            self.assertEqual(subprocess.run([ROOT/'build/calendar-switch'],input=bad,
                             text=True,capture_output=True).returncode,2)
