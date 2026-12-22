"""Independent enumeration of absolute issue times, including deliberate idle."""
from copy import deepcopy
from itertools import combinations, product
import csv
import unittest

import test_model
from examples.launch_study import HERE, capture, solve, stimulus
from verify import residency, stores
from verify.launch import Job, bounds, plan

EXE = test_model.EXE


def schedule(job,times):
    # With a fixed issue vector, sort the whole batch by due time and age.
    due = [i+job.flight[i%len(job.flight)] for i in times]
    accept = [0]*len(times)
    free = job.begin
    for j in sorted(range(len(times)),key=lambda j: (due[j],j)):
        t = max(free,due[j])
        while job.ready[t%len(job.ready)]=='0':
            t += 1
        accept[j] = t
        free = t+1
    release = [job.begin]*2
    past = [[t for s,t in job.history if s==slot] for slot in range(2)]
    previous = job.history[-1][0] if job.history else 1
    collected = []
    for j,t in enumerate(times):
        for s in ((1-previous,previous) if job.rotate else (0,1)):
            if release[s]>t:
                continue
            depth = 1<<job.bits
            if len(past[s])>=depth and past[s][-depth]+job.guard>t:
                continue
            previous = s
            past[s].append(accept[j])
            release[s] = max(accept[j],collected[-1]+1 if j else 0)
            collected.append(release[s])
            break
        else:
            return None
    return times,sorted(accept),collected


class LaunchTests(unittest.TestCase):
    def test_all_short_grant_vectors(self):
        for flight,mask,g,b,r,h in product(((1,4),(3,1,2)),('1','10'),(2,4),(0,1),
                                            (False,True),((),((0,8),(1,6)))):
            job = Job(9,4,flight,mask,g,b,r,h)
            lower = bounds(job)
            best = 28
            # Positive flight requires every grant before the end edge.
            for times in combinations(range(job.begin,27),4):
                actual = schedule(job,times)
                if actual is None:
                    continue
                for column,observed in zip(lower,actual):
                    self.assertTrue(all(x<=y for x,y in zip(column,observed)),(job,times))
                best = min(best,actual[2][-1])
            self.assertLessEqual(best,27)
            self.assertEqual(plan(job,27)[0],best)
            with self.assertRaises(ValueError):
                plan(job,best-1)

    def test_reversal_and_clock_phase(self):
        row,a,b = solve(EXE,32,(1,4),'1',0,2,0,True)
        self.assertEqual(row[8:11],[114,84,84])
        self.assertEqual([i for i,t,c,s in a[:3]],[17,18,22])
        self.assertEqual(a[1],(18,19,22,1))
        self.assertEqual(b[3][:3],(24,25,25))
        self.assertEqual(row[11].split(),[str(i) for i in range(23,80,2)])

    def test_buffer_flush_and_slack(self):
        row,a,b = solve(EXE,8,(2,6,1),'1',10,2,1,False)
        self.assertEqual(row[6:12],[4,1,43,29,30,'16 19 22 25'])
        self.assertEqual((a[1][:3],b[1][:3]),((16,22,22),(17,18,18)))

    def test_constant_and_capacity(self):
        row,greedy,best = solve(EXE,8,(1,1),'1',0,2,0,False)
        self.assertEqual(row[8:12],[19,19,19,''])
        self.assertEqual(greedy,best)
        job = Job(9,4,(1,4),'1',8,0,True,((0,8),(1,6)))
        self.assertEqual(bounds(job)[0][:2],[14,16])

    def test_invalid_deferrals(self):
        raw,flags = stimulus(8,(1,4),'1',0,2,0,True)
        for clocks in ('','-1','5,5','6,5','5,','0','7','5,300',','.join(map(str,range(513)))):
            proc = test_model.invoke(raw,*flags,'--defer-issue',clocks)
            self.assertEqual((proc.returncode,proc.stdout),(2,''),clocks)
        proc = test_model.invoke(raw,*flags[:-4],'--defer-issue','5')
        self.assertEqual((proc.returncode,proc.stdout),(2,''))

    def test_audit_corruption(self):
        case = (8,(1,4),'1',0,2,0,True,(11,))
        _,_,run = capture(EXE,*case)
        jobs = stores.jobs_from(stimulus(*case)[0],2)
        for clocks in ([True],[11.0],[],[7,11],[11,11],[5],[11,12,100]):
            with self.assertRaises(ValueError):
                residency.check(dict(run,defer_issue=clocks),jobs)
        bad = deepcopy(run)
        next(e for e in bad['issue_audit'] if e[0]==11)[-1] = 'credit'
        with self.assertRaises(ValueError):
            residency.check(bad,jobs)

    def test_grid(self):
        with (HERE/'launch.csv').open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows),432)
        self.assertEqual(sum(int(r['optimal'])<int(r['greedy']) for r in rows),284)
        self.assertEqual(sum(r['optimal']==r['bound'] for r in rows),401)
        self.assertEqual(sum(int(r['flushed']) for r in rows),64)
        for row in rows:
            self.assertLessEqual(int(row['bound']),int(row['optimal']))
            self.assertLessEqual(int(row['optimal']),int(row['greedy']))
