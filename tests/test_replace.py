"""Splice independent service calendars and compare the visible result at each edge."""
import csv
from pathlib import Path
import json
import random
import unittest

from test_model import encode, invoke, operands
from test_stream import oracle, sample


def calendar(job, start, gen, size, order, cache, width, space, holds, read, write, commit, *, deny=None, caps=None, dual=False, priority=False, **local):
    def rotate(mask):
        n = start % len(mask)
        return mask[n:]+mask[:n]

    if 'response_ready' in local:
        local['response_ready'] = rotate(local['response_ready'])
    result, origins, trace, _ = oracle(*job,size,order,cache,width,space,holds,
                                       rotate(read),rotate(write),-1,
                                       None if deny is None else deny-start,caps,dual,priority,**local)
    pending = 0
    for f in trace:
        if f['panel']=='C' and f['ready']:
            pending += len(f['data'])//2
        if 'response' in f:
            f['response']['issued'] += start
        f['cycle'] += start
        f.update(generation=gen, pending=pending, visible=-1)
    while True:
        tick = start+len(trace)
        ready = commit[tick % len(commit)] == '1'
        f = sample(tick,'commit')
        f.update(generation=gen, pending=0 if ready else pending,
                 visible=gen if ready else -1, valid=True, panel='K', ready=ready)
        trace.append(f)
        if ready:
            return result, origins, trace


class ReplacementTests(unittest.TestCase):
    def compare(self, old, new, reset, size=2, order='snake', cache=2, width=3,
                space=10, holds=1, read='10000', write='001', commit='00001'):
        opts = size,order,cache,width,space,holds,read,write,commit
        out, origins, expected = calendar(old,0,0,*opts)
        generation = int(reset < len(expected))
        discarded = 0
        if generation:
            discarded = expected[reset-1]['pending'] if reset else 0
            out, origins, suffix = calendar(new,reset+1,1,*opts)
            abort = dict(sample(reset,'reset'),generation=0,pending=0,visible=-1)
            expected = expected[:reset]+[abort]+suffix
        flags = ['--resume','1','--replace','1','--reset-at',str(reset),
                 '--trace','1','--size',str(size),'--order',order,'--cache',str(cache),
                 '--bandwidth',str(width),'--stage',str(space),'--stalls',str(holds),
                 '--read-ready',read,'--write-ready',write,'--commit-ready',commit]
        proc = invoke(encode(*old)+encode(*new), *flags)
        self.assertEqual(proc.returncode,0,proc.stderr)
        actual = json.loads(proc.stdout)
        self.assertEqual(len(actual['trace']),len(expected))
        for got, ref in zip(actual['trace'],expected):
            self.assertEqual(got,ref,f"clock {ref['cycle']}")
        self.assertEqual(actual['c'],out)
        self.assertEqual(actual['origins'],origins)
        committed = 4*len(out)*len(out[0])
        self.assertEqual(actual['transaction'],dict(generation=generation,commit_ready=commit,
                         commit_cycle=len(expected)-1,discarded_bytes=discarded,
                         committed_bytes=committed))
        stats = actual['stats']
        self.assertEqual(stats['write_bytes'], discarded+committed)
        self.assertEqual(stats['cycles'],len(expected))
        self.assertEqual(stats['resets'],generation)
        self.assertEqual(stats['blocked'],sum(f['valid'] and not f['ready'] for f in expected))
        return actual

    def test_every_cut(self):
        rng = random.Random(608)
        old, new = operands(2,5,4,rng), operands(3,2,1,rng)
        normal = self.compare(old,new,1000)['trace']
        self.assertEqual(len(normal),100)
        self.assertEqual({f['phase'] for f in normal},
                         {'mac','stall','load','drain','store','commit'})
        folder = Path(__file__).resolve().parents[1]/'examples'
        self.assertEqual((folder/'replacement.txt').read_text(),encode(*old)+encode(*new))
        with (folder/'recovery.csv').open() as fp:
            rows = list(csv.reader(fp))[1:]
        self.assertEqual(len(rows),101)
        for clock in range(len(normal)+1):
            with self.subTest(clock=clock):
                run = self.compare(old,new,clock)
                tx = run['transaction']
                row = [clock,normal[clock]['phase'] if clock<100 else 'complete',
                       tx['discarded_bytes'],tx['generation'],tx['commit_cycle'],
                       tx['committed_bytes'],run['stats']['write_bytes'],
                       tx['commit_cycle']-clock if clock<100 else '']
                self.assertEqual(rows[clock],list(map(str,row)))

    def test_random_shape_changes(self):
        for seed in range(80):
            with self.subTest(seed=seed):
                rng = random.Random(1730+seed)
                def job():
                    return operands(*(rng.randint(1,7) for _ in range(3)),rng)
                def mask():
                    return '0'*rng.randrange(5)+'1'+'0'*rng.randrange(4)
                old, new = job(),job()
                opts = (rng.randint(1,5),rng.choice(['row','snake','col']),rng.randint(2,5),
                        rng.choice([1,2,3,7,65536]),rng.choice([0,3,12,4096]),
                        seed%2,mask(),mask(),mask())
                reset = rng.randrange(len(calendar(old,0,0,*opts)[2]))
                self.compare(old,new,reset,*opts)

    def test_last_byte_and_commit_race(self):
        jobs = ([[-128]],[[127]]), ([[3]],[[4]])
        for clock, discarded, gen in [(4,3,1),(5,4,1),(6,0,0)]:
            tx = self.compare(*jobs,clock,read='1',write='1',commit='1')['transaction']
            self.assertEqual((tx['discarded_bytes'],tx['generation']),(discarded,gen))

    def test_reject_bad_jobs(self):
        one = '1 1 1 -1 4\n'
        base = '--resume 1 --replace 1 --reset-at 0'
        for data, options in [(one,base),(one*3,base),(one+'1 1 1 255 1',base),
                              (one*2,base+' --path 0'),(one*2,base+' --commit-ready 0'),
                              (one,'--resume 1 --commit-ready 1'),
                              (one*2,'--resume 1 --replace 1'),(one*2,'--replace 1 --reset-at 0')]:
            proc = invoke(data,*options.split())
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
