"""Cross-check causal policies by joining complete launch calendars."""
from dataclasses import replace
from itertools import combinations
import unittest

from examples.launch_study import capture, stimulus
from examples.preview_study import worlds, certificate, LEADS, study, fixture
from test_model import EXE, invoke
from test_regret import calendar
from verify.preview import solve


def vectors(job,stop):
    """Enumerate four launches without using the scheduler transition code."""
    found = []
    for grants in combinations(range(job.begin,stop),job.count):
        result = calendar(job,grants)
        if not result or result[0]>stop:
            continue
        # Reconstruct the presented request by due order, including holds.
        # Before the first different launch, request identity is equivalent
        # to slot identity because a slot has at most one outstanding read.
        offers = [-1]*(stop+1)
        free = job.begin
        for due,i in sorted((t+job.flight[t%len(job.flight)],t) for t in grants):
            free = max(free,due)
            while True:
                offers[free] = i
                free += 1
                if job.ready[(free-1)%len(job.ready)]=='1':
                    break
        found.append((result[0],grants,offers))
    return sorted(found)


def compatible(a,b,split):
    for x,y in zip(a[1],b[1]):
        if x!=y:
            first = min(x,y)
            return first>=split or a[2][:first+1]!=b[2][:first+1]
    return True


def possible(jobs,pools,lead,limit):
    """Choose one calendar per world with no conflicting decisions."""
    split = {}
    for i,j in combinations(range(len(jobs)),2):
        u,v = jobs[i],jobs[j]
        t = next((k for k in range(u.begin,u.begin+64)
                  if u.ready[k%64]!=v.ready[k%64]),None)
        split[i,j] = float('inf') if t is None else t-(64 if lead is None else lead)

    def extend(chosen):
        j = len(chosen)
        if j==len(pools):
            return True
        for p in pools[j]:
            if p[0]>pools[j][0][0]+limit:
                break
            if all(compatible(q,p,split[i,j]) for i,q in enumerate(chosen)):
                if extend(chosen+[p]):
                    return True
        return False
    return extend([])


class PreviewTests(unittest.TestCase):
    def test_complete_calendars(self):
        for case in range(60):
            jobs = worlds(case)
            slack,best,_ = solve(jobs)
            # Positive flight makes any launch at the deadline too late.
            # All better answers must lie within these feasible horizons.
            pools = [vectors(job,end+slack) for job,end in zip(jobs,best)]
            self.assertEqual(tuple(p[0][0] for p in pools),best)
            for lead in LEADS:
                cost = solve(jobs,lead)[0]
                self.assertTrue(possible(jobs,pools,lead,cost),(case,lead,cost))
                if cost:
                    self.assertFalse(possible(jobs,pools,lead,cost-1),(case,lead,cost))

    def test_leak(self):
        jobs = worlds(15)
        self.assertEqual(study(EXE,15)[0][10:],[2,2,2,2,2,0,0,0,0])
        _,_,paths = solve(jobs,5)
        runs = [capture(EXE,4,j.flight,j.ready,0,j.guard,j.bits,j.rotate,p)[2]
                for j,p in zip(jobs,paths)]
        certificate(jobs,runs,5)
        with self.assertRaisesRegex(ValueError,'identical observations'):
            certificate(jobs,runs,4)

    def test_invalid(self):
        jobs = worlds(0)
        for lead in (True,-1,65,1.5):
            with self.assertRaises(ValueError):
                solve(jobs,lead)
        for group in ([],jobs*5,[jobs[0],replace(jobs[1],bits=1)],
                      [jobs[0],replace(jobs[1],ready='1')]):
            with self.assertRaises(ValueError):
                solve(group)
        for index in (-1,120,True):
            with self.assertRaises(ValueError):
                worlds(index)

    def test_replay_capacity_after_reset(self):
        args = (4,(1,),'1',4,2,0,True)
        waits = tuple(range(7,519))
        _,terms,run = capture(EXE,*args,waits)
        self.assertEqual(terms[0][0],519)
        self.assertEqual(run['stats']['cycles'],527)
        raw,flags = stimulus(*args,waits+(519,))
        p = invoke(raw,*flags)
        self.assertEqual((p.returncode,p.stdout),(2,''))
        self.assertIn('512',p.stderr)

    def test_tree_rejects_missing_or_ambiguous_action(self):
        import subprocess
        job = worlds(15)[0]
        for edges in ([],['0 -1 1 I','0 -1 1 W'],['0 -1 1 B'],
                      ['0 -1 1 W'],['0 -1 0 I'],['0 -1 1 X']):
            raw = fixture(job,0,0,edges)
            p = subprocess.run([EXE.with_name('preview')],input=raw,text=True,
                               capture_output=True,timeout=10)
            self.assertEqual((p.returncode,p.stdout),(2,''))
