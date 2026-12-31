"""Compare every observed wire with a time-indexed dot-product specification."""
import json
from pathlib import Path
import random
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'examples'))
import operand_isolation as probe


def check(test, case, trace):
    d, a, b, ops = case
    clocks = ops + 'C'
    test.assertEqual(len(trace['rows']), len(clocks) * d*d)
    data, edges = [0]*3, [0]*3
    products = 0
    result = []
    for z in range(d*d):
        r, c = divmod(z, d)
        pairs = list(zip(a[r], (row[c] for row in b))) if r < len(a) and c < len(b[0]) else []
        result.extend([sum(x*y for x, y in pairs)] if pairs else [])
        last = [(0, 0, False)]*3
        for clock, op in enumerate(clocks):
            segment = clocks[:clock+1].split('R')[-1]
            q = segment.count('A') - 1 - r - c if op != 'C' else -1
            n = min(len(pairs), max(0, q+1))
            valid = 0 <= q < len(pairs)
            x, y = pairs[q] if valid else (0, 0)
            tag = q if valid else -1
            add = valid and op == 'A'
            products += add
            prefix = pairs[:n]
            total = sum(l*v for l, v in prefix)
            expected = [clock, z, tag, x, tag, y, n, total]
            retained = next(((l,v) for l,v in reversed(prefix) if l*v), (0,0))
            signals = [(x,y,add), (x,y,add) if x*y else (0,0,add),
                       (*retained, add and x*y != 0)]
            for i, (l,v,en) in enumerate(signals):
                prev_l, prev_v, prev_en = last[i]
                # Compare strings of 16 two's-complement digits independently.
                def digits(u, w):
                    return f'{u%256:08b}{w%256:08b}'
                changes = sum(m != k for m,k in zip(digits(l,v), digits(prev_l,prev_v)))
                expected.extend((l,v,int(en),changes))
                data[i] += changes
                edges[i] += en != prev_en
            last = signals
            test.assertEqual(trace['rows'][clock*d*d+z], expected, (clock,z))
    test.assertEqual(trace['totals'], [products, *[v for f in zip(data,edges) for v in f], *result])
    test.assertLessEqual(data[2], min(data[:2]))


class MeshIsolation(unittest.TestCase):
    def verify(self, *case):
        trace = probe.capture(*case)
        check(self, case, trace)
        return trace

    def test_embedded_traces(self):
        traces = [self.verify(*case) for case in probe.fixtures()]
        self.assertEqual(traces[0]['totals'], [64,576,8,1024,8,128,64,8,8,8,8])
        self.assertEqual(traces[2]['totals'][1:7:2], [544,516,364])
        html = (probe.ROOT / 'operand-isolation.html').read_text()
        self.assertEqual(json.loads(html.split('id="data">')[1].split('</script>')[0]), traces)

    def test_all_signed_pairs(self):
        # Each depth plane is an 8 x 8 Cartesian product of two octets.
        blocks = [(i,j) for i in range(-128,128,8) for j in range(-128,128,8)]
        for start in range(0,len(blocks),128):
            group = blocks[start:start+128]
            self.verify(8, [[i+r for i,_ in group] for r in range(8)],
                        [[j+c for c in range(8)] for _,j in group], 'A'*142)

    def test_boundaries(self):
        for x,y in [(0,0), (-128,-128), (-128,127), (127,127), (0,-1)]:
            self.verify(1, [[x]*128], [[y]]*128, 'HRAHRR'+'AH'*128)
        self.verify(8, [[1]], [[-1]], 'H'*511+'A')
        self.verify(2, [[-1,0]], [[1,0],[0,1]], 'AAARAAA')

    def test_random_schedules(self):
        rng = random.Random(277)
        def val():
            return rng.choice([0, 0, 1, -1, -128, 127, rng.randrange(-128,128)])
        for _ in range(128):
            d = rng.randint(1,5)
            h,w,k = rng.randint(1,d),rng.randint(1,d),rng.randint(1,20)
            seq = ''.join('H'*rng.randrange(3)+'A' for _ in range(k+h+w-2))
            self.verify(d, [[val() for _ in range(k)] for _ in range(h)],
                        [[val() for _ in range(w)] for _ in range(k)],
                        seq[:rng.randrange(len(seq))]+'R'+seq+'HH')

    def test_invalid(self):
        for bad in ['0 1 1 1 A 0 0','9 1 1 1 A 0 0','1 2 1 1 AA 0 0 0',
                    '1 1 0 1 A 0 0','1 1 1 129 A','1 1 1 0 A',
                    *('1 1 1 1 '+s for s in ['A 128 1','A -129 0','H 1 1','AA 1 1',
                                              'AR 1 1','X 1 1','A 1','A 1 1 1',
                                              'H'*512+'A 1 1','A 1.2 0'])]:
            p = subprocess.run([probe.EXE], input=bad, text=True, capture_output=True)
            self.assertEqual(p.returncode,1,bad)
            self.assertEqual(p.stdout,'')
            self.assertTrue(p.stderr)

    def test_corruption(self):
        case = next(probe.fixtures())
        trace = probe.capture(*case)
        # On PE 0's second advance the pinned pair still multiplies to one.
        for field in [3, 6, 7, 16, 18, 19]:
            trace['rows'][4][field] += 1
            with self.assertRaises(AssertionError):
                check(self, case, trace)
            trace['rows'][4][field] -= 1
