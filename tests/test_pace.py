"""Read wait, cancellation and the two-credit timing model."""
from copy import deepcopy
from collections import Counter
import csv
import json
import unittest

import test_model
from examples.pace_study import HERE, capture, compare, measure, replay, peak
from examples.reserve_study import burst_input, checked_capture
from examples.series_study import INPUT, flags
from verify import recycle, residency, stores

EXE = test_model.EXE


class PaceTests(unittest.TestCase):
    def test_cancelled_winner(self):
        row = compare(EXE,9,(21,24))
        self.assertEqual(row[3:5],[2,76])
        self.assertEqual(row[6:10],[11,21,32,'drop'])
        self.assertEqual(row[11:15],[3,19,22,'drop'])
        self.assertEqual(row[-2:],[3,36])
        self.assertEqual(row[5].count('R'),row[10].count('R'))

    def test_clean_and_offline_gap(self):
        clean = compare(EXE,9,())
        self.assertEqual((clean[6],clean[11]),(9,5))
        row = compare(EXE,4,(27,30))
        self.assertEqual((row[6],row[11],row[16]),(6,5,2))
        due,end,_ = peak(replay(row[15],(27,30)))
        self.assertEqual(end-due,2)

    def test_sparse_fallback_and_mask_equivalence(self):
        for mask in ('1','111','10','0010'):
            paths = []
            for policy in ('reserve2','paced'):
                raw,case = burst_input(1,3,(26,),policy)
                case[case.index('--response-ready')+1] = mask
                path,_ = checked_capture(EXE,raw,case,(26,))
                paths.append(path)
            if mask=='1':
                control = paths
            elif mask=='111':
                self.assertEqual(paths,control)
            else:
                self.assertEqual(*paths)

    def test_reject_invalid_and_late(self):
        for n,cuts in [(2,()),(11,()),(6,(21,21)),(4,(30,29))]:
            with self.assertRaises(ValueError):
                capture(EXE,n,cuts,'paced')
        raw,case = burst_input(1,9,(),'paced')
        for bad in (case[:-2],case[:-1]+['33']):
            proc = test_model.invoke(raw,*bad)
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
        self.assertEqual(checked_capture(EXE,*burst_input(4,3,(26,30),'paced'),(26,30)),('',None))

    def test_corrupt_policy_or_read(self):
        data,run = capture(EXE,9,(21,24),'paced')
        edited = deepcopy(run)
        edited['echo']['policy'] = 'reserve'
        with self.assertRaises(ValueError):
            recycle.check(edited)
        next(e for e in run['wire'] if e[1]=='drop')[0] += 1
        with self.assertRaisesRegex(ValueError,'queue mismatch'):
            measure(data[0],(21,24),run)

    def test_tail_after_commit(self):
        case = flags(2,9) + ('--wire 1 --lifetime 16 --sequence-bits 3 --echo 8 '
                             '--echo-delay 1 --echo-count 3 --echo-policy paced --reset-budget 2').split()
        run = json.loads(test_model.invoke(INPUT,*case).stdout)
        recycle.check(run)
        self.assertFalse(residency.check(run,stores.jobs_from(INPUT,3))['mismatches'])
        self.assertGreater(run['echo']['saved'],run['transaction']['commit_cycle'])
        self.assertEqual(run['return_path']['quiet_cycle'],run['echo']['discarded'])

    def test_refill_tradeoff(self):
        changes = Counter()
        with (HERE/'pace.csv').open() as f:
            for row in csv.DictReader(f):
                cuts = tuple(int(row[k]) for k in ('reset_a','reset_b') if int(row[k]))
                base = replay(row['reserve_path'],cuts)
                paced = replay(row['paced_path'],cuts)
                for reads,key in [(base,'reserve_peak'),(paced,'paced_peak')]:
                    due,end,_ = peak(reads)
                    self.assertEqual(end-due,int(row[key]))
                    self.assertEqual(sum(t > (cuts[-1] if cuts else 0) and kind=='take'
                                         for _,t,kind in reads),32)
                saved = len(base)-len(paced)
                improved = int(row['paced_peak']) < int(row['reserve_peak'])
                changes[saved,improved] += 1
        self.assertEqual(changes,{(0,False):463,(0,True):105,(1,True):96,(2,True):72})

    def test_no_lookahead(self):
        shared = {}
        with (HERE/'pace.csv').open() as f:
            for row in csv.DictReader(f):
                cuts = [int(row[x]) for x in ('reset_a','reset_b') if int(row[x])]
                for t in range(19,32):
                    key = row['copies'],t,tuple(x for x in cuts if x<=t)
                    prefix = row['paced_path'][:t-18]
                    self.assertEqual(shared.setdefault(key,prefix),prefix)
