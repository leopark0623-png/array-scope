"""Check visits by ranking complete tiles, independent of the observer's byte cursor."""
import json
import unittest
from collections import Counter

from examples.shared_phase import CASES, DATA, EXE, run, setup, variant
from test_model import encode, layout, matmul
from test_replace import calendar
from test_stream import oracle


def outer(m,n):
    return [[i%7-3] for i in range(m)], [[j%11-5 for j in range(n)]]


def first_hits(beats, sizes, width, mode):
    largest = max(sizes)
    picks = []
    visits = Counter()
    for _,gen,tile,start,length in beats:
        rank = sizes[:tile].count(largest)
        # The only aborted fixture restarts tile zero before its last beat.
        phase = visits[start,length] if mode==6 else rank % min(largest,width)
        picks.append(start+phase%length)
        visits[start,length] += 1
    return [picks.index(i)+1 if i in picks else 0 for i in range(largest)]


class SharedPhase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ctx = variant()
        cls.exe = ctx.__enter__()
        cls.addClassCleanup(ctx.__exit__,None,None,None)

    def test_calendars_and_sweeps(self):
        rows = json.loads(DATA.read_text().split('=',1)[1].strip()[:-1])
        self.assertEqual([tuple(row['shape']) for row in rows],CASES)
        for case,row in zip(CASES,rows):
            m,n,d,width,aborts = case
            job = outer(m,n)
            flags,encoded = setup(*case)
            self.assertEqual(encode(*job).split()*(aborts+1),encoded.split())
            sizes = [4*h*w for _,_,h,w in layout(m,n,d,'snake')]
            if aborts:
                # Tagged case: first output at tick 11, second at 15.
                # Abort wins at 15. Each new attempt starts 16 ticks later.
                beats = [[16*i+11,i,0,0,8] for i in range(9)]+[[143,8,0,8,8]]
                self.assertEqual(row['cycles'],145)
            else:
                trace = oracle(*job,d,'snake',2,width,0,1,'1','0001',-1)[2]
                beats = [[e['cycle'],0,e['tile'],e['offset'],len(e['data'])//2]
                         for e in trace if e['panel']=='C' and e['ready']]
                self.assertEqual(row['cycles'],len(trace))
            self.assertEqual(row['beats'],beats)
            bits = sum((length-1).bit_length() for start,length in {tuple(b[3:]) for b in beats})
            self.assertEqual(len(row['policies']),2)
            for mode,p in enumerate(row['policies'],6):
                self.assertEqual(p['bits'], bits if mode==6 else (min(4*d*d,width)-1).bit_length())
                self.assertEqual(p['hits'], first_hits(beats,sizes,width,mode))
                out = run(EXE,flags,mode,job=encoded)
                self.assertEqual(out['c'],matmul(*job))
                self.assertEqual(out['address_watch']['compared'],len(beats))
            self.assertEqual(row['bound'],sizes.count(max(sizes))>=min(width,max(sizes)))
            if row['bound']:
                self.assertNotIn(0,row['policies'][1]['hits'])
        self.assertEqual([[sum(map(bool,p['hits'])) for p in row['policies']] for row in rows],
                         [[64,64],[64,64],[58,58],[9,2]])

    def test_replacement_at_every_edge(self):
        # A replacement reduces the period from 11 to 4. Old phase 5
        # projects to 1 when the replacement makes its first write.
        old,new = outer(4,6),outer(1,1)
        args = 2,'snake',2,11,0,1,'1','001','0001'
        trace = calendar(old,0,0,*args)[2]
        flags = '--resume 1 --size 2 --order snake --bandwidth 11 --stalls 1 --write-ready 001 --commit-ready 0001 --replace 1 --reset-at'.split()
        for cut in range(len(trace)):
            prior = [e for e in trace[:cut] if e['panel']=='C' and e['ready']]
            target = (len(prior)//2)%4
            current = calendar(new,cut+1,1,*args)[2]
            clock = next(e['cycle'] for e in current if e['panel']=='C' and e['ready'])
            w = run(self.exe,flags+[str(cut)],7,target,encode(*old)+encode(*new))['address_watch']
            self.assertEqual(w['final_job_first'],dict(clock=clock,generation=1,tile=0,
                             offset=target,position=target,expected=target,actual=target^1))
            self.assertEqual(w['final_job_first_beat'],len(prior)+1)
            self.assertEqual((w['shared_phase_bits'],w['final_job_period'],w['final_job_largest_tiles']),
                             (4,4,1))
            self.assertFalse(w['final_job_all_offsets_sampled_by_bound'])

    def test_custom_clipping(self):
        job = outer(7,5)
        route = [5,3,0,4,2,1]
        sizes = [4*h*w for _,_,h,w in layout(7,5,3,'row')]
        sizes = [sizes[i] for i in route]
        for width in (1,2,5,9,65536):
            flags = ['--resume','1','--size','3','--path',','.join(map(str,route)),
                     '--write-ready','0100','--bandwidth',str(width)]
            trace = oracle(*job,3,route,2,width,0,0,'1','0100',-1)[2]
            beats = [[e['cycle'],0,e['tile'],e['offset'],len(e['data'])//2]
                     for e in trace if e['panel']=='C' and e['ready']]
            for target,hit in enumerate(first_hits(beats,sizes,width,7)):
                w = run(self.exe,flags,7,target,encode(*job))['address_watch']
                self.assertEqual(w['first_beat'],hit,(width,target))
                self.assertEqual(w['local_counters'],0)
                self.assertEqual(w['final_job_largest_tiles'],2)
                self.assertEqual(w['final_job_all_offsets_sampled_by_bound'],width<=2)
                self.assertEqual(w['shared_phase_bits'],(min(width,36)-1).bit_length())
                if hit:
                    self.assertEqual(w['first']['clock'],beats[hit-1][0])
