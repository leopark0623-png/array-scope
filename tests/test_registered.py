"""Registered arbitration must lock the next identity without consuming a slot."""
from dataclasses import replace
from itertools import product
import subprocess
import unittest

from examples.registered_study import audit, MODES, witness
from examples.queue_study import account, capture, progress
from test_model import EXE
from test_queue import CASE, clocks
from verify.watch import check

BASE = replace(CASE,oldest=True,timing='overlap')


class RegisteredTests(unittest.TestCase):
    def test_same_resources(self):
        runs = list(capture(EXE,[replace(BASE,timing=m) for m in MODES]))
        self.assertEqual([r[1] for r in runs],[121,137,132])
        self.assertEqual(len({r[3][-1].split(' ',2)[2] for r in runs}),1)
        for c,_,_,lines in runs:
            self.assertEqual(account(c,lines),2)
            audit(c,lines)
        serial,overlap = [list(clocks(r[3])) for r in runs[1:]]
        self.assertEqual(overlap[20][:3],['grant 0 1 0','select 0 0 1','beat 2 2'])
        self.assertEqual(serial[21][0],'grant 0 1 0')
        self.assertEqual(overlap[21][0],'select 0 1 0')
        self.assertEqual(overlap[20][3].split()[1:],overlap[21][2].split()[1:])

    def test_grant_and_start_on_consecutive_resets(self):
        c = replace(BASE,second=10,mask='1',stalls=0,width=1)
        for case,_,_,lines in capture(EXE,[c,replace(c,timing='serial')]):
            rows = list(clocks(lines))
            self.assertEqual(rows[9],['grant 0 0 0'])
            self.assertEqual(rows[10],['select 0 0 0','beat 1 1'])
            self.assertEqual(rows[11][0],'beat 1 1')
            self.assertTrue(rows[11][1].startswith('drop 0 0 0 '))
            audit(case,lines)

    def test_final_beat_handoff(self):
        c = replace(BASE,width=1,depth=4,mask='1',stalls=0)
        _,_,_,lines = next(capture(EXE,[c]))
        rows = list(clocks(lines))
        self.assertEqual(rows[21][:2],['grant 0 1 0','beat 1 2'])
        self.assertEqual(rows[22][0],'select 0 1 0')
        self.assertEqual(rows[23],['beat 1 2'])
        self.assertEqual(rows[25][0],'beat 1 2')
        self.assertTrue(rows[25][1].startswith('drop 0 1 0 '))
        self.assertEqual(audit(c,lines)[1],33)

    def test_corrupt_grant_and_bytes(self):
        _,_,_,lines = next(capture(EXE,[BASE]))
        for old,new in [('grant 0 0 0','grant 1 0 0'),('select 0 0 0','select 0 0 1'),
                        ('beat 2 1','beat 1 1'),('grant 0 1 0','wait credit')]:
            bad = lines.copy()
            bad[bad.index(old)] = new
            with self.assertRaises(ValueError):
                check(BASE,bad)
            with self.assertRaises(ValueError):
                audit(BASE,bad)

    def test_boundaries(self):
        cases = (replace(BASE,depth=d,width=b,delay=delay,sharing=p,timing=m)
                 for d,b,delay,p,m in product(range(1,5),range(1,5),(2,64),
                                               ('','greedy','fill','credit'),MODES[1:]))
        stream = iter(capture(EXE,cases))
        for a in stream:
            b = next(stream)
            if a[0].depth==1:
                self.assertEqual(a[3],b[3])
            for c,t,_,lines in (a,b):
                if t is None:
                    self.assertEqual(lines[-1],'unproven')
                    continue
                audit(c,lines)
                self.assertEqual(len(progress(c,lines)[0]),35)

    def test_cancelled_reads_fill_queue(self):
        serial,overlap,extra = witness(EXE)
        self.assertEqual([r[1:3] for r in (serial,overlap,extra)],[(136,34),(151,62),(136,34)])
        self.assertEqual(serial[3][32],(1,1,False))
        self.assertEqual(overlap[3][32:58],[(2,0,True)]*26)
        self.assertEqual(extra[3][32],(2,1,False))
        self.assertEqual(overlap[3][58],(1,1,False))

    def test_invalid(self):
        for args in (dict(oldest=False),dict(timing='late'),dict(timing=True),
                     dict(width=0),dict(depth=5)):
            with self.assertRaises(ValueError):
                replace(BASE,**args)
        for tail in ('serial 5 2','overlap 2 0','serial 1','overlap 1 2 serial','late 2 4'):
            line = BASE.line().split('overlap')[0]+tail+'\n'
            r = subprocess.run([EXE.with_name('watch')],text=True,input=line,capture_output=True)
            self.assertEqual(r.returncode,2)
