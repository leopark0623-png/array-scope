"""A causal reset budget versus a scheduler with the full trace."""
from copy import deepcopy
from itertools import combinations, product
import json
import unittest

import test_model
from examples.reserve_study import capture, schedules, oracle, stimulus
from examples.series_study import flags, INPUT
from verify import recycle, stores, residency
from verify.wire import safe_turn


class ReserveTests(unittest.TestCase):
    def test_rescue(self):
        for policy in ('slack','batch','reserve1','reserve2'):
            path,run = capture(test_model.EXE,4,3,(26,),policy)
            if policy=='slack':
                self.assertIsNone(run)
                continue
            self.assertEqual(path,'cccCcccXcccCF')
            self.assertEqual(run['echo']['windows'],[[19,22],[23,30],[31,34]])
            self.assertEqual(run['c'],[[-77441]])

    def test_infeasible(self):
        self.assertEqual(oracle(4,3,(26,30)),'')
        self.assertEqual(capture(test_model.EXE,4,3,(26,30),'reserve2'),('',None))

    def test_budget_tradeoff(self):
        cuts = (24,28)
        self.assertFalse(capture(test_model.EXE,2,3,cuts,'reserve1')[0])
        path,run = capture(test_model.EXE,2,3,cuts,'reserve2')
        self.assertEqual(path.count('R'),2)
        self.assertEqual(run['c'],[[-77314]])
        self.assertEqual(oracle(2,3,cuts).count('R'),2)
        self.assertIn(path,list(schedules(2,3,cuts)))
        self.assertEqual(oracle(2,3,()).count('R'),4)
        self.assertEqual(capture(test_model.EXE,2,3,(),'reserve2')[0].count('R'),2)

    def test_causal_prefix(self):
        # No evidence of a future interruption may affect the grant.
        for policy in ('reserve1','reserve2'):
            a = capture(test_model.EXE,4,3,(),policy)[1]
            b = capture(test_model.EXE,4,3,(26,),policy)[1]
            self.assertEqual(*[[e for e in run['wire'] if e[0]<26] for run in (a,b)])

    def test_malformed_and_summary(self):
        raw,case = stimulus(4,3,(26,),'reserve2')
        for suffix in ([],['--reset-budget','-1'],['--reset-budget','33']):
            proc = test_model.invoke(raw,*case[:-2],*suffix)
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
        proc = test_model.invoke(raw,*case[:-3],'slack','--reset-budget','2')
        self.assertEqual((proc.returncode,proc.stdout),(2,''))
        full = json.loads(test_model.invoke(raw,*case).stdout)
        for key,value in [('resets_seen',0),('resets_seen',True),('reset_budget',0),
                          ('reset_budget',33),('reset_budget',2.0),('policy','batch')]:
            bad = deepcopy(full)
            bad['echo'][key] = value
            with self.assertRaises(ValueError):
                recycle.check(bad)
        for key in ('--trace','--inspect','--tap','--audit-output'):
            case[case.index(key)+1]='0'
        summary = json.loads(test_model.invoke(raw,*case).stdout)
        for key in ('c','echo','return_path','transaction'):
            self.assertEqual(summary[key],full[key])

    def test_post_commit(self):
        case = flags(2,9) + ('--wire 1 --lifetime 16 --sequence-bits 3 --echo 8 '
                             '--echo-delay 1 --echo-count 3 --echo-policy reserve --reset-budget 2').split()
        run = json.loads(test_model.invoke(INPUT,*case).stdout)
        recycle.check(run)
        self.assertFalse(residency.check(run,stores.jobs_from(INPUT,3))['mismatches'])
        self.assertGreater(run['echo']['saved'],run['transaction']['commit_cycle'])
        self.assertEqual(run['echo']['resets_seen'],0)
        self.assertEqual(run['return_path']['quiet_cycle'],run['echo']['discarded'])

    def test_worst_case_branching(self):
        # An awake presentation edge is enough, even if it is never ready
        # before the deadline. The final handshake may occur later.
        self.assertTrue(safe_turn('10000',0,3,1,2))
        self.assertFalse(safe_turn('10000',0,3,1,3))
        for mask,remaining,budget in product(('01','101','0001','111'),range(1,5),range(4)):
            for d in range(1,8):
                def fits(cuts):
                    active = [t for t in range(d+1) if t not in cuts]
                    return sum(mask[t%len(mask)]=='1' for t in active[:-1])>=remaining
                want = all(fits(c) for k in range(budget+1) for c in combinations(range(1,d+1),k))
                self.assertEqual(safe_turn(mask,0,d,remaining,budget),want)
