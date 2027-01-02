"""Prove trial order and completed decisions by independent byte-calendar replay."""
from functools import lru_cache
from itertools import islice
import subprocess
import unittest

import batch_pair
from arm_history import audit, capture, cost, order, run, workloads
from bounded_search import PAGE, encode, experiment, held_out, shifted
from test_batch_pair import fixed, model
from test_shape_sweep import choose


def checker(pairs,base,pause):
    left = {k[:2]:a for k,(a,b) in pairs.items()}
    right = {k[2:]:b for k,(a,b) in pairs.items()}

    @lru_cache(None)
    def prefix(key):
        return model(left[key],0,lambda i,t:fixed(t),drain=True)

    @lru_cache(None)
    def replay(key,t):
        return model(right[key],t+pause+1,lambda i,x:fixed(x),allow_retired=True,drain=True)

    for k,(a,b) in base.items():
        if a!=prefix(k[:2]) or b!=replay(k[2:],a[2]):
            raise AssertionError(('fixed',k))

    def check(config,result):
        count,reverse,_ = config
        rows,logs,info = result
        for k,(a,b) in rows.items():
            if b!=replay(k[2:],a[2]):
                raise AssertionError(('actual',k))
            hint,_,limit,_,target = info[k][12:17]
            expected = []
            if limit:
                first,_ = choose(hint,pause,0,2,*k[2:5])
                expected = list(range(first,fixed(hint)))
                if reverse:
                    expected.reverse()
                expected = expected[:count]
            accepted = -1
            log = logs[k]
            for index,t in enumerate(expected):
                if len(log)<=index or log[index][0]!=t:
                    raise AssertionError(('trial order',k,expected,log))
                outcome = log[index][3]
                if outcome==-1:
                    if cost(log)!=limit:
                        raise AssertionError(('cut',k))
                    break
                trial = replay(k[2:],t)
                normal = replay(k[2:],fixed(hint))
                safe = trial[2]<=normal[2] and trial[3]<=normal[3]
                if outcome!=int(safe):
                    raise AssertionError(('verdict',k,t,trial,normal))
                if safe:
                    accepted = t
                    break
            if len(log)!=(index+1 if expected else 0) or accepted!=target:
                raise AssertionError(('stop',k,log,target))
    return check


class Bounded(unittest.TestCase):
    def test_sweep(self):
        data = experiment(checker)
        self.assertEqual([x['count'] for x in data.values()],[8400,3600,1200])
        for x in data.values():
            ref,grouped,reverse,*rest = x['summaries']
            self.assertGreater(reverse['losses'],0)
            self.assertEqual(rest[-1]['losses'],0)
            self.assertGreater(rest[-1]['saved'],ref['saved'])
            self.assertEqual(rest[-2]['saved'],rest[-1]['saved'])
        self.assertEqual(data['Shifted']['summaries'][1]['losses'],1)
        self.assertIn('>'+encode(data)+'</script>',PAGE.read_text())

    def test_default(self):
        jobs,tags = order(dict(islice(workloads(),450)),'Mixed')
        args = jobs,0,tags,2,0,'0101'
        self.assertEqual(run(*args),run(*args,search=(5,0,0)))

    def test_conflicts(self):
        # Exercise stale predictions, confirmation and mid-query deadlines.
        jobs,tags = order(dict(islice(held_out(),96)),'Bursts')
        base = capture(jobs,11,-1,3,matrix=True,drain=True)
        validate = checker(jobs,base,11)
        for limit in range(1,6):
            for rev in (0,1):
                for fold in (0,1,2):
                    config = limit,rev,fold
                    result = run(jobs,11,tags,1,2,'01001',173,config)
                    validate(config,result)
                    self.assertEqual(len(list(audit(jobs,tags,1,2,base,result,173))),len(jobs))

    def test_rank_cost(self):
        # Preserve the first loss found on the shifted grid. In isolation
        # run A, B and C before A, so the second A still costs three probes.
        grid = list(shifted())
        jobs,tags = order(dict(grid[2868:2872]),'Cyclic')
        k = grid[2871][0]
        for mode in (0,1,2):
            rows,logs,info = run(jobs,2,tags,3,1,'1000',search=(5,0,mode))
            self.assertEqual(info[k][12:15],(236,19,216))
            self.assertEqual(logs[k][0][3],-1 if mode==1 else 1)
            self.assertEqual(max(rows[k][1][2:4]),394 if mode==1 else 386)

    def test_invalid(self):
        a,b = next(workloads())[1]
        for spec in ('0 0 1','6 0 1','1 -1 0','1 2 0','1 1 -1','1 1 3','bad'):
            wire = f'1\n3 1\n{spec}\n0 0 7 1 1 1 1 1 1 1 1 1 3 2 3 512 2 16 57 8 1 1 0 0\n'
            out = subprocess.run([batch_pair.EXE,'--search-pair'],text=True,capture_output=True,
                                 input=wire+batch_pair.request(a)+batch_pair.request(b))
            self.assertEqual(out.returncode,1)
            self.assertIn('search header' if spec=='bad' else 'search configuration',out.stderr)
        with self.assertRaises(ValueError):
            capture({},0,0,7,search=(1,0,1))
