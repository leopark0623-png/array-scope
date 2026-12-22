"""Cross-check pre-issue observations, wire attribution and matched timing."""
from collections import Counter
from copy import deepcopy
import csv
import json
import unittest

import test_model
from examples.issue_study import HERE, FIELDS, capture, compare, ledger, burst_input
from examples.series_study import INPUT, flags
from verify import residency, stores

EXE = test_model.EXE


class IssueTests(unittest.TestCase):
    def test_observation_only(self):
        raw,args = burst_input(1,9,(26,),'paced')
        _,run = capture(EXE,9,(26,),'paced')
        self.assertTrue(run.pop('issue_audit'))
        self.assertEqual(json.loads(test_model.invoke(raw,*args).stdout),run)
        for flag in ('--wire','--trace','--inspect'):
            bad = args.copy()
            bad[bad.index(flag)+1] = '0'
            proc = test_model.invoke(raw,*bad,'--audit-issue','1')
            self.assertEqual((proc.returncode,proc.stdout),(2,''))

    def test_corruption(self):
        raw,_ = burst_input(1,9,(26,),'paced')
        jobs = stores.jobs_from(raw,3)
        _,run = capture(EXE,9,(26,),'paced')
        rows = run['issue_audit']
        for i in range(6):
            bad = deepcopy(rows)
            bad[0][i] = 'credit' if i==5 else bad[0][i]+1
            with self.assertRaises(ValueError):
                residency.check(dict(run,issue_audit=bad),jobs)
        for bad in (None, rows[1:], rows[:-1], rows+rows[:1],
                    [[*rows[0][:4],False,'issue']]+rows[1:]):
            with self.assertRaises(ValueError):
                residency.check(dict(run,issue_audit=bad),jobs)
        with self.assertRaises(ValueError):
            ledger(dict(run,wire=[e for e in run['wire'] if e[:2]!=[75,'take']]))

    def test_each_block_cause(self):
        raw,args = burst_input(1,9,(),'paced')
        for data,argv,n,reason in [
                (INPUT,flags(1,64)+['--wire','1'],3,'tag'),
                (raw,args+['--stalls','1'],2,'barrier'),
                (raw,args,2,'credit'),
                (raw,args[:args.index('--sequence-bits')+1]+['2']+
                 args[args.index('--sequence-bits')+2:],2,'reuse')]:
            run = json.loads(test_model.invoke(data,*argv,'--audit-issue','1').stdout)
            jobs = stores.jobs_from(data,n)
            self.assertFalse(residency.check(run,jobs)['mismatches'])
            blocked = next(r for r in run['issue_audit'] if r[-1]==reason)
            blocked[-1] = 'issue'
            with self.assertRaises(ValueError):
                residency.check(run,jobs)

    def test_cancelled_at_same_edge(self):
        row,a,b = compare(EXE,9,(26,))
        self.assertEqual(row[-2:],[78,78])
        self.assertEqual(a[1,3].record(),[20,0,0,1,10,31,'drop',''])
        self.assertEqual(b[1,3].record(),[20,0,4,1,6,31,'drop','CCCC'])
        self.assertEqual(b[1,4].record(),[21,4,0,1,6,32,'drop',''])
        self.assertEqual(sum(g==2 for g,q in b),32)

    def test_prevented_is_unmatched(self):
        row,a,b = compare(EXE,9,(21,24))
        self.assertEqual(a[1,3].action,'drop')
        self.assertNotIn((1,3),b)
        self.assertEqual(row[4:6],[1,0])
        self.assertEqual(row[3],len(b))

    def test_sequence_pressure(self):
        for bits,cycles,reuse,credits in [(0,233,181,0),(1,131,75,4),(2,79,19,8),(3,61,0,8)]:
            reads,run = capture(EXE,9,(),'paced',bits)
            self.assertEqual(run['stats']['cycles'],cycles)
            self.assertEqual(Counter(e[-1] for e in run['issue_audit']),
                             Counter(issue=32,reuse=reuse,credit=credits))
            self.assertEqual(sum(len(r.blocks) for r in reads.values()),reuse+credits)
        _,a,b = compare(EXE,9,(),2)
        self.assertEqual(a[1,9].record(),[26,8,0,1,1,36,'take',''])
        self.assertEqual(b[1,9].record(),[26,8,3,1,0,38,'take','SSS'])

    def test_controls(self):
        for count,cuts,policy,bits in [(2,(),'paced',3),(9,(24,21),'paced',3),
                                       (9,(),'paced',4),(9,(),'other',2)]:
            with self.assertRaises(ValueError):
                capture(EXE,count,cuts,policy,bits)

    def test_paired_totals(self):
        with (HERE/'issue.csv').open() as f:
            reader = csv.DictReader(f)
            self.assertEqual(reader.fieldnames,FIELDS)
            rows = [list(map(int,row.values())) for row in reader]
        self.assertEqual(len({tuple(r[:3]) for r in rows}),736)
        self.assertEqual([sum(col) for col in zip(*rows)][3:13],
                         [26978,240,0,250,0,0,0,546,0,14])
        self.assertEqual(sum(r[13]>r[14] for r in rows),128)
        for r in rows:
            self.assertEqual(r[-1],r[-2])
            if r[13]>r[14]:
                self.assertGreater(r[4],0)

    def test_reuse_after_reset(self):
        row,a,b = compare(EXE,9,(22,),1)
        self.assertEqual(row[-2:],[146,144])
        self.assertEqual(row[6:13],[0,0,0,8,2,8,0])
        self.assertEqual((a[1,3].issue,a[1,3].end,a[1,3].action),(21,31,'drop'))
        self.assertNotIn((1,3),b)
        self.assertEqual((a[2,3].issue,b[2,3].issue),(44,42))
        self.assertEqual((a[2,31].end,b[2,31].end),(143,141))
        for policy,key in [('reserve2',[0,1,1]),('paced',[0,1,0])]:
            reads,run = capture(EXE,9,(22,),policy,1)
            self.assertEqual(run['c'],[[-77441]])
            t = reads[2,3].issue
            self.assertIn([t,'issue',*key,[]],run['wire'])

    def test_width_summary(self):
        with (HERE/'issue-width.csv').open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([int(r['bits']) for r in rows],list(range(4)))
        self.assertEqual([int(r['faster']) for r in rows],[0,5,0,0])
        for col,total in [('matched',104838),('shorter_response',449),
                          ('shorter_early',0),('shorter_late',4),('slower',0)]:
            self.assertEqual(sum(int(r[col]) for r in rows),total)
