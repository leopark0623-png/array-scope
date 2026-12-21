"""Separate service calendars, fixed-address input replay and signed dot products."""
from copy import deepcopy
import csv
import json
from pathlib import Path
import random
import unittest

from test_model import encode, invoke, operands
from test_stream import oracle
from verify import recycle, residency


def fixture(name):
    path = Path(__file__).resolve().parents[1]/'examples'/(name+'.txt')
    rows = [list(map(int,s.split())) for s in path.read_text().splitlines()]
    m = rows[0][0]
    return rows[1:m+1],rows[m+1:]


class CopyTests(unittest.TestCase):
    def compare(self, job, d, width, space, rate, policy, read='1', write='1', holds=0):
        reuse = policy != 'fixed'
        order = policy if reuse else 'defer'
        options = (f'--resume 1 --order snake --size {d} --bandwidth {width} --stage {space} '
                   f'--copy-width {rate} --copy-order {order} --recycle {int(reuse)} '
                   f'--read-ready {read} --write-ready {write} --stalls {holds}')
        proc = invoke(encode(*job), *options.split(), '--trace','1','--inspect','1','--tap','1')
        self.assertEqual(proc.returncode,0,proc.stderr)
        run = json.loads(proc.stdout)
        c, origins, log, stats = oracle(*job,d,'snake',2,width,space,holds,read,write,-1,
                                        recycle=reuse,copy_width=rate,copy_order=order)
        self.assertEqual(run['origins'],origins)
        self.assertEqual(run['c'],c)
        self.assertEqual(run['stats'],stats)
        self.assertEqual(len(run['trace']),len(log))
        for got, ref in zip(run['trace'],log):
            self.assertEqual(got,ref)
        self.assertEqual(run['copy']['bytes']+run['copy']['direct'],stats['prefetched'])
        self.assertEqual(run['copy']['order'],order)
        self.assertEqual(run['copy']['width'],rate)
        self.assertEqual(residency.check(run,[job])['mismatches'],[])
        recycle.check(run)
        return run

    def test_same_bytes_different_port_schedule(self):
        r,w = [''.join('0' if i in slots else '1' for i in range(62))
               for slots in ((1,56),(16,19))]
        for job,d,bw,stage,rate,rm,wm,cycles in [
            ('scale-24x16x24',8,2,20,2,r,w,[2044,2044,1984,1984]),
            ('scale-24x16x24',8,2,20,4,r,w,[2044,2025,1984,1984]),
            ('scale-24x16x24',8,2,20,2,'1','1',[1982,1982,1926,1926]),
            ('recycle-loss',2,2,0,1,'000111','1',[36,40,40,40])]:
            for policy,expected in zip(('fixed','first','defer','idle'),cycles):
                run = self.compare(fixture(job),d,bw,stage,rate,policy,rm,wm)
                self.assertEqual(run['stats']['cycles'],expected)

    def test_exposed_copy_and_mutations(self):
        for policy,expected in [('first',(32,1)),('defer',(33,3)),('idle',(32,2))]:
            run = self.compare(fixture('copy-tail'),3,8,8,1,policy)
            self.assertEqual((run['stats']['cycles'],run['copy']['exposed']),expected)
        for mutation,reason in [('offset','wrong copy interval'),('data','wrong copy data'),
                                ('conflict','slot conflict'),('drop','incomplete prefix')]:
            bad = deepcopy(run)
            movements = [f for f in bad['trace'] if 'copy' in f]
            if mutation == 'conflict':
                bad['trace'][10]['copy'] = movements[0]['copy']
            elif mutation == 'drop':
                del movements[-1]['copy']
            else:
                movements[0]['copy'][mutation] = 'ff' if mutation=='data' else 1
            with self.assertRaisesRegex(ValueError,reason):
                recycle.check(bad)

    def test_clipped_holds_and_drain(self):
        rng = random.Random(735)
        coverage = set()
        for i in range(64):
            d = 1+i%7
            job = operands(rng.randint(1,12),rng.randint(1,9),rng.randint(1,12),rng)
            width, space, rate = rng.choice([1,2,3,7,16]),rng.choice([0,3,8,15,4096]),rng.choice([1,2,5,4096])
            for policy in ('fixed','first','idle','defer'):
                with self.subTest(i=i,policy=policy):
                    run = self.compare(job,d,width,space,rate,policy,'00101','0101',i%2)
                    for e in run['trace']:
                        if 'copy' in e:
                            coverage.add(e['phase'])
                        if e['phase']=='drain':
                            coverage.add('drain')
        self.assertEqual(coverage,{'stall','mac','store','copy','drain'})

    def test_faster_copy_can_issue_an_expensive_read(self):
        slow,fast = [self.compare(fixture('copy-tail'),3,2,2,rate,'first','000111','0110101')
                     for rate in (1,2)]
        self.assertEqual([x['stats']['cycles'] for x in (slow,fast)],[110,112])
        self.assertEqual(slow['trace'][31]['copy']['offset'],1)
        self.assertEqual(slow['trace'][32]['phase'],'store')
        held = fast['trace'][31:34]
        self.assertEqual([e['ready'] for e in held],[False,False,True])
        self.assertEqual({(e['panel'],e['offset'],e['data']) for e in held},{('B',2,'0380')})
        self.assertEqual(fast['trace'][34]['phase'],'store')

    def test_all_published_schedules(self):
        read, write = [''.join('0' if i in slots else '1' for i in range(62))
                       for slots in ((1,56),(16,19))]
        jobs = {'long': ('scale-24x16x24',8,2,20,read,write),
                'short': ('copy-tail',3,8,8,'1','1'),
                'held': ('copy-tail',3,2,2,'000111','0110101')}
        pending = {(name,str(rate),policy) for name in jobs for rate in [1,2,3,4,8]
                   for policy in ('fixed','first','defer','idle')}
        with (Path(__file__).resolve().parents[1]/'examples/copy.csv').open() as stream:
            table = csv.reader(stream)
            next(table)
            for key, rate, policy, *counts in table:
                pending.remove((key,rate,policy))
                source,d,bw,stage,r,w = jobs[key]
                run = self.compare(fixture(source),d,bw,stage,int(rate),policy,r,w)
                s,c = run['stats'],run['copy']
                self.assertEqual(list(map(int,counts)),[s['cycles'],c['bytes'],c['direct'],
                                 c['clocks'],c['exposed'],s['read_bytes'],s['write_bytes']])
        self.assertFalse(pending)

    def test_invalid_modes(self):
        base = '--resume 1 --order snake '
        for args in ['--copy-width 2',base+'--copy-order idle',base+'--copy-width 0',
                     base+'--copy-width 1 --copy-order random',base+'--copy-width 1 --cache 3',
                     base+'--copy-width 1 --reset-at 0',base+'--copy-width 1 --delays 1']:
            proc = invoke('1 1 1 1 1', *args.split())
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
