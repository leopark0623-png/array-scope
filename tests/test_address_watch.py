"""Derive destination order and accepted edges independently of the bank."""
from itertools import combinations
import json
import os
import random
import subprocess
import unittest

from examples.address_watch import DATA, EXE, FLAGS, JOB, run, variant
from test_model import encode, invoke, layout, matmul, operands
from test_replace import calendar
from test_stream import oracle

BASE = ([[1],[2],[-1],[1]], [[4,5,6,7]])


def events(job, shape, order, trace):
    a,b = job
    tiles = list(layout(len(a),len(b[0]),shape,order))
    if isinstance(order,list):
        tiles = [tiles[i] for i in order]
    stream = []
    for tile,(i,j,h,w) in enumerate(tiles):
        start = len(stream)
        for r in range(i,i+h):
            for c in range(j,j+w):
                for lane in range(4):
                    stream.append(dict(position=len(stream),tile=tile,offset=len(stream)-start,
                                       expected=4*(r*len(b[0])+c)+lane))
    accepts = [(e['cycle'],i==0) for e in trace if e['panel']=='C' and e['ready']
               for i in range(len(e['data'])//2)]
    if len(accepts)!=len(stream):
        raise ValueError('incomplete service calendar')
    return [(dict(item,clock=t),first) for item,(t,first) in zip(stream,accepts)]


def expected(stream, pair, mode, span=4, generation=0):
    count = 0
    faults = []
    for item,start in stream:
        address = item['expected']
        if mode==2 and not start or mode==3 and address%4:
            continue
        count += 1
        index,lane = divmod(address,span)
        if index in pair:
            other = pair[1-pair.index(index)]
            faults.append(dict(item,generation=generation,actual=span*other+lane))
    first = faults[0] if faults else None
    return dict(mode=mode,writes=len(stream),compared=count,mismatches=len(faults),
                first=first,final_job_first=first)


def plan(width):
    trace = oracle(*BASE,2,'snake',2,width,0,1,'1','001',-1)[2]
    return events(BASE,2,'snake',trace)


class AddressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ctx = variant()
        cls.exe = ctx.__enter__()
        cls.addClassCleanup(ctx.__exit__,None,None,None)

    def test_replay_against_calendar(self):
        cases = json.loads(DATA.read_text().split('=',1)[1].strip()[:-1])
        self.assertEqual([e['width'] for e in cases],[3,8,16])
        values = sum(matmul(*BASE),[])
        for case,total in zip(cases,[120,92,54]):
            stream = plan(case['width'])
            self.assertEqual(len(case['pairs']),120)
            hits = [0,0,0]
            for pair,record in zip(combinations(range(16),2),case['pairs']):
                a,b = pair
                delta = (values[a]^values[b]) & 0xffffffff
                changed = 2*sum(x!=0 for x in delta.to_bytes(4,'little'))
                self.assertEqual(record[:3],[a,b,changed])
                for mode in (1,2,3):
                    ref = expected(stream,pair,mode)
                    f = ref['first']
                    hits[mode-1] += int(bool(f))
                    self.assertEqual(case['costs'][mode-1],ref['compared'])
                    self.assertEqual(record[mode+2],None if not f else
                                     [f['clock'],f['expected'],f['actual'],ref['mismatches']])
            self.assertEqual(hits,[120,total,120])

    def test_byte_domain(self):
        stream = plan(8)
        env = dict(os.environ, AS_GENERATION='0', AS_FIRST='-1', AS_SECOND='-1',
                   AS_SPAN='1', AS_LATE='0')
        with variant(domain=True) as exe:
            lines = subprocess.check_output([exe],env=env,text=True,timeout=60).splitlines()
        self.assertEqual(len(lines),6048)
        results = iter(lines)
        baseline = b''.join(x.to_bytes(4,'little',signed=True) for x in sum(matmul(*BASE),[]))
        hits = [0,0,0]
        for a,b in combinations(range(64),2):
            image = bytearray(baseline)
            image[a],image[b] = image[b],image[a]
            for mode in (1,2,3):
                row = json.loads(next(results))
                self.assertEqual(row['address_watch'],expected(stream,(a,b),mode,1))
                hits[mode-1] += int(bool(row['address_watch']['first']))
                self.assertEqual(b''.join(x.to_bytes(4,'little',signed=True) for x in row['image']),image)
        self.assertEqual(hits,[2016,476,888])

    def test_clipped_routes_and_stalls(self):
        job = operands(7,3,5,random.Random(82))
        for order in ('row','col','snake',[4,3,1,5,2,0]):
            route = ['--path',','.join(map(str,order))] if isinstance(order,list) else ['--order',order]
            flags = '--resume 1 --size 3 --stalls 1 --bandwidth 5 --write-ready 0001'.split()+route
            trace = oracle(*job,3,order,2,5,0,1,'1','0001',-1)[2]
            stream = events(job,3,order,trace)
            for pair in [(0,34),(14,28),(12,13)]:
                for mode in (1,2,3):
                    actual = run(self.exe,pair,mode,flags=flags,job=encode(*job))
                    self.assertEqual(actual['address_watch'],expected(stream,pair,mode))
                    self.assertEqual(actual['trace'],[])

    def test_reset_on_every_edge(self):
        new = ([[3],[-4]],[[6,7,2]])
        opts = 2,'snake',2,3,0,1,'1','001','00001'
        trace = calendar(BASE,0,0,*opts)[2]
        flags = ('--resume 1 --size 2 --order snake --bandwidth 3 --stalls 1 --write-ready 001 '
                 '--replace 1 --commit-ready 00001 --reset-at').split()
        old = events(BASE,2,'snake',trace)
        for t in range(len(trace)):
            new_trace = calendar(new,t+1,1,*opts)[2]
            prefix = [e for e in old if e[0]['clock']<t]
            after = events(new,2,'snake',new_trace)
            for gen in (0,1):
                left = expected(prefix,(1,13) if gen==0 else (),1)
                right = expected(after,(0,5) if gen==1 else (),1,generation=1)
                pair = (1,13) if gen==0 else (0,5)
                result = run(self.exe,pair,flags=flags+[str(t)],generation=gen,job=JOB+encode(*new))
                ref = dict(right,first=left['first'] or right['first'])
                for k in ('writes','compared','mismatches'):
                    ref[k] += left[k]
                self.assertEqual(result['address_watch'],ref,(gen,t))

    def test_equal_and_late(self):
        clean = run(EXE,mode=0)
        self.assertNotIn('address_watch',clean)
        for pair in ((1,13),(0,1)):
            early = run(self.exe,pair)
            late = run(self.exe,pair,late=True)
            self.assertEqual(early['address_watch'],expected(plan(8),pair,1))
            self.assertIsNone(late['address_watch']['first'])
            del early['address_watch'],late['address_watch']
            self.assertEqual(early,late)
            if pair==(1,13):
                self.assertEqual(early,clean)

    def test_retained_audit_and_abort(self):
        flags = FLAGS + (' --retain 1 --trace 1 --reset-after 6 --replace 1 '
                         '--commit-ready 001 --audit-output 1').split()
        clean = run(EXE,flags=flags,job=JOB*3)
        for gen,count in enumerate((8,2,8)):
            row = run(self.exe,(1,13),flags=flags,job=JOB*3,generation=gen)
            self.assertEqual(row['trace'],clean['trace'])
            self.assertEqual(row['c'],clean['c'])
            self.assertEqual(row['initial'],clean['initial'])
            changes = [(x,y) for x,y in zip(clean['stores'],row['stores']) if x!=y]
            self.assertEqual(len(changes),count)
            report = row['address_watch']
            self.assertEqual(report['writes'],134)
            self.assertEqual(report['mismatches'],count)
            self.assertEqual(report['first']['generation'],gen)
            self.assertEqual(report['final_job_first'],report['first'] if gen==2 else None)
            first,actual = changes[0]
            self.assertEqual((first[1],actual[1]),(4,52))
            self.assertEqual(report['first']['clock'],first[0])

    def test_last_bank_byte(self):
        job = encode([[1]]*128,[[1]*128])
        flags = '--resume 1 --size 16 --bandwidth 65536'.split()
        result = run(self.exe,(65534,65535),span=1,job=job,flags=flags)
        w = result['address_watch']
        self.assertEqual(result['trace'],[])
        self.assertEqual((w['writes'],w['compared'],w['mismatches']),(65536,65536,2))
        self.assertEqual(w['first'],dict(generation=0,tile=63,offset=1022,position=65534,
                                         expected=65534,actual=65535,clock=result['stats']['cycles']-1))

    def test_invalid_modes(self):
        for flags in (['--watch-address','1'],['--resume','1','--watch-address','7'],
                      ['--resume','1','--watch-address','-1']):
            p = invoke(JOB,*flags)
            self.assertNotEqual(p.returncode,0)
            self.assertIn('--watch-address',p.stderr)
