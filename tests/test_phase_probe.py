"""A skipped wait consumes one real grant and no extra packet."""
import subprocess
import unittest
from fractions import Fraction

from examples.phase_probe import (BINARY, MATRIX, STABLE, Hypotheses, check_prefix,
                                  d, events, parse, reference, replay)
from examples.panel_restart import JOBS, grant


class PhaseProbe(unittest.TestCase):
    def test_paired_break_even(self):
        results = []
        for motion in (STABLE,(100,-1)):
            case = '011',64,27,False,*motion,'accept',0
            a,b,c = [replay(*case,k) for k in range(3)]
            check_prefix(a,b,1)
            check_prefix(a,c,2)
            self.assertEqual((b.probe,c.probe),(155,475))
            results.append([a,b,c])
        fixed,moved = results
        self.assertEqual(fixed[0],moved[0])
        self.assertEqual([r.commit for r in fixed],[531,571,571])
        self.assertEqual([r.commit for r in moved],[531,523,529])
        self.assertEqual([max(r.commit-min(x.commit for x in group)
                              for group,r in zip(results,column)) for column in zip(*results)],[8,40,40])
        cost = fixed[1].commit-fixed[0].commit
        gain = moved[0].commit-moved[1].commit
        self.assertEqual(Fraction(cost,cost+gain),Fraction(5,6))
        self.assertEqual((moved[1].conflicts,fixed[1].conflicts),([179],[]))

    def test_held_response_alias(self):
        a,b = [replay('10',25,60,False,*motion,'accept',0,0) for motion in (STABLE,(188,1))]
        self.assertEqual(a.observed('accept'),b.observed('accept'))
        self.assertNotEqual(a.observed('valid'),b.observed('valid'))
        self.assertEqual((a.first[5],b.first[5],a.takes[5]),(213,214,214))

    def test_probe_hidden_by_ready(self):
        def pair(sensor):
            return [replay('11101',25,10,False,*motion,sensor,0,1)
                    for motion in (STABLE,(300,-1))]
        a,b = pair('accept')
        self.assertEqual(a.observed('accept'),b.observed('accept'))
        self.assertEqual((a.probe,b.probe,a.first[13],b.first[13],b.takes[13]),(394,394,419,418,419))
        self.assertEqual((a.conflicts,b.conflicts),([],[]))
        self.assertEqual([r.conflicts for r in pair('valid')],[[],[419]])

    def test_adjacent_and_absent(self):
        case = '1',63,59,False,188,1,'accept',1
        base = replay(*case,0)
        override = replay(*case,2)
        self.assertEqual((base.waits,override.waits,override.probe),([379,443,444],[379],443))
        check_prefix(base,override,2)
        absent = replay('1',63,59,False,*STABLE,'accept',1,2)
        self.assertEqual((absent.probe,absent.waits),(-1,[379]))
        with self.assertRaises(AssertionError):
            check_prefix(base,override._replace(probe=444),2)
        with self.assertRaises(AssertionError):
            check_prefix(base,override._replace(first=[0]+override.first[1:]),2)

    def test_first_or_second_changes_the_winner(self):
        case = '11101',63,11,False,100,-1,'accept',0
        rows = [replay(*case,k) for k in range(3)]
        self.assertEqual([r.commit for r in rows],[495,495,489])
        self.assertEqual([r.probe for r in rows],[-1,139,203])

    def test_wrap(self):
        for p,delta in ((0,-1),(63,1)):
            for reg in (False,True):
                for k in range(3):
                    case = '1110',64,p,reg,29,delta,'valid',1,k
                    self.assertEqual(reference(*case),replay(*case))

    def test_lane_order_and_count(self):
        for job in JOBS:
            x = grant(4,('10','011'),d.DEMO,job,0)+1
            y = grant(4,('10','011'),d.DEMO,job,x)+1
            lat = [24]*64
            lat[27] = 64
            def packets(k):
                run = d.replay('011',lat,x,y,'all',job,avoid=27,sensor='valid',
                               motion=(y+1,-1),recovery='restart',probe=k)
                return [(tile,lanes) for (tile,_,lanes),_,_ in events(run)]
            self.assertEqual(packets(0),packets(1))
            self.assertEqual(packets(0),packets(2))

    def test_corrupt_marker(self):
        lat = [24]*64
        lat[27] = 64
        run = d.replay('011',lat,14,28,'all',MATRIX,avoid=27,sensor='accept',
                       motion=(100,-1),recovery='restart',probe=1)
        for ordinal,t in ((1,156),(2,155),(True,155),(1,-1)):
            run['probe_wait'] = dict(ordinal=ordinal,clock=t)
            with self.assertRaisesRegex(AssertionError,'wrong probe record'):
                d.check(run,MATRIX,4,'011',lat,14,28,'all','elastic',False,27,
                        'accept',0,(100,-1),'restart',1)

    def test_bad_inputs(self):
        lat = [24]*64
        lat[27] = 64
        cmd = d.command(4,'011',lat,14,28,'all')
        opts = '--avoid-phase 27 --learn-phase valid --latency-step 100,1 --phase-recovery '
        for flags in ('--probe-wait 1',opts+'disable --probe-wait 1',
                      opts+'restart --probe-wait 0',opts+'restart --probe-wait 3'):
            result = subprocess.run(cmd+flags.split(),text=True,input=d.encode(*MATRIX)*2,capture_output=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn('probe',result.stderr)
        for rule,k in (('disable','1'),('restart','3'),('restart','01')):
            r = subprocess.run([BINARY,'accept','0',rule,k],input='',text=True,capture_output=True)
            self.assertEqual(r.returncode,2)
        with self.assertRaises(ValueError):
            Hypotheses(27,'valid',0,'1','restart',True)
        with self.assertRaises(AssertionError):
            parse('1 2')
