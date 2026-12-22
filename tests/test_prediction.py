"""Black-box tests for causal issue decisions and the replay boundary."""
import csv
import json
import unittest
import test_model
from examples.launch_study import capture, stimulus
from examples.predict_study import CASES, HERE, compare
from verify import residency, stores
from verify.prediction import decisions

EXE = test_model.EXE


class PredictionTests(unittest.TestCase):
    def test_future_independence(self):
        for period in (0,4):
            for edge in range(18,40):
                # Alter both future service and future flight, including the
                # first unknown edge. Decisions before that edge must match.
                base = (1,4)*32
                alt = base[:edge]+(6,)*(64-edge)
                runs = [capture(EXE,32,f,m,0,2,0,True,predict=(1,period))[2]
                        for f,m in ((base,'1'),(alt,'1'*edge+'0001'))]
                for key in ('wire','issue_audit'):
                    a,b = [[e for e in run[key] if e[0]<edge] for run in runs]
                    self.assertEqual(a,b)
                self.assertEqual(runs[0]['trace'][:edge],runs[1]['trace'][:edge])

    def test_probe_and_replay(self):
        rec,_,logs,runs = compare(EXE,432)
        self.assertEqual(rec[9:],[114,84,97,84,29,22,7])
        self.assertEqual(logs[0][3:5],[(23,4,1,'defer'),(24,1,4,'forced')])
        self.assertEqual(next(e for e in logs[1] if e[-1]=='probe')[0],29)
        self.assertEqual(runs['feedback']['c'],[[-77441]])

    def test_wrong_phase(self):
        row,tracks,logs,_ = compare(EXE,404)
        self.assertEqual(row[9:13],[36,39,39,36])
        self.assertIn((16,3,1,'defer'),logs[0])
        self.assertEqual([x[3][:2] for x in tracks[:2]],[(16,17),(17,20)])
        self.assertEqual(compare(EXE,463)[0][9:13],[111,117,100,91])

    def test_reset_forgets_samples(self):
        for cut in range(9,13):
            args = (8,(1,4),'1',cut,2,0,True)
            _,_,run = capture(EXE,*args,predict=(0,4))
            log = list(decisions(run))
            self.assertTrue(any(t<cut and a=='take' for t,a,*_ in run['wire']))
            self.assertEqual(next(e[1:] for e in log if e[0]>cut),(0,0,'issue'))

    def test_after_completion_and_default(self):
        args = CASES[432][0]
        raw,flags = stimulus(*args)
        cmd = test_model.invoke(raw,*flags,'--predict-from','1')
        self.assertEqual(json.loads(cmd.stdout),capture(EXE,*args,predict=(1,0))[2])
        _,_,run = capture(EXE,*args,predict=(1000,4))
        self.assertNotIn('defer_issue',run)
        self.assertEqual(run['stats']['cycles'],114)

    def test_reject_false_history(self):
        args = CASES[432][0]
        run = capture(EXE,*args,predict=(1,0))[2]
        jobs = stores.jobs_from(stimulus(*args)[0],2)
        for fields in (dict(predict_from=24),dict(predict_from=True),dict(probe_every=4),
                       dict(probe_every=False),dict(probe_every=3),dict(defer_issue=[23])):
            with self.assertRaises(ValueError):
                residency.check(dict(run,**fields),jobs)

    def test_invalid_options_and_limit(self):
        raw,flags = stimulus(*CASES[432][0])
        for s in ('--probe-every 4','--predict-from -1','--predict-from 0 --probe-every 2',
                  '--predict-from 0 --defer-issue 23','--predict-from 0 --echo 1 --echo-delay 1'):
            proc = test_model.invoke(raw,*flags,*s.split())
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
        raw = ('5 128 1\n'+'1 '*768+'\n')*2
        proc = test_model.invoke(raw,*flags,'--predict-from','1','--probe-every','0')
        self.assertEqual((proc.returncode,proc.stdout),(2,''))
        self.assertIn('prediction exceeds replay limit',proc.stderr)

    def test_grid(self):
        with (HERE/'predict.csv').open() as f:
            rows = list(csv.DictReader(f))
        with (HERE/'launch.csv').open() as f:
            base = list(csv.DictReader(f))
        self.assertEqual(len(rows),504)
        for i,r in enumerate(rows):
            self.assertEqual(int(r['id']),i)
            if i<432:
                self.assertEqual((r['immediate'],r['offline']),(base[i]['greedy'],base[i]['optimal']))
            for policy in ('feedback','probe','immediate'):
                self.assertGreaterEqual(int(r[policy]),int(r['offline']))
        for policy,wins,losses in [('feedback',240,60),('probe',204,69)]:
            delta = [int(r[policy])-int(r['immediate']) for r in rows]
            self.assertEqual((sum(d<0 for d in delta),sum(d>0 for d in delta)),(wins,losses))
