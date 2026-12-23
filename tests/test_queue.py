"""Request capacity, packet serialization, cancellation and malformed traffic."""
from dataclasses import replace
from itertools import product
import subprocess
import unittest

from examples.queue_study import account, capture, progress
from test_model import EXE
from verify.watch import Case, check

CASE = Case(2,37,'1010110',9,23,'pool','double',20,1,11,1,3,2,True,
            'greedy',9,mesh=True,shift=1,depth=2,width=4)


def clocks(lines):
    row = []
    for line in lines:
        if line.startswith(('reset ','tick ','tail ')):
            yield row
            row = []
        else:
            row.append(line)


class QueueTests(unittest.TestCase):
    def test_wider_loses(self):
        narrow,wide = capture(EXE,[replace(CASE,width=2),CASE])
        self.assertEqual((narrow[1],wide[1]),(120,142))
        x,y = (list(clocks(run[3])) for run in (narrow,wide))
        self.assertIn('wait credit',x[21])
        self.assertIn('issue 1 0 0',y[21])
        self.assertEqual(x[23],['beat 2 2'])
        self.assertTrue(all(y[t]==['wait queue'] for t in range(33,58)))
        self.assertTrue(y[58][1].startswith('drop 1 0 0 '))
        self.assertIn('issue 0 1 1',y[58])
        self.assertEqual([progress(c,l)[0][0] for c,_,_,l in (narrow,wide)],[33,60])

    def test_memory_keeps_running(self):
        c = replace(CASE,first=10,second=11,mask='1',stalls=0,width=1,depth=1)
        _,t,_,lines = next(capture(EXE,[c]))
        self.assertIsNotNone(t)
        rows = list(clocks(lines))
        self.assertEqual(rows[9],['beat 1 1','wait queue'])
        self.assertEqual(rows[10],['beat 1 1'])
        self.assertEqual(rows[11],[])
        self.assertTrue(rows[12][0].startswith('drop '))
        self.assertEqual(account(c,lines),1)

    def test_shift_only(self):
        c = replace(CASE,delay=13,mask='1111011',stalls=1,shift=0,depth=0,width=0)
        runs = capture(EXE,[replace(c,sharing=''),c,replace(c,depth=2,width=4,sharing=''),
                            replace(c,depth=2,width=4)])
        self.assertEqual([t for _,t,_,_ in runs],[105,115,115,115])

    def test_limits(self):
        cases = (replace(CASE,depth=d,width=w,shift=s,delay=delay,sharing=p)
                 for d,w,s,delay,p in product(range(1,5),range(1,5),(-4,0,4),(2,64),
                                              ('','greedy','fill','credit')))
        accepted = 0
        for c,t,q,lines in capture(EXE,cases):
            if t is None:
                self.assertEqual(lines[-1],'unproven')
                continue
            self.assertLessEqual(account(c,lines),c.depth)
            self.assertEqual(len(progress(c,lines)[0]),35)
            self.assertGreaterEqual(q,t)
            accepted += 1
        self.assertGreater(accepted,0)

    def test_unproven(self):
        c = replace(CASE,delay=64,first=27,second=48,mask='1',stalls=0,width=1)
        _,t,_,lines = next(capture(EXE,[c]))
        self.assertIsNone(t)
        self.assertEqual(lines[-1],'unproven')

    def test_corrupt_beat(self):
        _,_,_,lines = next(capture(EXE,[CASE]))
        i = lines.index('beat 2 1')
        for value in ('beat 2 2','beat 1 1','beat 5 1'):
            bad = lines.copy()
            bad[i] = value
            with self.assertRaises(ValueError):
                account(CASE,bad)
            with self.assertRaisesRegex(ValueError,'expected beat'):
                check(CASE,bad)

    def test_bad_link(self):
        for args in (dict(width=0),dict(depth=0),dict(depth=5),dict(width=5),
                     dict(shift=-5),dict(shift=True),dict(pattern='single'),dict(mesh=False)):
            with self.assertRaises(ValueError):
                replace(CASE,**args)
        for suffix in ('shift 1 fifo 0 4','shift 5','shift -5','shift 1 fifo 5 2',
                       'shift 0 fifo 2 -1','shift 1 fifo 2 5','fifo 2 2','shift 1 fifo 2 2 x'):
            value = CASE.line().split('shift')[0]+suffix+'\n'
            r = subprocess.run([EXE.with_name('watch')],input=value,text=True,capture_output=True)
            self.assertEqual(r.returncode,2)
