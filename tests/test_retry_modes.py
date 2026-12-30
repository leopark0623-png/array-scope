"""Independent clock and recorder controls for the pooled READY decoder."""
import subprocess
import unittest

from examples.retry_modes import (BINARY, COMMON, FULL, LOCAL, SPARSE, WITNESSES,
                                 ambiguous, bounds, capture, compare, index, reference,
                                 run, target, unpack)
from examples.order_replay import MATRIX, d, grant


class RetryModes(unittest.TestCase):
    def test_alignment_and_boundary(self):
        keys = [(25,0),(64,63)]
        for m in LOCAL:
            for start in (0,14):
                self.assertEqual(grant(4,('10',m),d.DEMO,MATRIX,start)+1,start+14)
            records = list(map(unpack,run(m,FULL,10,keys,True)))
            self.assertEqual(records,[reference((m,*k)) for k in keys])
            for plan in (LOCAL[m],COMMON):
                self.assertEqual(run(m,plan,6,keys),[capture(t,plan,6) for t,c in records])

    def test_clean_collision(self):
        keys = [(26,34),(26,36)]
        old = run('1110',SPARSE,6,keys)
        new = run('1110',COMMON,6,keys)
        self.assertEqual(old[0],old[1])
        self.assertNotEqual(new[0],new[1])
        cat = {p:reference(('1110',26,p))[0] for p in (34,36)}
        self.assertEqual(list(map(target,cat.values())),[0,3])
        self.assertEqual(ambiguous(index(cat,SPARSE,6)),(1,2))
        self.assertEqual(ambiguous(index(cat,COMMON,6)),(0,0))

    def test_independent_lower_bound(self):
        keys = {('1',56,35),('1',56,59)}
        for m,x,p,y,q,_ in WITNESSES:
            keys.update(((m,x,p),(m,y,q)))
        catalog = {k:reference(k)[0] for k in keys}
        bounds(catalog)
        for slot in COMMON:
            fewer = tuple(i for i in COMMON if i!=slot)
            self.assertGreater(ambiguous(index(catalog,fewer,6))[0],0)

    def test_early_response_late_commit(self):
        latency = [24]*64
        latency[35] = 64
        result = compare('1',latency)
        self.assertEqual(result['rows'][2][1:],[99,163,100,124])
        self.assertEqual([r[3] for r in result['rows'][4:8]],[163,227,291,355])
        self.assertEqual(result['commit'],[523,607])

    def test_outside_contract(self):
        # Both lookups would receive the same 84 bits despite distinct labels.
        a = reference(('1011',57,27))[0]
        b = reference(('10',56,27))[0]
        self.assertEqual((target(a),target(b)),(11,0))
        self.assertEqual(capture(a,COMMON,6),capture(b,COMMON,6))
        self.assertNotEqual(capture(a,COMMON,7),capture(b,COMMON,7))

    def test_invalid_options(self):
        for options in (['--ready'],['--ready','1011'],['--ready','0'],
                        ['--ready','1','10'],['--audit','1x'],['--invalid','1']):
            result = subprocess.run([BINARY,*options],input='26 36 6 8287\n',
                                    capture_output=True,text=True)
            self.assertEqual((result.returncode,result.stdout),(2,''))


if __name__=='__main__':
    unittest.main()
