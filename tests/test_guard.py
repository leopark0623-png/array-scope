"""Guarded wire, including reordering, reset, service stalls and saturation."""
from copy import deepcopy
import json
import random
import unittest

import test_model
from examples.guard_study import args, measure, RAW
from examples.series_study import INPUT, flags
from verify import recycle, residency, stores


class GuardTests(unittest.TestCase):
    def test_phase_reversal(self):
        for bound,bits,cycles in [(0,0,149),(1,0,116),(1,1,149)]:
            run = measure(test_model.EXE,bound,bits,(8,2),'1')
            self.assertEqual(run['stats']['cycles'],cycles)
            self.assertEqual(sum(e[0]%2==0 for e in run['wire'] if e[1]=='issue'),16)
            self.assertEqual(run['c'],[[-77568]])

    def test_boundaries(self):
        for bound in [1,4,64]:
            for bits in range(4):
                measure(test_model.EXE,bound,bits,(1,),'1')
                measure(test_model.EXE,bound,bits,(4,1,3,2),'1001')

    def test_reset_and_stall(self):
        rng = random.Random(4655)
        for i in range(64):
            jobs = [test_model.operands(4,5,4,rng) for _ in range(4)]
            case = flags(1+i%4,9)+["--stalls","0"]
            for key,value in [('--size','3'),('--reset-list','9,14,30'),
                              ('--latency','8,2,1,4,16'),('--response-ready','00101'),
                              ('--stalls',str(i%2)),('--stage',str(i%6))]:
                case[case.index(key)+1] = value
            proc = test_model.invoke(''.join(test_model.encode(*job) for job in jobs),
                                     *case,'--wire','1','--lifetime',str(1+i),
                                     '--sequence-bits',str((i//4)%4))
            self.assertEqual(proc.returncode,0,proc.stderr)
            run = json.loads(proc.stdout)
            recycle.check(run)
            self.assertFalse(residency.check(run,jobs)['mismatches'])
            audit = stores.audit(run,jobs)
            self.assertFalse(audit['first_store'] or audit['snapshot_drift'] or audit['visible_errors'])

    def test_history_and_corruption(self):
        for bits in range(4):
            p = test_model.invoke(INPUT,*flags(2,9),'--wire','1','--lifetime','4',
                                  '--sequence-bits',str(bits))
            self.assertEqual(p.returncode,0,p.stderr)
            run = json.loads(p.stdout)
            recycle.check(run)
            self.assertFalse(residency.check(run,stores.jobs_from(INPUT,3))['mismatches'])
            for kind in ('issue','hold-old','take','collect','drop'):
                bad = deepcopy(run)
                next(e for e in bad['wire'] if e[1]==kind)[4] ^= 1
                with self.assertRaisesRegex(ValueError,'wire mismatch'):
                    recycle.check(bad)
        del run['wire']
        with self.assertRaisesRegex(ValueError,'missing wire'):
            recycle.check(run)

    def test_summary(self):
        case = args(4,1,(1,),'1')
        for key in ('--trace','--inspect','--tap','--audit-output'):
            case[case.index(key)+1] = '0'
        run = json.loads(test_model.invoke(RAW,*case).stdout)
        self.assertNotIn('wire',run)
        self.assertEqual(run['stats']['cycles'],59)
        self.assertEqual(run['guard'],dict(lifetime=4,bits=1))

    def test_cli(self):
        for extra in ['--lifetime 4','--wire 1 --sequence-bits 1','--wire 1 --lifetime 0',
                      '--wire 1 --lifetime 65','--wire 1 --lifetime 4 --sequence-bits 4']:
            p = test_model.invoke(INPUT,*flags(2,9),*extra.split())
            self.assertEqual((p.returncode,p.stdout),(2,''))
