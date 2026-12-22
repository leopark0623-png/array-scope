"""Real extra transfers, first-presentation deadline and memory drain."""
from copy import deepcopy
import json
import unittest
import test_model
from examples.guard_study import RAW, args
from examples.series_study import flags, INPUT
from verify import recycle, residency, stores


class EchoTests(unittest.TestCase):
    def run_case(self,case,raw=RAW,count=2):
        p = test_model.invoke(raw,*case)
        self.assertEqual(p.returncode,0,p.stderr)
        run = json.loads(p.stdout)
        jobs = stores.jobs_from(raw,count)
        recycle.check(run)
        self.assertFalse(residency.check(run,jobs)['mismatches'])
        audit = stores.audit(run,jobs)
        self.assertFalse(audit['first_store'] or audit['visible_errors'] or audit['snapshot_drift'])
        return run

    def test_reused_while_held(self):
        r = self.run_case(args(1,0,(1,),'0010')+'--echo 1 --echo-delay 1'.split())
        self.assertEqual(r['echo'],dict(index=1,delay=1,saved=18,offered=19,discarded=22))
        self.assertEqual([x[:5] for x in r['wire'] if 19<=x[0]<=22],[
            [19,'hold-copy',0,0,0],[19,'issue',0,0,0],[20,'hold-copy',0,0,0],
            [21,'hold-copy',0,0,0],[22,'discard',0,0,0]])
        self.assertEqual([x[0] for x in r['wire'] if x[1]=='take'][:3],[18,26,30])
        self.assertEqual(r['c'],[[-77568]])
        self.assertEqual(r['stats']['cycles'],149)

    def test_reset_does_not_unlock(self):
        case = args(1,0,(1,),'0010')+'--echo 1 --echo-delay 1'.split()
        case[case.index('--reset-list')+1]='0,20'
        r = self.run_case(case,RAW+RAW[len(RAW)//2:],3)
        self.assertEqual([e[0] for e in r['wire'] if e[1]=='hold-copy'],[19,21])
        self.assertEqual(r['echo']['discarded'],22)
        self.assertEqual(r['return_path']['drops'][:2],[[18,26],[19,30]])

    def test_replay_old_and_postcommit(self):
        for index in range(1,9):
            case = flags(2,9)+f'--wire 1 --lifetime 16 --sequence-bits 3 --echo {index} --echo-delay 1'.split()
            r = self.run_case(case,INPUT,3)
            self.assertEqual(r['c'],[[-32512,-510]])
            self.assertEqual(len([x for x in r['wire'] if x[1] in ('take','drop')]),8)
            if index==8:
                self.assertEqual(r['transaction']['commit_cycle'],24)
                self.assertEqual(r['return_path']['quiet_cycle'],73)
                self.assertEqual(r['wire'][-1][1],'discard')

    def test_mutated_ownership(self):
        run = self.run_case(args(1,0,(1,),'0010')+'--echo 1 --echo-delay 1'.split())
        for field in ('saved','offered','discarded','delay','index'):
            bad = deepcopy(run)
            bad['echo'][field] += 1
            with self.assertRaises(ValueError):
                recycle.check(bad)
        for kind in ('hold-copy','discard','take'):
            bad = deepcopy(run)
            next(e for e in bad['wire'] if e[1]==kind)[-1][0][1] += 1
            with self.assertRaisesRegex(ValueError,'wire mismatch'):
                recycle.check(bad)

    def test_invalid(self):
        for extra in ['--echo 0 --echo-delay 1','--echo 33 --echo-delay 1','--echo 1',
                      '--echo-delay 1','--echo 1 --echo-delay 2','--echo 2 --echo-delay 1']:
            p = test_model.invoke(RAW,*args(1,0,(1,),'0010'),*extra.split())
            self.assertEqual((p.returncode,p.stdout),(2,''))
            if extra.startswith('--echo 2 '):
                self.assertIn('first offer exceeds lifetime',p.stderr)

    def test_tail_summary(self):
        case = args(1,0,(1,),'0010')+'--echo 32 --echo-delay 1'.split()
        ref = self.run_case(case)
        for key in ('--trace','--inspect','--tap','--audit-output'):
            case[case.index(key)+1]='0'
        summary = json.loads(test_model.invoke(RAW,*case).stdout)
        for field in ('echo','transaction','return_path','c'):
            self.assertEqual(summary[field],ref[field])
        self.assertEqual(summary['return_path']['quiet_cycle'],146)
        self.assertNotIn('wire',summary)
