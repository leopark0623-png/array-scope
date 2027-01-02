"""Compare finite budgets, alternate schedules and all saved witnesses."""
from itertools import islice
import subprocess
import unittest

import batch_pair
from decision_work import check_prefix
from hybrid_grant import boundaries
from pulse_phase import (FULL, LANES, capture, cost, experiment, finish, priced,
                         pulses, run, sync, units)
from test_tile_forecast import rectangles, validate


class Phase(unittest.TestCase):
    def test_old_boundaries(self):
        expected = [(512,512,610),(512,512,370),(318,310,431),(684,684,634)]
        for (jobs,pause,space),(cold,warm,end) in zip(boundaries(),expected):
            k, = jobs
            for r,need in enumerate((cold,warm)):
                rows,logs,report = run(jobs,pause,8,r,FULL,space)
                self.assertEqual(cost(logs[k]),need)
                for cap in (need-1,need,512):
                    limited = run(jobs,pause,8,r,cap,space)
                    self.assertEqual(cost(limited[1][k]),min(need,cap))
                    if cap==512:
                        self.assertEqual(finish(limited[0][k]),end)
                    self.assertEqual(limited[1][k][-1][3]<0,cap<need)

    def test_cutoff(self):
        jobs,pause,space = list(boundaries())[2]
        job, = jobs.values()
        pairs = dict.fromkeys(range(521),job)
        limits = {k:k for k in pairs}
        fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
        for r in (0,1):
            for lanes in LANES:
                full = run(pairs,pause,lanes,r,FULL,space)
                cut = run(pairs,pause,lanes,r,limits,space)
                check_prefix(fixed,full[:2],cut[:2],limits)
                for k,v in cut[2].items():
                    mask,fold,local,writes = v[12:]
                    self.assertEqual(v[11],mask+fold+local)
                    self.assertLessEqual(writes,fold+local)
                    self.assertLessEqual(v[1]+v[6]+v[7]+units(v[8],v[12:],lanes,r),k)

    def test_schedules(self):
        pairs = dict(islice(rectangles(),120))
        pairs.update(islice(pulses(),128))
        sizes = {k:i%193 for i,k in enumerate(pairs)}
        for policy,ahead in enumerate((0,16,192)):
            base,logs,reports = priced(pairs,4,policy,limit=FULL,space=sizes,advance=ahead)
            for r in (0,1):
                for lanes in LANES:
                    rows,traces,info = run(pairs,4,lanes,r,FULL,sizes,policy,ahead)
                    self.assertEqual(rows,base)
                    for k,v in info.items():
                        self.assertEqual(v[:12],reports[k])
                        self.assertEqual(cost(traces[k]),units(cost(logs[k]),v[12:],lanes,r))
                        if not r:
                            self.assertEqual(v[14:],(0,0))

    def test_invalid(self):
        a,b = next(iter(next(boundaries())[0].values()))
        for lanes,reuse in ((-1,0),(0,1),(3,1),(16,0),(8,2),(4,-1)):
            header = f'1\n0 0 7 1 1 1 1 1 1 1 1 1 3 2 3 512 2 16 57 {lanes} {reuse}\n'
            out = subprocess.run([batch_pair.EXE,'--phase-pair'],text=True,capture_output=True,
                                 input=header+batch_pair.request(a)+batch_pair.request(b))
            self.assertEqual(out.returncode,1)
            self.assertIn('phase descriptor',out.stderr)
        for opt in ({'late':False},{'late':True,'prices':(1,1,1)}):
            with self.assertRaises(ValueError):
                capture({},0,0,7,phase=(8,1),**opt)

    def test_replays(self):
        import json
        from pulse_phase import PAGE, workloads, holdout, fresh, mixed
        data = json.loads(PAGE.read_text().split('id="dataset" type="application/json">')[1].split('</script>')[0])
        for source,g in zip((workloads,holdout,fresh,mixed,pulses),data):
            jobs = dict(source())
            for lanes,twins in zip(LANES,g['cases']):
                for case in twins:
                    if case is None:
                        continue
                    gain,pause,k,a,b,end,fixed = case
                    key = (*k[:2],tuple(k[2]),*k[3:6],tuple(map(tuple,k[6])))
                    pairs = {key:jobs[key]}
                    for r,due in enumerate((a,b)):
                        full = run(pairs,pause,lanes,r,FULL)
                        validate(pairs,pause,0,full[0])
                        self.assertEqual(cost(full[1][key]),due)
                        self.assertEqual(finish(full[0][key]),end)
                        rows,logs,info = run(pairs,pause,lanes,r)
                        self.assertEqual(finish(rows[key]),fixed if due>512 else end)
                        self.assertEqual(cost(logs[key]),min(512,due))

    def test_sweep(self):
        data = experiment(validate)
        self.assertEqual([g['pairs'] for g in data],[25200,1200,1200,1200,1200])
        self.assertEqual(data[0]['stats'][3][0][:3],[39493,1782324,766])
        self.assertEqual(data[0]['stats'][3][1][:3],[40205,1738391,666])
        self.assertEqual(data[0]['traffic'][1],[127350,14881,50321,59616])
        for g in data:
            for j,twins in enumerate(g['cases']):
                for i,case in enumerate(twins):
                    if case is None:
                        self.assertEqual(g['stats'][j][1-i][3],0)
                        continue
                    gain,pause,k,a,b,end,fixed = case
                    self.assertEqual(fixed-end,gain)
                    self.assertEqual(i,int(a<=512))
                    self.assertNotEqual(a<=512,b<=512)
                    self.assertGreater(g['stats'][j][1-i][3],0)
        sync(data)
