"""Independent calendars and first-hit witnesses for the single-comparison policies."""
from collections import defaultdict
from itertools import product
import json
import random
import unittest

from examples.lane_rotation import CASES, DATA, EXE, JOB, MODES, options, run, variant
from test_model import encode, invoke, layout, operands
from test_replace import calendar
from test_stream import oracle

BASE = ([[1],[2],[-1],[1],[3],[-4],[1],[2]], [[4,5,6,7,8,9,10,11]])


def writes(trace):
    return [[e['cycle'],e['tile'],e['offset'],len(e['data'])//2]
            for e in trace if e['panel']=='C' and e['ready']]


def chosen(beats,mode):
    # Group the entire offline calendar before assigning lanes. Each group
    # contributes its sorted sequence of visits independently of the others.
    groups = defaultdict(list)
    for i,(clock,tile,offset,size) in enumerate(beats):
        groups[offset,size].append(i)
    result = [0]*len(beats)
    for (offset,length),indices in groups.items():
        for visit,i in enumerate(indices):
            phase = {2:0,4:beats[i][0],5:i,6:visit}[mode]
            result[i] = offset+phase%length
    bits = sum((size-1).bit_length() for _,size in groups)
    return result, sum(size>1 for _,size in groups), bits


def reference(jobs, routes, calendars, mode, target):
    beats = sum(calendars,[])
    picks,count,bits = chosen(beats,mode)
    first = last = None
    start = faults = total = first_beat = last_beat = 0
    for gen,(job,route,rows) in enumerate(zip(jobs,routes,calendars)):
        last = None
        last_beat = position = 0
        words = [[r*len(job[1][0])+c for r in range(i,i+h) for c in range(j,j+w)]
                 for i,j,h,w in route]
        for number,(clock,tile,offset,size) in enumerate(rows,start+1):
            if picks[number-1]==target:
                faults += 1
                address = 4*words[tile][target//4]+target%4
                if last is None:
                    last = dict(clock=clock,generation=gen,tile=tile,offset=target,
                                position=position+target-offset,expected=address,actual=address^1)
                    last_beat = number
                if first is None:
                    first,first_beat = last,last_beat
            position += size
        start += len(rows)
        total += position
    result = dict(mode=mode,writes=total,compared=len(beats),mismatches=faults,
                  first=first,final_job_first=last)
    if mode>=4:
        result.update(first_beat=first_beat,final_job_first_beat=last_beat,
                      accepted_beats=len(beats),local_counters=count if mode==6 else 0,
                      local_phase_bits=bits if mode==6 else 0)
    return result


class RotationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ctx = variant()
        cls.exe = ctx.__enter__()
        cls.addClassCleanup(ctx.__exit__,None,None,None)

    def test_fixture_and_all_injections(self):
        cases = json.loads(DATA.read_text().split('=',1)[1].strip()[:-1])
        self.assertEqual(len(cases),len(CASES))
        self.assertEqual(encode(*BASE).split(),JOB.split())
        for (width,mask,cut),case in zip(CASES,cases):
            trace = oracle(*BASE,2,'snake',2,width,0,1,'1',mask,cut)[2]
            self.assertEqual((case['width'],case['mask'],case['reset']),(width,mask,cut))
            self.assertEqual(case['beats'],writes(trace))
            self.assertEqual(case['cycles'],len(trace))
            windows = [writes(trace)] if cut<0 else [writes(trace[:cut]),writes(trace[cut+1:])]
            flags = options(width,mask,cut)
            route = list(layout(8,8,2,'snake'))
            for mode,record in zip(MODES,case['first']):
                picks = chosen(writes(trace),mode)[0]
                self.assertEqual(record,[picks.index(x)+1 if x in picks else 0 for x in range(16)])
                for target in range(16):
                    result = run(self.exe,flags,mode,target)
                    ref = reference([BASE]*len(windows),[route]*len(windows),windows,mode,target)
                    self.assertEqual(result['address_watch'],ref,(width,mask,cut,mode,target))
                    self.assertEqual(result['trace'],[])
                    self.assertNotIn('stores',result)

    def test_clipped_and_custom(self):
        job = operands(7,3,5,random.Random(100))
        route = list(layout(7,5,3,'row'))
        ids = [5,3,0,4,2,1]
        for width in (1,5,8,11,65536):
            flags = ['--resume','1','--size','3','--path',','.join(map(str,ids)),
                     '--write-ready','0100','--bandwidth',str(width)]
            trace = oracle(*job,3,ids,2,width,0,0,'1','0100',-1)[2]
            for mode,target in product((4,5,6),(0,1,3,4,8,11,28,35)):
                r = run(self.exe,flags,mode,target,encode(*job))
                expected = reference([job],[[route[i] for i in ids]],[writes(trace)],mode,target)
                self.assertEqual(r['address_watch'],expected,(width,mode,target))

    def test_replacement_and_clipped_first_beat(self):
        # Width 8 sees both 4- and 8-byte beats at offset zero.
        small = ([[1],[2],[3]],[[2,3,4]])
        args = 2,'snake',2,8,0,1,'1','001','0001'
        prior = calendar(small,0,0,*args)[2]
        routes = [list(layout(d,d,2,'snake')) for d in (3,8)]
        for cut in range(len(prior)):
            rows = [writes(prior[:cut]),writes(calendar(BASE,cut+1,1,*args)[2])]
            flags = options(8,'001',cut)+['--replace','1','--commit-ready','0001']
            for target in (0,1,7,9):
                r = run(self.exe,flags,6,target,encode(*small)+JOB)
                self.assertEqual(r['address_watch'],reference([small,BASE],routes,rows,6,target))

    def test_periodic_abort(self):
        resets = [17*i-1 for i in range(1,9)]
        flags = options(8,'0001',-1)+('--replace 1 --credits 2 --tags 4 --return-path tagged '
                '--latency 2 --response elastic --banks 16 --copy-width 4 --split-words 1 '
                '--reset-list').split()+[','.join(map(str,resets))]
        clean = run(EXE,flags+['--trace','1'],0,job=JOB*9)
        rows = [writes([e for e in clean['trace'] if e['generation']==i]) for i in range(9)]
        self.assertEqual(list(map(len,rows)),[2]*8+[32])
        routes = [list(layout(8,8,2,'snake'))]*9
        for target in range(16):
            out = run(self.exe,flags,6,target,JOB*9)
            self.assertEqual(out['stats'],clean['stats'])
            report = out['address_watch']
            self.assertEqual(report,reference([BASE]*9,routes,rows,6,target))
            self.assertLessEqual(report['first_beat'],16)
            self.assertEqual(report['final_job_first']['generation'],8)

    def test_bad_mode(self):
        for args in (['--watch-address','6'],['--resume','1','--watch-address','7']):
            result = invoke(JOB,*args)
            self.assertNotEqual(result.returncode,0)
            self.assertIn('--watch-address',result.stderr)
