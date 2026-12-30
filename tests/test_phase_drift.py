"""Changing the service phase must not retime an outstanding request."""
import subprocess
import unittest

from examples.phase_drift import BINARY, MATRIX, RULES, d, reference, replay
from examples.panel_restart import JOBS, grant


class PhaseDrift(unittest.TestCase):
    def test_relearn_on_transfer(self):
        case = '10',63,13,True,100,-1,'accept'
        a = replay(*case,0,'disable')
        b = replay(*case,0,'restart')
        c = replay(*case,1,'restart')
        self.assertEqual((a[0],b[0],c[0]),(717,555,597))
        self.assertEqual((a[31:33],b[31:33]),([2,0],[2,1]))
        self.assertEqual((a[46:],b[46:]),([1,204],[1,204,204]))
        self.assertEqual((a[3],b[3],c[3]),(204,205,204))

    def test_blind_loss(self):
        case = '011',64,27,False,100,-1,'accept',0
        self.assertEqual(replay(*case,None)[0],523)
        a,b = [replay(*case,r) for r in RULES]
        self.assertEqual(a,b)
        self.assertEqual((b[0],b[46:]),(531,[0,155,475]))

    def test_identical_observations_opposite_costs(self):
        lat = [24]*64
        lat[27] = 64
        for sensor in ('accept','valid'):
            def run(cut):
                return d.replay('011',lat,14,28,'all',MATRIX,avoid=27,sensor=sensor,
                                motion=(cut,-1),recovery='restart')
            moved,stable = run(100),run(9999)
            for key in ('trace','learning','conflicts','deferred_issues','transaction','c'):
                self.assertEqual(moved[key],stable[key])
            self.assertEqual(moved['transaction']['commit_cycle'],531)
            self.assertEqual([replay('011',64,27,False,t,-1,sensor,0,None)[0]
                              for t in (100,9999)],[523,649])

    def test_two_consecutive_waits(self):
        case = '1',63,59,False,188,1,'accept',1,'restart'
        a = replay(*case)
        self.assertEqual(a,reference(*case))
        self.assertEqual((a[13],a[46:]),(445,[1,443,379,443,444]))

    def test_issue_inclusive_change(self):
        for p,before,after in ((11,99,139),(12,139,99)):
            for cut,take in ((75,before),(76,after)):
                row = replay('11101',64,p,False,cut,-1,'accept',0,'restart')
                self.assertEqual((row[2],row[17]),(75,take))

    def test_held_offer_and_corruption(self):
        lat = [24]*64
        lat[12] = 63
        run = d.replay('10',lat,14,28,'all',MATRIX,avoid=12,sensor='valid',
                       motion=(140,1),recovery='restart')
        a,b = [run['trace'][i]['response'] for i in (139,140)]
        self.assertEqual((a['issued'],a['ready']),(76,False))
        self.assertEqual(dict(a,ready=True),b)
        def check():
            d.check(run,MATRIX,4,'10',lat,14,28,'all','elastic',False,12,'valid',0,(140,1),'restart')
        check()
        run['conflicts'].append(140)
        with self.assertRaisesRegex(AssertionError,'wrong conflict'):
            check()
        run['conflicts'].pop()
        run['latency_step']['shift'] = 1
        with self.assertRaisesRegex(AssertionError,'wrong motion'):
            check()
        run['latency_step']['shift'] = 63
        b['lanes'][0][1] += 1
        with self.assertRaises((ValueError,AssertionError)):
            check()

    def test_wrap_and_missing_hint(self):
        for p,delta in ((0,-1),(63,1)):
            for hint in (p,(p-delta)%64):
                for r in RULES:
                    for reg in (False,True):
                        case = '1110',64,p,reg,29,delta,'valid',1,r,hint
                        self.assertEqual(replay(*case),reference(*case))

    def test_different_jobs(self):
        for job in JOBS:
            x = grant(4,('10','10'),d.DEMO,job,0)+1
            y = grant(4,('10','10'),d.DEMO,job,x)+1
            lat = [24]*64
            lat[12] = 63
            for r in RULES:
                d.replay('10',lat,x,y,'all',job,avoid=12,sensor='accept',
                         motion=(y+1,1),recovery=r)

    def test_reject(self):
        lat = [24]*64
        lat[12] = 63
        cmd = d.command(4,'10',lat,14,28,'all')+['--avoid-phase','12']
        good = '--learn-phase accept --phase-recovery restart --latency-step 140,1'
        for bad in ('--learn-phase accept --latency-step 140,1',
                    '--learn-phase accept --phase-recovery restart',
                    good.replace('accept','naive'),good.replace('restart','ignore'),
                    good.replace('140','28'),good.replace(',1',',2'),
                    good+' --latency-step2 141,1'):
            r = subprocess.run(cmd+bad.split(),text=True,capture_output=True,input=d.encode(*MATRIX)*2)
            self.assertNotEqual(r.returncode,0)
            self.assertIn('phase',r.stderr)
        for row in ('1 64 0 0 28 -1','1 64 0 0 100 2','1 64 0 0 100','1 64 0 0 100 -1 x'):
            r = subprocess.run([BINARY,'valid','0','restart'],input=row,text=True,capture_output=True)
            self.assertEqual(r.returncode,2)
