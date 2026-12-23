"""Check a skewed mesh, clipped tile boundaries, reset timing and bad captures."""
from dataclasses import replace
import subprocess
import unittest

from examples.collection_study import capture, prefix, progress
from test_model import EXE
from verify.watch import Case, check, workload

MESH = Case(2,13,'1111011',9,23,'pool','double',20,1,11,1,1,2,True,'greedy',9,mesh=True)


class CollectionTests(unittest.TestCase):
    def test_product(self):
        tiles,result = workload(True,2)
        self.assertEqual([(a,len(b),c,d) for a,b,c,d in tiles],
                         [(8,9,1,4),(2,9,0,2),(2,8,0,1),(4,9,0,2)])
        self.assertEqual(result,'-25840 -11932 -29512 -3852 -192 -14452 728 9756 14432')
        self.assertEqual(tiles[0][1][0],'0 -126 2 125')
        self.assertEqual(tiles[0][1][1],'0 -89 1 -73 2 106 3 64')
        self.assertEqual(tiles[-1][1][-1],'3 -69')

    def test_same_counts(self):
        base = replace(MESH,sharing='')
        for delay,expected in [(4,(105,105)),(5,(105,108)),(13,(105,115))]:
            left,right = capture(EXE,[replace(c,delay=delay) for c in (base,MESH)])
            self.assertEqual((left[1],right[1]),expected)
            self.assertEqual(prefix(left[3]),prefix(right[3]))
        x,_,u = progress(base,left[3])
        y,actions,v = progress(MESH,right[3])
        self.assertEqual((x[0],y[0],actions[34],x[8],y[8]),(34,35,'drop',45,54))
        self.assertEqual([b-a for a,b in zip(u,v)],[1,0,9,0])
        self.assertEqual(right[3].count('wait reuse')-left[3].count('wait reuse'),9)

    def test_reversal(self):
        dot = replace(MESH,mesh=False,first=3,second=11,delay=37,mask='1111111',stalls=0)
        a,b = capture(EXE,[replace(dot,sharing=''),dot])
        self.assertEqual(progress(dot,a[3])[0],[17,18,19,20])
        self.assertEqual(progress(dot,b[3])[0],[15,16,17,25])

    def test_tile_resets(self):
        cases = (replace(MESH,first=f,second=s,mask='1',stalls=0,delay=d,extra=e,sharing=m)
                 for f,s in ((0,1),(8,9),(9,23),(27,48),(40,63))
                 for d in (2,64) for e in (1,9,15) for m in ('','greedy','fill','credit'))
        for case,t,q,lines in capture(EXE,cases):
            # A delayed second source can arrive after the first copy deadline.
            if case.delay==64 and case.first in (0,27,40):
                self.assertIsNone(t)
                self.assertEqual(lines[-1],"unproven")
                continue
            self.assertIsNotNone(t)
            self.assertGreaterEqual(q,t)
            self.assertEqual(len(progress(case,lines)[0]),35)

    def test_corruption(self):
        _,_,_,lines = next(capture(EXE,[MESH]))
        for i in (next(i for i,l in enumerate(lines) if l.startswith('take ') and len(l.split())==12),-1):
            bad = lines.copy()
            bad[i] = bad[i].rsplit(' ',1)[0]+' 999'
            with self.assertRaisesRegex(ValueError,'expected'):
                check(MESH,bad)
        with self.assertRaises(ValueError):
            progress(MESH,[l for l in lines if l!='wait reuse'])

    def test_invalid(self):
        for args in (dict(mesh=1),dict(extra=0),dict(earliest=False,sharing='')):
            with self.assertRaises(ValueError):
                replace(MESH,**args)
        for line in ('mesh','extra 9 mesh mesh','extra 9 meshes','cap 2 2 mesh'):
            value = MESH.line().split('extra')[0]+line+'\n'
            p = subprocess.run([EXE.with_name('watch')],input=value,text=True,capture_output=True)
            self.assertEqual(p.returncode,2)
