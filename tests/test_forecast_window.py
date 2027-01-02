"""Forecast timing, stale hints, fixed-grid fallback and independent calendar checks."""
import subprocess
import unittest
from functools import lru_cache
from itertools import islice

import batch_pair
from clocked_pair import run as unrestricted
from test_batch_pair import fixed, model
from test_tile_forecast import validate
from forecast_window import (PATTERNS, capture, compact, cost, experiment,
                         finish, run, score, shift, sync, train, workloads)


class Window(unittest.TestCase):
    def test_calibration(self):
        hints = train()
        self.assertEqual(hints,{(2,2):236,(3,4):308,(2,0):226})
        for k,(a,_) in islice(workloads(),3):
            row = model(a,0,lambda i,t:fixed(t),drain=True)
            self.assertEqual(hints[k[:2]],row[9]+2)

    def test_stale(self):
        # Change the previous timestamp while keeping live data fixed.
        # Recompute the entire second stream on its absolute calendar.
        samples = list(islice(workloads(),48))
        arms = train()
        pairs,windows = {},{}
        for i,(k,job) in enumerate(samples):
            for d in range(-10,11):
                pairs[i,d] = job
                windows[i,d] = (arms[k[:2]]+d,0)
        rows,logs,info = run(pairs,2,windows,'1000')
        fixed_rows = capture(pairs,2,-1,3,matrix=True,drain=True)
        @lru_cache(None)
        def replay(i,t):
            return model(samples[i][1][1],t+3,lambda g,x:fixed(x),allow_retired=True,drain=True)
        events = set()
        for key,(left,right) in rows.items():
            i,d = key
            base,standard = fixed_rows[key]
            hint,start,limit,ready,target,arm,used = info[key][12:19]
            self.assertEqual(arm,base[9]+2)
            self.assertEqual(hint,arm+d)
            if target>=0:
                self.assertEqual(ready,start+cost(logs[key])+1)
                self.assertLessEqual(ready,hint)
                self.assertLess(target,fixed(hint))
                self.assertGreaterEqual(target,hint)
            valid = arm<=target<fixed(arm)
            self.assertEqual(used,int(valid))
            if d and target>=0:
                events.add('used' if valid else 'too early' if target<arm else 'too late')
            t = target if valid else fixed(arm)
            self.assertEqual(left,(*base[:2],t,*base[3:]))
            self.assertEqual(right,replay(i,t))
            self.assertLessEqual(right[2],standard[2])
            self.assertLessEqual(right[3],standard[3])
        self.assertEqual(events,{'used','too early','too late'})

    def test_no_history(self):
        jobs = dict(islice(workloads(),120))
        baseline = capture(jobs,0,-1,3,matrix=True,drain=True)
        for hint,release in ((-1,0),(236,220),(236,221),(236,1000000)):
            rows,logs,info = run(jobs,0,dict.fromkeys(jobs,(hint,release)))
            self.assertEqual(rows,baseline)
            self.assertFalse(any(logs.values()))
            for v in info.values():
                self.assertEqual(v[14:17],(0,-1,-1))

    def test_release(self):
        key = (3,4,(2,1,2),'10000','10','0'*40+'11',((1,1,1),(1,1,1)))
        job = dict(workloads())[key]
        jobs = dict.fromkeys(range(321),job)
        windows = {k:(308,k) for k in jobs}
        for pat in PATTERNS:
            rows,logs,info = run(jobs,2,windows,pat)
            for offset in range(len(pat)):
                ref,full,_ = unrestricted({0:job},2,shift(pat,offset))
                need = cost(full[0])
                for r in range(offset,321,len(pat)):
                    n = max(0,308-r-17)
                    self.assertEqual(cost(logs[r]),min(need,n))
                    self.assertEqual(info[r][18],int(need<=n))
                    self.assertEqual(finish(rows[r]),419 if need<=n else 502)
                    if need<=n:
                        self.assertEqual(rows[r],ref[0])
            if pat=='1':
                self.assertEqual(info[17][12:19],(308,33,274,308,311,308,1))
                self.assertEqual(info[18][15:17],(-1,-1))
                for cap in (273,274):
                    result = run({0:job},2,{0:(308,0)},pat,cap)
                    self.assertEqual(finish(result[0][0]),502 if cap==273 else 419)

    def test_invalid(self):
        a,b = next(workloads())[1]
        for hint,release in ((-2,0),(1000001,0),(4,-1),(4,1000001)):
            header = f'1\n0 0 7 1 1 1 1 1 1 1 1 1 3 2 3 512 2 16 57 8 1 1 {hint} {release}\n'
            out = subprocess.run([batch_pair.EXE,'--window-pair'],text=True,capture_output=True,
                                 input=header+batch_pair.request(a)+batch_pair.request(b))
            self.assertEqual(out.returncode,1)
            self.assertIn('forecast window',out.stderr)
        with self.assertRaises(ValueError):
            capture({},0,0,7,windows={})
        with self.assertRaises(ValueError):
            run({0:(a,b)},0,{0:(1,False)})

    def test_sweep(self):
        data = experiment(validate)
        self.assertEqual(data['pairs'],25200)
        self.assertEqual(data['separate'],[37043,35266])
        self.assertEqual(score(data,0,0),[15693,1288,3639])
        self.assertEqual(score(data,1,0),[15015,1228,3715])
        for i,g in enumerate(compact(data)['bins']):
            for r in range(321):
                bins = g[r%len(g)]
                saved = sum(s for last,n,s,w in bins if last>=r)
                wins = sum(w for last,n,s,w in bins if last>=r)
                missed = sum(n for last,n,s,w in bins if last<r)
                self.assertEqual([saved,wins,missed],score(data,i,r))
        sync(data)
