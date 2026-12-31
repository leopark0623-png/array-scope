"""Check the widened difference contract separately from the original timer."""
from itertools import product
import subprocess
import unittest

from examples.calendar_switch import timeline
from examples.late_feedback import ROOT, source, stationary, table
from examples.late_read import COLLISION, PAIR, certificate, demo, observe, replay
from examples.sample_time import calendar
from test_pause_frontier import optimum

DEFAULT = (20,40,51)
HELD = (20,47,55)
MOVED = (20,47,59)


class LateRead(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = table(),stationary()

    def test_fixed_limit(self):
        self.assertEqual(certificate(self.c,optimum),
                         (1570,{(41,48):370,(47,53):370,(47,55):370}))
        # Force the same legal reading into the guard's default path.
        self.assertEqual(replay(self.c,[(928,36037,0,-1)],'--guarded'),[DEFAULT])
        self.assertEqual(len(COLLISION),11)

    def test_pair(self):
        self.assertEqual(list(demo(self.c,optimum)),[
            (1854,35,56,-1,55,906),(1854,35,56,10832,59,718),
            (1854,49,50,-1,55,984),(1854,49,50,10986,55,984)])
        records,expected = [],[]
        for case,plan in zip(PAIR,[MOVED,HELD],strict=True):
            p,a,b = case
            d,e,start,stop,late = observe(self.c,*case,verify=True)
            self.assertEqual((d,e,stop-start),(924,36074,29568))
            rows = calendar(self.c,0,a,b)
            trace = timeline(rows,p,True,MOVED,self.c)
            self.assertEqual(trace[50][2]-trace[38][2],late)
            self.assertEqual(trace[-1][2]+1-p-optimum(rows,p),718 if case==PAIR[0] else 1320)
            for x,y,z,w in product(range(-4,5),repeat=4):
                records.append((d+x,e+y,(start+50000)%65536,(stop+50000+z)%65536,51,late+w))
                expected.append(plan)
        self.assertEqual(replay(self.c,records),expected)

    def test_crossings(self):
        previous,current = [],[]
        for case,losses in [((2039,18,20),(1350,922)),((1868,6,7),(1714,1288)),
                            ((1730,2,3),(1106,1106))]:
            d,e,start,stop,_ = observe(self.c,*case)
            row = (d+4,e,start,stop,0,-1)
            previous.append((row,case,losses[0]))
            current.append((row,case,losses[1]))
        for mode,data in [('--timestamps',previous),('--wide',current)]:
            plans = replay(self.c,[x[0] for x in data],mode)
            for plan,(_,case,loss) in zip(plans,data,strict=True):
                p,a,b = case
                rows = calendar(self.c,0,a,b)
                self.assertEqual(timeline(rows,p,True,plan)[-1][2]+1-p-optimum(rows,p),loss)

    def test_boundaries(self):
        records,expected = [],[]
        for span in [29563,29564,29572,29573,29575,29576,29644,29645]:
            for late in [-1,10861,10862]:
                sample = 29564<=span<=29572
                records.append((928,36037,65535,span-1,51 if sample else 0,late if sample else -1))
                if sample:
                    expected.append(MOVED if late==10861 else HELD)
                else:
                    expected.append((20,43,57) if 29576<=span<=29644 else DEFAULT)
        for span in (29611,29612,29630,29631):
            records.append((960,36021,0,span,0,-1))
            expected.append((20,42,46) if 29612<=span<=29630 else (20,43,57))
        for start,stop in [(-1,29568),(0,-1),(-1,-1)]:
            records.append((928,36037,start,stop,0,-1))
            expected.append(DEFAULT)
        self.assertEqual(replay(self.c,records),expected)

    def test_invalid(self):
        for tail in ['0 29568 0 -1','0 29568 47 900','0 29568 51 0',
                     '0 29568 51 65536','0 29568 51 -2','0 29568 51','-1 29568 51 10861']:
            result = subprocess.run([ROOT/'build/late-feedback','--wide'],text=True,
                                    input=source(self.c)+'928 36037 '+tail+'\n',capture_output=True)
            self.assertEqual((result.returncode,result.stdout),(2,''))

    def test_whole_grid(self):
        lines = subprocess.check_output([ROOT/'build/late-feedback','--wide-audit'],
                                       text=True,input=source(self.c)).splitlines()
        self.assertEqual(lines[4:],['requests 12197 12197 16985','key_losses 14 4914 0 370 1854 40 51'])
        for line,(name,wins,losses,start,end,saved) in zip(lines[:4],[
                ('guard_to_prior',53,14,1714,1714,17168),
                ('guard_to_wide',8105,0,1714,1570,1103886),
                ('missing_to_present',1144,0,1570,1570,145760),
                ('prior_to_wide',8070,0,1714,1570,1086718)],strict=True):
            label,*fields = line.split()
            row = list(map(int,fields))
            self.assertEqual(label,name)
            self.assertEqual(row[:5],[3993792,wins,3993792-wins-losses,losses,3527142])
            self.assertEqual((row[5],row[9],row[13]-row[15]),(start,end,saved))
            self.assertEqual((row[14],row[16]),(1278,1278))
