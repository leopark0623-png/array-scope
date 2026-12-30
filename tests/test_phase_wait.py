"""Check issue deferral against independent complete edge calendars."""
import subprocess
import unittest

from examples.phase_wait import BINARY, MATRIX, batch, d, events, gates, timeline, trace
from examples.panel_restart import JOBS, grant


class PhaseWait(unittest.TestCase):
    def test_reversal_and_cost(self):
        a = trace('1',64,35,35,True)
        self.assertEqual((trace('1',64,35,-1,True)[0],a[0],a[31:]),(607,451,[163]))
        b = trace('1',63,51,50,False)
        self.assertEqual((trace('1',63,51,-1,False)[0],b[0]),(481,759))
        self.assertEqual(b[31:],[114,178,242,562,626,690])
        self.assertEqual(b[2:5],[115,179,243])
        self.assertEqual(trace('011',63,54,53,True)[0],691)

    def test_wrap_and_bound(self):
        keys = [(25,0),(64,63),(26,13),(64,27),(38,13),(63,51)]
        for m in ('1','10','1110','011','11111110'):
            rows = batch(m,keys)
            for delay,p in keys:
                for gate in gates(p):
                    for reg in (False,True):
                        case = m,delay,p,gate,reg
                        got = next(rows)
                        self.assertEqual(got,timeline(*case))
                        self.assertEqual(got,trace(*case))
                        opt = timeline(m,delay,p,'best',reg)[0]
                        self.assertGreaterEqual(got[0],opt)
                        if gate==p:
                            self.assertEqual(got[0],opt)

    def test_more_shapes(self):
        four = ([[1,-2,3,-4],[3,9,-1,0],[-128,127,22,-1],[2,0,0,1]],
                [[1,2,3,4],[1,-1,127,-128],[1,1,1,-1],[1,0,-1,0]])
        for job in (*JOBS,four):
            for mask in ('1','011','10'):
                x = grant(4,('10',mask),d.DEMO,job,0)+1
                y = grant(4,('10',mask),d.DEMO,job,x)+1
                for reg in (False,True):
                    lat = [24]*64
                    baseline = d.replay(mask,lat,x,y,'all',job,registered=reg)
                    start = events(baseline)[0][1]
                    lat[start%64] = 64
                    run = d.replay(mask,lat,x,y,'all',job,registered=reg,avoid=start%64)
                    self.assertEqual(run['deferred_issues'][0],start)
                    self.assertEqual(events(run)[0][1],start+1)
                    # On a same-edge refill, step describes the retiring MAC.
                    # Compare packet identity by tile and ordered lane/bank/address/value.
                    def packets(result):
                        return [(tile,lanes) for (tile,_,lanes),_,_ in events(result)]
                    self.assertEqual(packets(run),packets(baseline))

    def test_held_response_and_forged_waits(self):
        args = MATRIX,4,'10',[24]*64,14,28,'all','elastic'
        run = d.replay('10',args[3],14,28,'all',MATRIX,avoid=52)
        self.assertEqual(run['deferred_issues'][0],52)
        held = next(e for e in run['trace'] if e['generation']==3 and
                    e.get('response',{}).get('ready') is False)
        run['deferred_issues'].append(held['cycle'])
        with self.assertRaisesRegex(AssertionError,"wrong deferred issues"):
            d.check(run,*args,avoid=52)
        run['deferred_issues'].pop()
        held['response']['lanes'][0][1] += 1
        with self.assertRaises(ValueError):
            d.check(run,*args,avoid=52)

    def test_reject(self):
        for row in ('0 25 1 0','1 24 0 0','1 25 64 0','1 25 0 -2','1 25 0 64','1 25 1 2 3'):
            self.assertEqual(subprocess.run([BINARY],input=row,text=True,capture_output=True).returncode,2)
        for phase,period,rule in [(-1,64,'all'),(64,64,'all'),(0,63,'all'),(1,64,'first')]:
            cmd = d.command(4,'1',[24]*period,14,28,rule)+['--avoid-phase',str(phase)]
            bad = subprocess.run(cmd,input=d.encode(*MATRIX)*2,text=True,capture_output=True)
            self.assertNotEqual(bad.returncode,0)
            self.assertIn('phase',bad.stderr)
