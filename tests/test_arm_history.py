"""Check online decisions against independent calendars and explicit window replay."""
from functools import lru_cache
from itertools import islice
import random
import subprocess
import unittest

import batch_pair
from arm_history import PAGE, audit, capture, encode, experiment, run, workloads
from forecast_window import run as explicit
from test_batch_pair import fixed, model


def calendar_check(pairs):
    first = {k[:2]:a for k,(a,b) in pairs.items()}
    second = {k[2:]:b for k,(a,b) in pairs.items()}

    @lru_cache(None)
    def prefix(key):
        return model(first[key],0,lambda i,t:fixed(t),drain=True)

    @lru_cache(None)
    def suffix(key,start):
        return model(second[key],start,lambda i,t:fixed(t),allow_retired=True,drain=True)

    def validate(rows,pause):
        if rows.keys()!=pairs.keys():
            raise AssertionError('corpus changed')
        for key,(a,b) in rows.items():
            ref = prefix(key[:2])
            if not ref[9]+2<=a[2]<=ref[2] or a!=(*ref[:2],a[2],*ref[3:]):
                raise AssertionError(('prefix',key))
            if b!=suffix(key[2:],a[2]+pause+1):
                raise AssertionError(('suffix',key))
    return validate


class History(unittest.TestCase):
    def test_replacement(self):
        pairs = dict(islice(workloads(),6))
        tags = dict(zip(pairs,[0,255,0,3,255,0]))
        base = capture(pairs,2,-1,3,matrix=True,drain=True)
        for policy,expected in enumerate(([0,-1,255],[255,0,3])):
            trace = list(audit(pairs,tags,2,policy,base,run(pairs,2,tags,2,policy)))
            self.assertEqual([x['victim'] for x in trace[3:]],expected)
            self.assertEqual([x['probes'] for x in trace[:3]],[1,2,2])
            self.assertEqual(trace[2]['hint'],trace[0]['arm'])
            if policy:
                self.assertEqual(trace[3]['before'],[0,255])

    def test_confirmation(self):
        a,b,c = list(islice(workloads(),3))
        jobs = {(*k,i):job for i,(k,job) in enumerate([a,a,b,b,b,c,c,a,a,a])}
        tags = dict.fromkeys(jobs,0)
        base = capture(jobs,0,-1,3,matrix=True,drain=True)
        result = run(jobs,0,tags,1,2)
        trace = list(audit(jobs,tags,1,2,base,result))
        self.assertEqual([x['hint'] for x in trace],[-1,-1,236,-1,308,308,-1,226,-1,236])
        self.assertEqual(trace[2]['used'],0)
        # Evict a stable entry. Reinsertion requires two new observations.
        tags = dict(zip(jobs,[0,0,1,0,0,0,0,0,0,0]))
        result = run(jobs,0,tags,1,2)
        trace = list(audit(jobs,tags,1,2,base,result))
        self.assertEqual([x['hint'] for x in trace[:5]],[-1]*5)

    def test_prefix(self):
        jobs = dict(islice(workloads(),24))
        tags = {k:i%3 for i,k in enumerate(jobs)}
        partial = dict(list(jobs.items())[:13])
        full = run(jobs,11,tags,3,1)
        for ref,short in zip(full,run(partial,11,tags,3,1)):
            self.assertEqual({k:ref[k] for k in partial},short)
        # Change the live A while retaining the tag and B. The whole
        # speculative trace must remain identical up to the live guard.
        a,b,c = list(jobs.values())[:3]
        def forecast(job):
            _,logs,info = run({0:a,1:job},2,[7,7],1,0)
            return logs[1],info[1][:17],info[1][19:]
        self.assertEqual(forecast(a),forecast(b))
        self.assertEqual(forecast(a),forecast(c))

    def test_replay(self):
        rng = random.Random(322)
        pairs = dict(rng.sample(list(workloads()),240))
        validate = calendar_check(pairs)
        for pause,pattern,release in ((0,'1',0),(2,'00101',17),(11,'1000',217)):
            base = capture(pairs,pause,-1,3,matrix=True,drain=True)
            for slots in range(1,5):
                for policy in (0,1,2):
                    tags = {k:rng.randrange(5) for k in pairs}
                    actual = run(pairs,pause,tags,slots,policy,pattern,release)
                    validate(actual[0],pause)
                    trace = audit(pairs,tags,slots,policy,base,actual,release)
                    windows = {k:(x['hint'],release+x['probes']) for k,x in zip(pairs,trace)}
                    rows,logs,info = explicit(pairs,pause,windows,pattern)
                    self.assertEqual(actual[:2],(rows,logs))
                    for k,v in actual[2].items():
                        self.assertEqual(v[:19]+v[21:],info[k])

    def test_late(self):
        pairs = dict(islice(workloads(),12))
        tags = dict.fromkeys(pairs,255)
        base = capture(pairs,0,-1,3,matrix=True,drain=True)
        result = run(pairs,0,tags,1,1,release=999999)
        trace = list(audit(pairs,tags,1,1,base,result,999999))
        self.assertEqual(result[0],base)
        self.assertFalse(any(x['work'] for x in trace))
        self.assertEqual([x['hint'] for x in trace],[-1]+[x['arm'] for x in trace[:-1]])

    def test_invalid(self):
        a,b = next(workloads())[1]
        def reject(header,tag,release,error):
            wire = f'1\n{header}\n0 0 7 1 1 1 1 1 1 1 1 1 3 2 3 512 2 16 57 8 1 1 {tag} {release}\n'
            out = subprocess.run([batch_pair.EXE,'--history-pair'],text=True,capture_output=True,
                                 input=wire+batch_pair.request(a)+batch_pair.request(b))
            self.assertEqual(out.returncode,1)
            self.assertIn('history '+error,out.stderr)
        reject('x',0,0,'header')
        for header in ('0 0','5 0','1 -1','2 3'):
            reject(header,0,0,'configuration')
        for tag in (-1,256):
            reject('1 0',tag,0,'tag')
        for release in (-1,1000000,2147483647):
            reject('1 1',0,release,'release')
        with self.assertRaises(ValueError):
            capture({},0,0,7,history=(2,0))

    def test_sweep(self):
        records = experiment(calendar_check(dict(workloads())))
        self.assertEqual([r['misses'] for r in records[:3]],[8400,8400,3])
        self.assertEqual([r['stale'] for r in records[12:15]],[8399]*3)
        self.assertEqual(records[14]['wasted'],records[14]['work'])
        self.assertEqual((records[15]['work'],records[15]['skipped']),(0,8399))
        self.assertEqual(records[-1]['stale'],2099)
        self.assertLess(records[-1]['saved'],records[-2]['saved'])
        self.assertIn('>'+encode(records)+'</script>',PAGE.read_text())
