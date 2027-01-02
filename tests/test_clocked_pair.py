"""Check clocked pulse grants against direct timestamps and the full matrix schedule."""
import json
import subprocess
import unittest
from itertools import islice

import batch_pair
from clocked_pair import (PAGE, FULL, PATTERNS, abstract, capture, cost, experiment,
                          finish, predict, queries, run, sync)
from decision_work import check_prefix
from hybrid_grant import boundaries
from pulse_phase import pulses
from test_tile_forecast import rectangles, validate


class Clocked(unittest.TestCase):
    def test_deadlines(self):
        pairs,pause,space = list(boundaries())[2]
        job, = pairs.values()
        batch = dict.fromkeys(range(521),job)
        limits = {k:k for k in batch}
        fixed = capture(batch,pause,-1,3,matrix=True,drain=True)
        _,base,info = run({0:job},pause,space=space)
        requests = queries(info[0])
        seen = set()
        for pattern in (*PATTERNS,'00000001'):
            full = run(batch,pause,pattern,space=space)
            cut = run(batch,pause,pattern,limits,space=space)
            check_prefix(fixed,full[:2],cut[:2],limits)
            for limit in batch:
                ref,paid = predict(job[1],requests,cost(base[0]),pattern,limit)
                self.assertEqual(queries(cut[2][limit]),ref)
                self.assertEqual(cost(cut[1][limit]),paid)
                if ref and ref[-1][-1]>=0:
                    seen.add((ref[-1][-1],ref[-1][5]>=0))
            due = cost(full[1][0])
            self.assertEqual(full[1][0][-1][3],1)
            self.assertEqual(cut[0][due-1],fixed[due-1])
            self.assertEqual(cut[0][due],full[0][0])
            self.assertLess(finish(cut[0][due]),finish(cut[0][due-1]))
        self.assertEqual(seen,{(1,False),(2,False),(3,False),(3,True)})

    def test_layouts(self):
        pairs = dict(islice(rectangles(),60))
        pairs.update(islice(pulses(),100))
        sizes = {k:i%193 for i,k in enumerate(pairs)}
        for policy,ahead in enumerate((0,16,192)):
            ref,logs,info = abstract(pairs,4,8,1,FULL,sizes,policy,ahead)
            validate(pairs,4,0,ref)
            free,base,inputs = run(pairs,4,space=sizes,policy=policy,advance=ahead)
            self.assertEqual(ref,free)
            for lanes,reuse in ((1,0),(2,1),(4,0),(8,1)):
                pattern = '00101'
                rows,events,reports = run(pairs,4,pattern,FULL,lanes,reuse,sizes,policy,ahead)
                self.assertEqual(rows,ref)
                for k,(_,job) in pairs.items():
                    trace = queries(inputs[k])
                    expected,need = predict(job,trace,cost(base[k]),pattern,FULL,lanes,reuse)
                    self.assertEqual(reports[k][:12],info[k][:12])
                    self.assertEqual(queries(reports[k]),expected)
                    self.assertEqual(cost(events[k]),need)

    def test_nonpulse(self):
        for i,(pairs,pause,space) in enumerate(boundaries()):
            if i==2:
                continue
            k, = pairs
            for cap in (511,512,FULL):
                ref,logs,info = abstract(pairs,pause,8,1,cap,space)
                rows,events,reports = run(pairs,pause,'0'*63+'1',cap,space=space)
                self.assertEqual((rows,events),(ref,logs))
                self.assertEqual(reports[k],info[k][:12])
                self.assertEqual(queries(reports[k]),[])

    def test_invalid(self):
        a,b = next(iter(next(boundaries())[0].values()))
        for pattern in ('0','0x1','1'*65):
            with self.assertRaises(ValueError):
                run({},0,pattern)
            header = f'1\n0 0 7 1 1 1 1 1 1 1 1 1 3 2 3 512 2 16 57 8 1 {pattern}\n'
            out = subprocess.run([batch_pair.EXE,'--clocked-pair'],text=True,capture_output=True,
                                 input=header+batch_pair.request(a)+batch_pair.request(b))
            self.assertEqual(out.returncode,1)
            self.assertIn('response pattern',out.stderr)
        with self.assertRaises(ValueError):
            capture({},0,0,7,response='1')

    def test_replay(self):
        from drain_sweep import workloads
        pairs = dict(workloads())
        data = json.loads(PAGE.read_text().split('id="dataset" type="application/json">')[1].split('</script>')[0])
        for case,group in zip(data['cases'],data['records']):
            gain,pause,key,times,before,after = case
            k = (*key[:2],tuple(key[2]),*key[3:6],tuple(map(tuple,key[6])))
            for i,pattern in enumerate(PATTERNS):
                need = times[i+1]
                limits = {x:x for x in range(need+2)}
                jobs = dict.fromkeys(limits,pairs[k])
                rows,logs,info = run(jobs,pause,pattern,limits)
                for cap in limits:
                    predicted,spent = predict(pairs[k][1],group[0],times[1],pattern,cap)
                    self.assertEqual(queries(info[cap]),predicted)
                    self.assertEqual(cost(logs[cap]),spent)
                    self.assertEqual(finish(rows[cap]),before if cap<need else after)
                self.assertEqual([list(q) for q in queries(info[need])],group[i])

    def test_sweep(self):
        data = experiment(validate)
        self.assertEqual(data['pairs'],25200)
        saved,cuts,spent = data['stats'][0][:3]
        self.assertEqual((saved,spent,cuts),(40205,1738391,666))
        self.assertEqual([r[:2] for r in data['stats'][1:]],
                         [[37043,1077],[36368,1161],[35266,1282]])
        self.assertEqual(data['stats'][3][3:],[111635,675,161])
        sync(data)
