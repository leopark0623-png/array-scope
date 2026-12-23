"""Explicit job input, cancellation, signed arithmetic and replay contracts."""
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from examples.operand_replay import FIXTURE, compare, frames, narrow, read_jobs
from examples.shape_study import BASE, LAYOUTS, capture, measure
from test_model import EXE
from verify.watch import check


class Operands(unittest.TestCase):
    def test_replay(self):
        c = read_jobs(FIXTURE)
        for base,times in [(c,[28,23]),(narrow(c),[59,83])]:
            rows = compare(EXE,base)
            self.assertEqual([row[1][0] for row in rows],times)
            for _,_,values,_ in rows:
                self.assertEqual(values,[81920,0,0,32512])

    def test_discarded_bytes_are_observable(self):
        rows = compare(EXE,narrow(read_jobs(FIXTURE)))
        views = []
        for c,cost,_,lines in rows:
            view = frames(c,lines)
            views.append(view)
            self.assertEqual(view[20]['g'],2)
            self.assertEqual(view[20]['slot'][2][0],1)
            for op in ('drop ','discard '):
                bad = lines.copy()
                i = next(i for i,line in enumerate(lines) if line.startswith(op))
                prefix,last = lines[i].rsplit(' ',1)
                bad[i] = f'{prefix} {int(last)^1}'
                self.assertEqual(bad[-1],lines[-1])
                with self.assertRaisesRegex(ValueError,'clock'):
                    check(c,bad)
                if op=='drop ':
                    with self.assertRaisesRegex(ValueError,'incorrect bank payload'):
                        frames(c,bad)
            bad = lines.copy()
            bad[-1] = bad[-1].replace('81920','16384')
            with self.assertRaisesRegex(ValueError,'outer product'):
                measure(c,cost[0],bad)
        self.assertEqual(views[0][:13],views[1][:13])
        self.assertNotEqual(views[0][13],views[1][13])

    def test_all_three_generations(self):
        # Each response carries a visible generation marker, even after reset.
        c = replace(BASE,shape=(2,5,2),first=10,second=21,width=2,
                    data=tuple((x,)*20 for x in (-128,0,127)))
        for case,_,values,lines in compare(EXE,c):
            seen = set()
            for line in lines:
                if line.startswith(('take ','drop ')):
                    unique = set(map(int,line.split()[5::2]))
                    self.assertEqual(len(unique),1)
                    seen.update(unique)
            self.assertEqual(seen,{-128,0,127})
            self.assertEqual(values,[80645]*4)

    def test_rectangles(self):
        rng = random.Random(817)
        jobs = []
        for (m,k,n),layout,width in product([(1,2,1),(3,9,5),(6,32,6),(2,17,3)],
                                             LAYOUTS,range(1,5)):
            block = tuple(tuple(rng.randrange(-128,128) for _ in range((m+n)*k))
                          for _ in range(3))
            jobs.append(replace(BASE,shape=(m,k,n),data=block,skew=layout,width=width))
        for case,t,_,lines in capture(EXE,jobs):
            measure(case,t,lines)

    def test_extreme_sums(self):
        for b,v in [(-128,524288),(127,-520192)]:
            c = replace(BASE,shape=(1,32,1),data=((-128,)*32+(b,)*32,)*3)
            for _,_,values,_ in compare(EXE,c):
                self.assertEqual(values,[v])

    def test_malformed_block_emits_nothing(self):
        c = read_jobs(FIXTURE)
        prefix,payload = c.line().strip().split(' data ')
        start = prefix+' data '+payload.rsplit(' ',1)[0]
        for text in [prefix+' data',start,start+' 1 2',start+'-1',start+' 2.0',
                     start+' 128',start+' -129',start+' 1x',start+' 9'*2,
                     start+' +1',start+' '+'9'*100,BASE.line().strip()+' data '+payload]:
            p = subprocess.run([EXE.with_name('watch')],input=text+'\n',text=True,capture_output=True)
            self.assertEqual((p.returncode,p.stdout),(2,''))

    def test_json_validation(self):
        pair = [[[1,2]],[[3],[4]]]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'input.json'
            for value in [[],[pair]*2,[pair]*4,None,[[],pair,pair],
                          *[[pair,pair,bad] for bad in (
                              [[],[]],[[[1]],[[1],[2]]],[[[1,2],[3]],[[3],[4]]],
                              [[[1,2]],[[1,2],[3,4]]],[[[1,2]],[[1],[False]]],
                              [[[1,2]],[[1],[128]]],[[[1,2]],[[1],[1.0]]])]]:
                path.write_text(json.dumps(value))
                with self.assertRaises(ValueError):
                    read_jobs(path)
            path.write_text(json.dumps([pair]*3))
            self.assertEqual(compare(EXE,read_jobs(path))[0][2],[11])

    def test_custom_export(self):
        # With repeated bytes the packet identity still matters.
        script = FIXTURE.with_name('operand_replay.py')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'zeros.json'
            path.write_text(json.dumps([[[[0]*5]*2,[[0]*2]*5]]*3))
            html = subprocess.check_output([sys.executable,'-B',script,path,'--html'],text=True)
            data = json.loads(html.split('const data=',1)[1].split(';',1)[0])
            self.assertEqual(data['product'],[0]*4)
            self.assertEqual(data['jobs'],[[0]*20]*3)
            self.assertEqual(data['first'],13)
            self.assertEqual([len(r['frames']) for r in data['runs']],[59,83])
            watch = subprocess.check_output([sys.executable,'-B',script,path,'--slow','--emit'])
            raw = subprocess.check_output([EXE.with_name('watch')],input=watch)
            self.assertEqual([line for line in raw.splitlines() if line.startswith(b'end ')],
                             [b'end 59 0 0 0 0',b'end 83 0 0 0 0'])
