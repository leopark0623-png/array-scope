"""Direct job replay and independent enumeration of all launch residues."""
from dataclasses import replace
from math import lcm
import unittest

from fair_sweep import check, audit
from fair_bus import capture, chain
from wait_bounds import workload
from phase_risk import Search, solve
from commit_risk import Shift, project, replay_job

A, B, K = '110010000101', '001001101100', '00100000'


def turn(bits, t):
    return ''.join(bits[(i+t) % len(bits)] for i in range(len(bits)))


def direct(cfg):
    run = capture(**cfg)
    check(cfg, run)
    audit(cfg, run)
    return run


class CommitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = solve(A, B, complete=True)

    def test_direct(self):
        count = 0
        for a,b,c,guarded in [(A,B,K,False),(A,B,'1000000',False),(A,B,'001001',False),
                               (A,B,K,True),('001','01001','1001',True),('1','1','1',False)]:
            base = self.base if (a,b,guarded)==(A,B,False) else solve(a,b,guarded=guarded,complete=True)
            period = lcm(len(a),len(b),len(c))
            report = project(base,c,101)
            self.assertEqual(period, report.period)
            for s,row in enumerate(report.shifts):
                lengths, offers = [], []
                for t in range(period):
                    x,y = turn(a,t),turn(b,t+s)
                    cfg = workload(x,y)
                    if guarded:
                        cfg = dict(chain(),bus='fair',pack_ahead='guarded',
                                   read=x,write=y,reset=9999)
                    cfg['commit'] = turn(c,t)
                    run = direct(cfg)
                    lengths.append(len(run['trace']))
                    offers.append(next(e['cycle'] for e in run['trace'] if e['panel']=='K'))
                    self.assertEqual(offers[-1]+1, base.grid[s][t % base.period])
                    self.assertTrue(all(e['visible']==-1 for e in run['trace'][:-1]))
                    self.assertEqual(run['trace'][-1]['visible'],0)
                    count += 1
                t = lengths.index(max(lengths))
                self.assertEqual((row.worst,row.launch,row.offered,row.stalls,row.misses,row.first_period),
                                 (lengths[t],t,offers[t],lengths[t]-offers[t]-1,
                                  sum(x>101 for x in lengths),max(lengths[:base.period])))
        print(count, 'C++ launches checked through visible commit')

    def test_residues(self):
        # Vary the launch costs independently of any particular controller.
        count = 0
        for p in range(1,10):
            row = [9+(t*t+3*p+t)%7 for t in range(p)]
            grid = Search(max(row),[0],0,p,[1],[row])
            for n in range(1,8):
                for x in range(1,2**n):
                    mask = format(x,f'0{n}b')
                    # Shortest repeating prefix by explicit comparison.
                    q = next(k for k in range(1,n+1) if n%k==0 and mask[:k]*(n//k)==mask)
                    costs = []
                    for t in range(lcm(p,q)):
                        end = t + row[t%p] - 1
                        while mask[end%n]=='0':
                            end += 1
                        costs.append(end-t+1)
                    w = max(costs)
                    t = costs.index(w)
                    loose = max(row)+max(map(len,(mask*2).split('1')))
                    for d in (w-1,w,12):
                        r = project(grid,mask,d)
                        self.assertEqual(r.period,len(costs))
                        self.assertEqual(r.shifts[0],Shift(w,t,row[t%p]-1,w-row[t%p],
                                                          sum(c>d for c in costs),max(costs[:p]),loose))
                        count += 1
        print(count,'threshold and witness checks on synthetic calendars')

    def test_reset_at_acceptance(self):
        r = project(self.base,K,101).shifts[10]
        self.assertEqual((r.first_period,r.worst,r.launch,r.stalls,r.misses),(99,103,12,7,2))
        cfg = replay_job(A,B,K,10,r.launch)
        for cut in range(95,104):
            run = direct(dict(cfg,reset=cut))
            trace = run['trace']
            for e in trace[95:min(cut,102)]:
                self.assertEqual((e['panel'],e['valid'],e['ready'],e['visible'],e['pending']),
                                 ('K',True,False,-1,56))
            if cut <= 102:
                self.assertEqual(trace[cut]['phase'],'reset')
                self.assertEqual(run['sink']['discarded'],56)
                self.assertEqual(run['c'],[[-16256]])
                self.assertEqual(trace[-1]['visible'],1)
                self.assertTrue(all(e['visible']==-1 for e in trace[:-1]))
            else:
                self.assertEqual((len(trace),trace[-1]['visible'],run['sink']['discarded']),(103,0,0))
        run = capture(**cfg)
        run['trace'][101]['visible'] = 0
        with self.assertRaisesRegex(AssertionError,'clock 101'):
            check(cfg,run)

    def test_decisions(self):
        r = project(self.base,K,101)
        self.assertEqual((self.base.shifts,r.best,r.shifts[11].misses),([10],[11],0))
        self.assertEqual(project(self.base,K,101,cap=5).best,[7])
        r = project(self.base,'1000000',97)
        self.assertEqual((r.best,r.fewest_misses),([10],[11]))
        self.assertEqual(project(self.base,'1000000',98).fewest_misses,[10,11])
        self.assertEqual(project(self.base,'1',101).best,self.base.shifts)

    def test_long_witness(self):
        a,b,c = '1'+'0'*62,'1'+'0'*63,'1'+'0'*60
        grid = solve(a,b,complete=True)
        report = project(grid,c,2100)
        self.assertEqual((grid.calls,report.period,report.best),(64,245952,list(range(64))))
        self.assertTrue(all((r.worst,r.misses)==(2110,220) for r in report.shifts))
        self.assertEqual(report.shifts[0].first_period,2094)
        for shift,launch in [(0,56512),(1,137215),(63,221761)]:
            witness = report.shifts[shift]
            self.assertEqual((witness.launch,witness.stalls),(launch,60))
            run = direct(replay_job(a,b,c,shift,launch))
            self.assertEqual(len(run['trace']),witness.worst)
        print('Three long-period worst launches replayed')

    def test_errors(self):
        for bits in ('','0','1x','1'*65):
            with self.assertRaises(ValueError):
                project(self.base,bits,101)
        for bad in (0,-1,False,2.1):
            with self.assertRaises(ValueError):
                project(self.base,K,bad)
            with self.assertRaises(ValueError):
                project(self.base,K,101,bad)
        with self.assertRaisesRegex(ValueError,'no shift'):
            project(self.base,K,101,4)
        with self.assertRaisesRegex(ValueError,'complete'):
            project(replace(self.base,grid=[]),K,101)
        with self.assertRaisesRegex(ValueError,'horizon'):
            project(Search(9998,[0],1,1,[1],[[9998]]),'10',9998)
        with self.assertRaises(ValueError):
            replay_job(A,B,K,-1,0)
