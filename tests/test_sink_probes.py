"""Cross-check wire selection against all subsets, including no probes."""
import json
from pathlib import Path
import unittest

from verify.sink_probes import ALL, differences, minimum, sample

DATA = Path(__file__).resolve().parents[1]/'examples'/'sink_probes-data.js'


class SinkTest(unittest.TestCase):
    def test_encoding(self):
        self.assertEqual(sample([-1,0,0,0]),0)
        self.assertEqual(sample([3,255,1,1]),ALL)
        self.assertEqual(sample([0,0,0,0]),2048)
        self.assertEqual(len({sample([i,v,last,fire]) for i in range(4)
                              for v in range(256) for last in range(2) for fire in range(2)}),4096)
        for invalid in ([-1,1,0,0],[4,1,1,1],[0,256,0,0],[0,0,0,True],[1,2,3],None):
            with self.assertRaises(ValueError):
                sample(invalid)
        with self.assertRaises(ValueError):
            differences([[1,0,0,1]],[])
        a = [[2,132,0,0],[2,132,0,1]]
        self.assertEqual(differences(a,[[2,33,0,0],a[1]]),[(0,165)])

    def test_solver(self):
        self.assertEqual(minimum([]),[0])
        self.assertEqual(set(minimum([3,3,12])),{5,6,9,10})
        self.assertEqual(minimum([1<<i for i in range(13)]),[ALL])
        for bad in (0,8192,-1,True,3.0):
            with self.assertRaises(ValueError):
                minimum([bad])

    def test_all_subsets(self):
        data = json.loads(DATA.read_text().removeprefix('const sinkProbes = ').removesuffix(';\n'))
        sets = {}
        for name,group in data['runs'].items():
            sets[name] = []
            for key,rows in group.items():
                self.assertEqual([r['reset'] for r in rows],list(range(92)))
                changed = [r for r in rows if r['mask']]
                self.assertEqual(len(changed),32)
                self.assertEqual(sum(r['accepted'] for r in changed),24 if key=='mux' else 32)
                self.assertEqual(sum(r['port'] is not None for r in rows),
                                 {'mux':0,'restart':11,'carry':24}[key])
                for r in rows:
                    mask = 0
                    for t,a,b in r['rows']:
                        mask |= a^b
                    self.assertEqual(mask,r['mask'])
                    if mask and r['port'] is None:
                        sets[name].append(mask)
        sets['both'] = sets['base']+sets['other']
        self.assertEqual([r['mask'] for r in data['extra']],[2**i for i in range(8)])
        sets['extended'] = sets['both']+[r['mask'] for r in data['extra']]
        for key,rows in sets.items():
            covers = [n for n in range(8192) if all(n&x for x in rows)]
            size = min(n.bit_count() for n in covers)
            best = {n for n in covers if n.bit_count()==size}
            self.assertEqual(best,set(data['plans'][key]))
            self.assertEqual(best,set(minimum(rows)))
        self.assertEqual(set(data['plans']['both']),{166,178,226,228})
        self.assertEqual(data['plans']['extended'],[255])
