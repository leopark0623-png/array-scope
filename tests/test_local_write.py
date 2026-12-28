"""Compare the decoder with complete C++ capture collisions."""
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples import local_write as demo
from verify.local_write import LABEL, diagnose, expected, read


def group_key(group):
    return tuple(tuple(cell) for cell in group)


class LocalWriteTests(unittest.TestCase):
    def test_labels(self):
        # Reconstruct every set of concurrent products from all 64 coordinates.
        windows = defaultdict(list)
        for row in range(4):
            for col in range(4):
                for k in range(4):
                    windows[row+col+k].append(LABEL[4*row+col])
        self.assertEqual([len(windows[i]) for i in range(10)], [1,3,6,10,12,12,10,6,3,1])
        self.assertEqual(len(set(LABEL)),12)
        for codes in windows.values():
            self.assertEqual(len(set(codes)),len(codes))
            self.assertTrue(all(16<v<32 for v in codes))
            for x,y in combinations(codes,2):
                self.assertNotIn(x^y,[0,*codes])
        # Exhaust every possible choice of 12 nonzero four-bit values.
        for labels in combinations(range(1,16),12):
            self.assertTrue(any((x^y) in labels for x,y in combinations(labels,2)))

    def test_four_bit_bound(self):
        from examples.write_budget import plan
        labels,lower = plan()
        self.assertEqual(lower,[0,0,0,24,48,48,24,0,0,0])
        for s in range(10):
            cells = [i for i in range(16) if 0<=s-i//4-i%4<4]
            values = {labels[i] for i in cells}
            self.assertEqual(len(values),len(cells))
            self.assertNotIn(0,values)
            # Each collinear triple accounts for three pair-to-single collisions.
            self.assertEqual(3*sum(a^b^c==0 for a,b,c in combinations(values,3)),lower[s])

    def test_actual_candidate_sets(self):
        cases = list(demo.scenarios())
        for control in (demo.DEMO, '1'*10+'0','0010'*10,'0'*245+'1'*10+'0'):
            # Limit the long case to a smaller batch per process.
            groups = defaultdict(set)
            for i in range(0,len(cases),32):
                for r in demo.captures(control,cases[i:i+32]):
                    groups[tuple(r['trace'])].add(tuple(divmod(z,4) for z in r['cells']))
            histogram = Counter()
            for capture,candidates in groups.items():
                report = diagnose(control,capture)
                if () in candidates:
                    self.assertEqual(candidates,{()})
                    self.assertEqual(report['status'],'match')
                    continue
                self.assertEqual(set(map(group_key,report['candidates'])),candidates)
                histogram[report['status'],len(candidates)] += len(candidates)
            self.assertEqual(histogram,{('single',1):64,('pair',1):15,('pair',2):24,
                                        ('pair',3):75,('pair',4):84,('pair',5):60})

    def test_masked_products(self):
        cases = [x for x in demo.scenarios() if len(x[1])<=1]
        clean,*faults = demo.captures(demo.DEMO,cases,True)
        lost = [(r['step'],r['cells'][0]) for r in faults if r['trace']==clean['trace']]
        self.assertEqual(lost,[(3,0),(4,1),(5,2),(6,3)])

    def test_unsupported(self):
        # Three simultaneous delays can look exactly like one.
        collision = None
        for a,b,c,d in combinations(range(16),4):
            if (all(0<=4-z//4-z%4<4 for z in (a,b,c,d))
                    and LABEL[a]^LABEL[b]^LABEL[c]==LABEL[d]):
                collision = [(4,(a,b,c)),(4,(d,))]
                break
        self.assertIsNotNone(collision)
        triple,single = demo.captures(demo.DEMO,collision)
        self.assertEqual(triple['trace'],single['trace'])
        self.assertNotEqual(triple['low'],single['low'])
        self.assertEqual(diagnose(demo.DEMO,triple['trace'])['status'],'single')
        good = expected(demo.DEMO)
        for t in range(len(good)):
            for bit in range(5):
                bad = good.copy()
                bad[t] ^= 1<<bit
                self.assertNotEqual(diagnose(demo.DEMO,bad)['status'],'single')
        for ts in ([0],[5],[14],[3,4]):
            bad = good.copy()
            for t in ts:
                bad[t] ^= 17
            self.assertEqual(diagnose(demo.DEMO,bad)['status'],'unexplained')

    def test_errors(self):
        self.assertEqual(read('00000\r\n11111\r\n'),[0,31])
        for text in ('','0000','00000\n\n','0000X','0Z000','000001','0 000'):
            with self.assertRaises(ValueError):
                read(text)
        for control in ('1'*10,'0'*257,'1'*10+'Z0','1'*9+'0','1'*10+'0'*247):
            with self.assertRaises(ValueError):
                expected(control)
        for samples in ([0]*14,[0]*16,[True]*15,[32]*15,[-1]*15):
            with self.assertRaises(ValueError):
                diagnose(demo.DEMO,samples)
        for case in ('11111111110 0 2','11111111110 -1 0','11111111110 1 65536',
                     '1111111111 2 3','11111111110 10 0','11111111110 1 0 extra'):
            p = subprocess.run([demo.ROOT/'build'/'local-write'],input='0 1\n'+case+'\n',
                               text=True,capture_output=True)
            self.assertEqual(p.returncode,2)

    def test_cli(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp)/'case'
            cmd = [sys.executable,'-B']
            subprocess.run(cmd+['examples/local_write.py','--example',dest],check=True,cwd=demo.ROOT)
            for name,status,n in [('clean','match',0),('single','single',1),
                                  ('pair','pair',1),('ambiguous','pair',4)]:
                path = dest/(name+'.bits')
                p = subprocess.run(cmd+['-m','verify.local_write',demo.DEMO,path],
                                   capture_output=True,cwd=demo.ROOT)
                self.assertEqual(p.returncode,int(n>0))
                result = json.loads(p.stdout)
                self.assertEqual(result['status'],status)
                self.assertEqual(len(result.get('candidates',[])),n)
            path.write_text('0000X')
            self.assertEqual(subprocess.run(cmd+['-m','verify.local_write',demo.DEMO,path],
                             capture_output=True,cwd=demo.ROOT).returncode,2)


if __name__=='__main__':
    unittest.main()
