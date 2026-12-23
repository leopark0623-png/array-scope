"""External event and negative tests for a tagged return capture."""
import random
import subprocess
import unittest

from examples.watch_study import Case, capture, check
from test_model import EXE
from verify.watch import predict


class WatchTests(unittest.TestCase):
    def test_sweep(self):
        cases = [Case(n,d,m,a,b) for n in range(1,5) for d in (2,7,64)
                 for m in ('1','01','10000000','0'*63+'1')
                 for a,b in ((0,1),(3,4),(5,11),(6,12))]
        self.assertEqual(len(list(capture(EXE,cases))),len(cases))

    def test_no_repeated_delay(self):
        # With one awake edge per 64 clocks the first replacement read
        # issues at 132. Repeating a 128-entry table delays it a second time.
        case = Case(1,64,'00001'+'0'*59,5,6)
        _,_,_,rows = next(capture(EXE,[case]))
        self.assertEqual(rows[rows.index('tick 132')+1], 'hold 0 0 0 0 -126 1 125')

    def test_clock_tradeoffs(self):
        cases = [Case(n,d,'00001',a,b) for d,a,b in ((8,6,15),(64,5,6))
                 for n in range(1,5)]
        self.assertEqual([(t,q) for _,t,q,_ in capture(EXE,cases)],
            [(42,42),(57,57),(57,57),(57,57),(97,97),(97,97),(32,75),(32,75)])

    def test_stall_and_reset(self):
        case = Case(3,2,'10000000',6,12)
        _,_,_,rows = next(capture(EXE,[case]))
        prior = rows.index('tick 5')-1
        after = rows.index('reset 6')+1
        self.assertEqual(rows[prior], 'hold 0 0 0 0 -128 1 127')
        self.assertEqual(rows[after], 'old 0 0 0 0 -128 1 127')
        for bad in ('hold 0 0 0 0 -128 1 127','old 0 1 0 0 -128 1 127',
                    'old 0 0 0 0 -127 1 127','old 1 0 0 0 -128 1 127',''):
            with self.assertRaisesRegex(ValueError,'clock 7:'):
                check(case, rows[:after]+[bad]+rows[after+1:])

    def test_frame_and_tail(self):
        case = Case(3,40,'11001',5,11)
        _,t,q,rows = next(capture(EXE,[case]))
        self.assertEqual((t,q),(23,46))
        for prefix in ('tick 0','reset 5','issue ','collect ','tail 23','old 0 1','drop 0 0','end '):
            i = next(i for i,row in enumerate(rows) if row.startswith(prefix))
            for replacement in ([],[rows[i]]*2):
                with self.assertRaises(ValueError):
                    check(case, rows[:i]+replacement+rows[i+1:])
        with self.assertRaisesRegex(ValueError,'clock 23:'):
            check(case, rows[:rows.index('tail 23')]+rows[-1:])

    def test_publication_boundary(self):
        # A reset on the publication edge wins. A later one is illegal,
        # even when the memory side still has an old transfer to finish.
        for second in (13,14,15,16,32,63):
            case = Case(3,64,'1',4,second)
            if second < 14:
                self.assertEqual(len(list(capture(EXE,[case]))),1)
            else:
                with self.assertRaisesRegex(ValueError,'reset after publication'):
                    list(predict(case))
                p = subprocess.run([EXE.with_name('watch')],input=case.line(),
                                   text=True, capture_output=True)
                self.assertEqual(p.returncode,2)
                self.assertIn('after publication',p.stderr)

    def test_varied_masks(self):
        rng = random.Random(70)
        cases = []
        for _ in range(6000):
            tags = rng.randrange(1,5)
            width = rng.randrange(1,65)
            a,b = sorted(rng.sample(range(64),2))
            mask = rng.choices('01', weights=[10,rng.randrange(12)], k=width)
            mask[rng.randrange(width)] = '1'
            case = Case(tags,rng.randrange(2,65),''.join(mask),a,b)
            try:
                list(predict(case))
            except ValueError as e:
                self.assertEqual(str(e),'reset after publication')
                continue
            cases.append(case)
        self.assertGreater(len(cases),2000)
        self.assertEqual(sum(1 for _ in capture(EXE,cases)),len(cases))

    def test_invalid(self):
        for fields in ((0,2,'1',1,2),(5,2,'1',1,2),(1,65,'1',1,2),
                       (2,2,'0',1,2),(1,2,'1x',1,2),(1,2,'1',2,2)):
            with self.assertRaises(ValueError):
                Case(*fields)
            p = subprocess.run([EXE.with_name('watch')], text=True,
                               input=' '.join(map(str,fields))+'\n', capture_output=True)
            self.assertEqual(p.returncode,2)
