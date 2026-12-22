"""Burst arbitration, stalled offers, resets and post-commit drain."""
from copy import deepcopy
import json
import unittest
import test_model
from examples.guard_study import RAW, args
from examples.series_study import flags, INPUT
from verify import recycle, residency, stores


def options(count, policy, mask='1', index=1):
    return args(16,3,(1,),mask) + (
        f'--echo {index} --echo-delay 1 --echo-count {count} --echo-policy {policy}').split()


class BurstTests(unittest.TestCase):
    def checked(self, case, raw=RAW, jobs=2):
        p = test_model.invoke(raw,*case)
        self.assertEqual(p.returncode,0,p.stderr)
        run = json.loads(p.stdout)
        matrices = stores.jobs_from(raw,jobs)
        recycle.check(run)
        self.assertFalse(residency.check(run,matrices)['mismatches'])
        audit = stores.audit(run,matrices)
        self.assertFalse(any(audit[k] for k in ('first_store','visible_errors','snapshot_drift')))
        return run

    def test_equal_runtime_different_wait(self):
        for policy,wait,step in [('batch',8,1),('alternate',3,2)]:
            run = self.checked(options(8,policy))
            self.assertEqual(run['c'],[[-77568]])
            self.assertEqual(run['stats']['cycles'],61)
            self.assertEqual(run['echo']['max_wait'],wait)
            self.assertEqual(run['echo']['windows'],[[19+i*step]*2 for i in range(8)])

    def test_each_offer_has_its_own_bound(self):
        run = self.checked(options(16,'batch'))
        self.assertEqual(run['echo']['windows'][-1],[34,34])
        self.checked(options(3,'batch','0010'))
        for count,mask in [(3,'0010'),(9,'1')]:
            p = test_model.invoke(RAW,*options(count,'alternate',mask))
            self.assertEqual((p.returncode,p.stdout),(2,''))
            self.assertIn('first offer exceeds lifetime',p.stderr)

    def test_resets_on_both_turns(self):
        # Reset in a held copy, a held original and between two offers.
        case = options(3,'alternate','0010')
        case[case.index('--reset-list')+1] = '0,20,24,27'
        case[case.index('--lifetime')+1] = '17'
        run = self.checked(case,RAW*2+RAW[:len(RAW)//2],5)
        self.assertEqual(run['echo']['windows'],[[19,22],[28,30],[35,38]])
        self.assertEqual(run['return_path']['drops'][:2],[[18,26],[19,34]])
        self.assertEqual(run['c'],[[-77568]])

    def test_drain_after_last_cancelled_return(self):
        for policy in ('alternate','batch'):
            case = flags(2,9) + ('--wire 1 --lifetime 16 --sequence-bits 3 --echo 8 '
                                 '--echo-delay 1 --echo-count 3 --echo-policy '+policy).split()
            run = self.checked(case,INPUT,3)
            self.assertGreater(run['echo']['saved'],run['transaction']['commit_cycle'])
            self.assertEqual(run['return_path']['quiet_cycle'],run['echo']['discarded'])
            self.assertEqual(sum(e[1]=='discard' for e in run['wire']),3)
            self.assertEqual(run['c'],[[-32512,-510]])

    def test_non_preemptible_copy(self):
        # The next real packet becomes due during a held copy.
        case = options(2,'alternate','0010')
        case[case.index('--latency')+1] = '6,1,6,6'
        run = self.checked(case)
        self.assertEqual(run['echo']['windows'],[[19,22],[23,26]])
        self.assertEqual(next(t for t,a,*_ in run['wire'] if t>18 and a=='take'),30)

    def test_invalid_and_tampered(self):
        for extra in ['--echo-count 2','--echo 1 --echo-delay 1 --echo-policy alternate',
                      '--echo 1 --echo-delay 1 --echo-count 1',
                      '--echo 1 --echo-delay 1 --echo-count 17',
                      '--echo 1 --echo-delay 1 --echo-count 2 --echo-policy other']:
            p = test_model.invoke(RAW,*args(16,3,(1,),'1'),*extra.split())
            self.assertEqual((p.returncode,p.stdout),(2,''))
        run = self.checked(options(4,'alternate'))
        for key,value in [('count',True),('count',5),('policy','batch'),('windows',[]),
                          ('max_wait',3.0),('max_wait',0)]:
            bad = deepcopy(run)
            bad['echo'][key] = value
            with self.assertRaises(ValueError):
                recycle.check(bad)
        bad = deepcopy(run)
        bad['echo']['windows'][1][1] += 1
        with self.assertRaises(ValueError):
            recycle.check(bad)

    def test_spare_turns(self):
        run = self.checked(options(9,'slack'))
        self.assertEqual((run['stats']['cycles'],run['echo']['max_wait']),(62,4))
        self.assertEqual(run['echo']['windows'][-2:],[[33,33],[34,34]])
        irregular = self.checked(options(4,'slack','001100'))
        self.assertEqual(irregular['echo']['windows'],[[22,26],[27,27],[28,32],[33,33]])

    def test_lock_and_interrupted_deadline(self):
        case = options(3,'slack','0010')
        case[case.index('--lifetime')+1] = '13'
        # Edge 23 has exactly enough slack to yield. The original stays
        # selected through edges 24 and 25 as that slack falls below zero.
        run = self.checked(case)
        self.assertEqual(run['echo']['windows'],[[19,22],[27,30],[31,34]])
        case[case.index('--reset-list')+1] = '0,26'
        p = test_model.invoke(RAW+RAW[:len(RAW)//2],*case)
        self.assertEqual((p.returncode,p.stdout),(2,''))
        self.assertIn('first offer exceeds lifetime',p.stderr)

        case[case.index('--echo-policy')+1] = 'batch'
        batch = self.checked(case,RAW+RAW[:len(RAW)//2],3)
        self.assertEqual(batch['echo']['windows'],[[19,22],[23,30],[31,34]])
        self.assertEqual(batch['c'],[[-77568]])

    def test_summary(self):
        case = options(3,'slack','0010')
        full = self.checked(case)
        for key in ('--trace','--inspect','--tap','--audit-output'):
            case[case.index(key)+1] = '0'
        summary = json.loads(test_model.invoke(RAW,*case).stdout)
        for key in ('echo','return_path','c','transaction'):
            self.assertEqual(summary[key],full[key])
