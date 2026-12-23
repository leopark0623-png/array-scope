"""Black-box controls for signed, clipped tiles on the finite memory link."""
import subprocess
import unittest
from dataclasses import replace

from examples.shape_study import BASE, LAYOUTS, capture, measure, observed_tiles
from test_model import EXE
from verify.watch import check, predict


class Shapes(unittest.TestCase):
    def test_legacy_trace(self):
        jobs = [BASE]+[replace(BASE,shape=(3,8,3),skew=s) for s in (0,'auto')]
        traces = [lines for _,_,_,lines in capture(EXE,jobs)]
        self.assertEqual(traces,[traces[0]]*3)

    def test_linear_alias_and_clipped_snake(self):
        jobs = [replace(BASE,shape=(5,17,5),skew=s) for s in LAYOUTS]
        for c,t,_,lines in capture(EXE,jobs):
            result = measure(c,t,lines)
            if c.skew=='auto':
                self.assertEqual(result,(404,161,510,0,1,0,114,18,0))
                self.assertEqual(list(observed_tiles(c,lines)),[
                    (18,68),(18,68),(18,51),
                    (18,51),(18,68),(18,68),
                    (18,51),(18,51),(17,34)])
            else:
                self.assertEqual(result,(642,257,510,96,1,0,256,18,0))

    def test_extents(self):
        jobs = (replace(BASE,shape=dims,skew=s,width=1)
                for dims in [(1,2,1),(6,32,6),(6,29,1),(1,17,6)] for s in LAYOUTS)
        for c,t,_,lines in capture(EXE,jobs):
            measure(c,t,lines)

    def test_reset_and_backpressure(self):
        jobs = (replace(BASE,shape=(3,9,3),skew='auto',first=9,second=23,
                        mask='110',stalls=1,oldest=oldest,timing=timing)
                for oldest,timing in [(False,'direct'),(True,'direct'),
                                      (True,'serial'),(True,'overlap')])
        results = [measure(c,t,lines)[:4] for c,t,_,lines in capture(EXE,jobs)]
        self.assertEqual(results,[(t,39,108,0) for t in (119,119,142,125)])

    def test_restart_every_edge(self):
        jobs = [replace(BASE,shape=(2,5,2),skew='auto',second=t) for t in range(2,22)]
        for c,t,_,lines in capture(EXE,jobs):
            self.assertEqual(measure(c,t,lines)[1:4],(6,20,0))
        late = replace(jobs[-1],second=22)
        with self.assertRaisesRegex(ValueError,'after publication'):
            list(predict(late))
        proc = subprocess.run([EXE.with_name('watch')],input=late.line(),text=True,capture_output=True)
        self.assertEqual(proc.returncode,2)
        self.assertIn('after publication',proc.stderr)

    def test_slow_window(self):
        narrow = replace(BASE,shape=(2,5,2),depth=1,width=2,first=4,second=20,
                         mask='0111111',stalls=1,shift=-1,delay=37)
        rows = [measure(c,t,lines) for c,t,_,lines in
                capture(EXE,[narrow,replace(narrow,skew='auto')])]
        self.assertEqual(rows,[(59,10,20,4,0,0,0,2,14),(83,6,20,0,0,0,0,2,42)])

    def test_reject_corruption(self):
        c,t,_,lines = next(capture(EXE,[replace(BASE,shape=(3,5,1),skew='auto')]))
        for pos in [-1,next(i for i,l in enumerate(lines) if l.startswith('take '))]:
            bad = list(lines)
            header,last = bad[pos].rsplit(' ',1)
            bad[pos] = f'{header} {int(last)^1}'
            with self.assertRaisesRegex(ValueError,'clock'):
                check(c,bad)
            if pos==-1:
                with self.assertRaisesRegex(ValueError,'outer product'):
                    measure(c,t,bad)

    def test_invalid_dimensions_and_layout(self):
        for m,k,n,s in [(0,2,1,0),(7,2,1,1),(1,1,1,0),(1,33,1,2),
                        (1,2,0,0),(1,2,7,0),(1,2,1,-1),(1,2,1,4),
                        (1,2,1,'Auto'),(1,2,1,'')]:
            with self.assertRaises(ValueError):
                replace(BASE,shape=(m,k,n),skew=s)
            raw = BASE.line().strip()+f' shape {m} {k} {n} {s}\n'
            proc = subprocess.run([EXE.with_name('watch')],input=raw,text=True,capture_output=True)
            self.assertEqual(proc.returncode,2)
            self.assertEqual(proc.stdout,'')
