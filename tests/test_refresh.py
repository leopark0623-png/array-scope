"""End-to-end checks for observation-driven phase refresh."""
import unittest

from test_model import EXE, invoke
from examples.refresh_study import CASES, compare
from examples.launch_study import capture, stimulus
from verify import stores, residency
from verify.prediction import decisions


class RefreshTests(unittest.TestCase):
    def test_budget(self):
        row,runs,test = compare(EXE,445)
        self.assertEqual(row[9:],[109,95,2,0,30,-1,2,97])
        self.assertEqual([e for e in decisions(test) if e[-1]=='refresh'],
                         [(30,4,4,'refresh'),(90,4,4,'refresh')])
        self.assertIn([32,31,1,1],test['training'])
        self.assertIn((31,3,4,'forced'),list(decisions(test)))
        self.assertEqual([r['stats']['cycles'] for r in runs],[109,97,95])
        self.assertEqual(compare(EXE,470)[0][9:11],[104,91])
        self.assertEqual(compare(EXE,492)[0][9:11],[107,107])

    def test_repeated_reversals(self):
        row,runs,_ = compare(EXE,988)
        self.assertEqual(row[11],6)
        self.assertEqual([r['stats']['cycles'] for r in runs],[103,110,109,112,112,118,118])

    def test_blind_prefix(self):
        args = CASES[445][0]
        for cut in (27,29,30,31,32,33,40):
            streams = []
            for tail in (1,7):
                table = args[1][:cut]+(tail,)*(64-cut)
                run = capture(EXE,32,table,*args[2:],predict=(1,0),sample='range',
                              refresh_budget=2)[2]
                streams.append([[e for e in run[k] if e[0]<cut]
                                for k in ('wire','training','issue_audit')])
            self.assertEqual(*streams)

    def test_invalid(self):
        args = CASES[445][0]
        raw,flags = stimulus(*args)
        for tail in ('--refresh-budget 1','--sample-at range --refresh-budget 0',
                     '--sample-at range --refresh-budget 513',
                     '--sample-at range --refresh-budget 1 --max-age 8',
                     '--sample-at range --refresh-budget 2 --probe-every 4'):
            p = invoke(raw,*flags,'--predict-from','1',*tail.split())
            self.assertEqual((p.returncode,p.stdout),(2,''))
        _,runs,test = compare(EXE,445)
        jobs = stores.jobs_from(raw,2)
        for n in (0,True,513,None):
            with self.assertRaises(ValueError):
                list(decisions(dict(test,refresh_budget=n)))
        # A legal schedule with the right result can still violate its policy.
        for run,n in ((test,1),(runs[1],2),(runs[0],1)):
            with self.assertRaisesRegex(ValueError,'prediction differs'):
                residency.check(dict(run,refresh_budget=n),jobs)

    def test_reset_and_hold(self):
        run = capture(EXE,8,(1,),'0001',7,2,1,True,predict=(0,0),
                      sample='range',refresh_budget=1)[2]
        self.assertEqual(run['training'][0],[19,15,1,1])
        self.assertFalse(any(a=='refresh' for *_,a in decisions(run)))
        self.assertEqual(len(CASES),1296)
        self.assertEqual(len(set(case for case,_,_ in CASES)),1296)

    def test_reset_between_wait_and_grant(self):
        n,table,mask,_,guard,bits,rotate = CASES[988][0]
        run = capture(EXE,n,table,mask,31,guard,bits,rotate,predict=(1,0),
                      sample='range',refresh_budget=1)[2]
        moves = list(decisions(run))
        self.assertEqual([t for t,_,_,a in moves if a=='refresh'],[30,62])
        self.assertEqual(next(e for e in moves if e[0]>31),(48,0,0,'issue'))
        self.assertIn((63,6,6,'forced'),moves)
