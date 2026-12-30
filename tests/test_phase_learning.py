"""Check evidence timing, backpressure ambiguity and the fixed-phase contract."""
import subprocess
import unittest

from examples.learn_phase import BINARY, MATRIX, MODES, d, events, reference, replay, timeline
from examples.panel_restart import JOBS, grant


class PhaseLearning(unittest.TestCase):
    def test_held_fast_reply(self):
        case = '11101',64,11,11,False
        self.assertEqual(timeline('11101',64,11,-1,False)[0],535)
        for sensor,lag in MODES:
            row = replay(*case,sensor,lag)
            self.assertEqual(row,reference(*case,sensor,lag))
            self.assertEqual(row[31:33],[7,2])
            if lag:
                self.assertEqual((row[0],row[3],row[46:]),(535,139,[]))
            else:
                self.assertEqual((row[4],row[19]),(164,189))
                if sensor=='naive':
                    self.assertEqual((row[0],row[34],row[46:]),(651,0,[139]))
                else:
                    self.assertEqual((row[0],row[34],row[46:]),(495,2,[139,203]))

    def test_ambiguous_receipt(self):
        # Normal service at 293 and slow service at 294 both transfer at 294.
        for p in (13,14):
            case = '10',25,p,14,False
            a = replay(*case,'accept',0)
            v = replay(*case,'valid',0)
            self.assertEqual((a[9],a[24],a[38:40]),(269,294,[7,7]))
            self.assertEqual(v[39],1 if p==13 else 6)

    def test_wrong_prior_can_cost_cycles(self):
        a = replay('10',26,15,13,False,'valid',0)
        self.assertEqual(timeline('10',26,15,-1,False)[0],453)
        self.assertEqual((a[0],a[44:]),(457,[0,0,398]))

    def test_wrap_and_hold(self):
        for p,h in ((63,0),(0,63),(0,0),(63,63)):
            for sensor,lag in MODES:
                for reg in (True,False):
                    case = '10',64,p,h,reg,sensor,lag
                    self.assertEqual(replay(*case),reference(*case))

    def test_variable_job_and_live_packets(self):
        for job in JOBS:
            x = grant(4,('10','011'),d.DEMO,job,0)+1
            y = grant(4,('10','011'),d.DEMO,job,x)+1
            for reg in (False,True):
                lat = [24]*64
                def run(**kwargs):
                    return d.replay('011',lat,x,y,'all',job,registered=reg,**kwargs)
                phase = events(run())[0][1]%64
                lat[phase] = 64
                def packets(r):
                    return [(t,lanes) for (t,_,lanes),_,_ in events(r)]
                base = packets(run())
                for sensor in ('valid','accept'):
                    result = run(avoid=(phase+1)%64,sensor=sensor)
                    self.assertEqual(packets(result),base)
                    self.assertEqual(result['learning']['masks'][0],1)

    def test_mutations(self):
        lat = [24]*64
        lat[11] = 64
        run = d.replay('11101',lat,14,28,'all',MATRIX,avoid=11,sensor='accept')
        def check():
            d.check(run,MATRIX,4,'11101',lat,14,28,'all','elastic',False,11,'accept')
        run['learning']['masks'][3] = 0
        with self.assertRaisesRegex(AssertionError,'wrong learning history'):
            check()
        run['learning']['masks'][3] = 2
        run['deferred_issues'].pop()
        with self.assertRaisesRegex(AssertionError,'wrong deferred issues'):
            check()

    def test_reject(self):
        for args in ('--learn-phase accept','--learn-delay 1',
                     '--avoid-phase 0 --learn-phase other',
                     '--avoid-phase 0 --learn-phase valid --learn-delay 2'):
            cmd = d.command(4,'1',[24]*64,14,28,'all')+args.split()
            r = subprocess.run(cmd,input=d.encode(*MATRIX)*2,text=True,capture_output=True)
            self.assertNotEqual(r.returncode,0)
            self.assertIn('learn',r.stderr)
        for args in (['valid','2'],['accept','0'],['other','1']):
            r = subprocess.run([BINARY,*args],input='1 64 0 -1\n',text=True,capture_output=True)
            self.assertEqual(r.returncode,2)
