"""Clock-by-clock checks of the interval feedback controller."""
from copy import deepcopy
import unittest

from test_model import EXE, invoke
from examples.launch_study import capture, stimulus
from examples.range_study import CASES, GRID, compare
from verify.prediction import decisions
from verify import stores, residency


class RangeTests(unittest.TestCase):
    def test_recover(self):
        row,records,events,run = compare(EXE,444)
        self.assertEqual(row[10:16],[116,87,87,116,85,87])
        self.assertEqual(records[:2],[[17,21,22,3,4,4],[18,19,20,1,1,1]])
        self.assertIn((23,3,1,'defer'),events)
        self.assertEqual(run['defer_issue'],[23,25])

    def test_ambiguity(self):
        row,records,events,_ = compare(EXE,404)
        self.assertEqual(row[15],36)
        self.assertEqual(records[1],[6,9,9,1,3,1])
        self.assertIn((16,1,1,'issue'),events)

    def test_late_enable_and_clipping(self):
        args = (8,(64,),'1',0,2,1,False)
        run = capture(EXE,*args,predict=(6,4),sample='range')[2]
        self.assertEqual(run['training'][0],[70,6,63,64])
        # At 63 the second reply ties the older one. Both are seen at 70.
        other = (8,(64,)*6+(63,)+(64,)*57,'1',0,2,1,False)
        twin = capture(EXE,*other,predict=(6,4),sample='range')[2]
        for k in ('wire','training','issue_audit'):
            self.assertEqual([a for a in run[k] if a[0]<=70],
                             [a for a in twin[k] if a[0]<=70])
        self.assertTrue(all(max(a,b)<=7 for _,a,b,_ in decisions(run)))
        self.assertNotIn('defer_issue',run)

    def test_reset_during_hold(self):
        args = (8,(1,),'0001',7,2,1,True)
        run = capture(EXE,*args,predict=(0,4),sample='range')[2]
        self.assertEqual([e[0] for e in run['wire'] if e[1]=='drop'],[11,15])
        self.assertEqual(run['training'][0],[19,15,1,1])
        self.assertEqual(next(e for e in decisions(run) if e[0]>7)[1:3],(0,0))

    def test_reject_bad_bounds(self):
        args = CASES[444][0]
        jobs = stores.jobs_from(stimulus(*args)[0],2)
        run = capture(EXE,*args,predict=(1,0),sample='range')[2]
        for key,value in enumerate((21,18,2,5)):
            bad = deepcopy(run)
            bad['training'][1][key] = value
            with self.assertRaisesRegex(ValueError,'wrong training'):
                residency.check(bad,jobs)
        raw,flags = stimulus(*args)
        for options in ('','--predict-from 1 --defer-issue 17','--predict-from 1 --probe-every 2'):
            p = invoke(raw,*flags,'--sample-at','range',*options.split())
            self.assertEqual((p.returncode,p.stdout),(2,''))

    def test_prefix(self):
        for edge in range(6,32):
            prefixes = []
            for change in (False,True):
                f,m = (1,4)*32,'1100'*16
                if change:
                    f,m = f[:edge]+(6,)*(64-edge),m[:edge]+'1'*(64-edge)
                run = capture(EXE,8,f,m,0,2,1,True,predict=(1,4),sample='range')[2]
                prefixes.append([[r for r in run[k] if r[0]<edge]
                                 for k in ('issue_audit','wire','training')])
            self.assertEqual(*prefixes)

    def test_grid(self):
        self.assertEqual((len(GRID),len(CASES)),(792,936))
        self.assertEqual(len(set(case for case,_,_ in CASES)),936)

    def test_opposite_continuations(self):
        from examples.range_study import fork
        rows = fork(EXE)
        self.assertEqual([[cycles for cycles,_ in pair] for pair in rows],[[89,87],[85,87]])
        for issue,wait in rows:
            self.assertGreater(min(issue[1]),23)
            self.assertEqual(wait[1][0],23)
