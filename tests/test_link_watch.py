"""Reset, ownership and period-sensitive response regressions."""
from copy import deepcopy
from random import Random
import subprocess
import unittest

from examples.link_watch import DOT, EXE, SMALL, Link, Policy, capture, run
from test_model import operands
from verify.bank_watch import audit
from verify.return_path import audit as check_port


class LinkTests(unittest.TestCase):
    def test_drain_tradeoff(self):
        p = DOT._replace(mask='10')
        for z,expected in [(5,[23,15]),(7,[17,19])]:
            cycles = []
            for mode in ('drain','tagged'):
                link = Link(mode,(1,1,z))
                r = run(SMALL,p,watch=5,link=link)
                cycles.append(len(r['trace']))
                self.assertEqual(r['return_path']['payload_bytes'],4 if mode=='drain' else 8)
                self.assertEqual(r['cancelled']['issued'],2)
                r.pop('advance_watch')
                self.assertEqual(r,run(SMALL,p,watch=0,link=link))
            self.assertEqual(cycles,expected)

    def test_second_collision(self):
        # Live issue 6 is accepted at 10. The next request, issued on
        # that same clock, ties the old response at 11 while ready is low.
        r = run(SMALL,DOT._replace(mask='10'),watch=5,link=Link('tagged',(3,1,9)))
        self.assertEqual(capture(r),(17,2,11,12,6,9,10,10,13,14))

    def test_outstanding_at_completion(self):
        r = run(SMALL,DOT,watch=5,link=Link('tagged',(1,1,64)))
        self.assertEqual(r['return_path']['outstanding'],2)
        self.assertEqual(r['return_path']['drop'],-1)
        self.assertTrue(all('stale' not in e for e in r['trace']))

    def test_cold_restarts(self):
        job = operands(3,3,3,Random(17))
        for mode in ('serial','elastic'):
            p = DOT._replace(stalls=True,reset=-1,mode=mode,mask='001',write='01',read='101')
            for policy in ('tagged','drain'):
                link = Link(policy,(3,1,9))
                n = len(run(job,p,watch=5,link=link)['trace'])
                for t in range(n+2):
                    r = run(job,p._replace(reset=t),watch=5,link=link)
                    self.assertEqual('cancelled' in r,t<n)
                    check_port(r,r['responses'])

    def test_clipped(self):
        rng = Random(217)
        for i in range(100):
            job = operands(rng.randint(1,7),rng.randint(1,10),rng.randint(1,7),rng)
            p = Policy(size=rng.choice((2,3,4)),a=rng.randrange(4),b=rng.randrange(4),
                       mode=rng.choice(('serial','elastic')),mask=rng.choice(('1','01','10000','0011')),
                       stalls=bool(i%2),reset=rng.randint(0,100))
            link = Link(rng.choice(('tagged','drain')),tuple(rng.randint(1,14) for j in range(5)))
            r = run(job,p,watch=5,link=link)
            check_port(r,r['responses'])

    def test_tamper(self):
        p = DOT._replace(mask='10')
        link = Link('tagged',(1,1,5))
        r = run(SMALL,p,watch=5,link=link)
        for keys,value in [(('trace',7,'stale','issued'),6),(('trace',7,'stale','ready'),0),
                           (('trace',8,'stale','lanes',0,1),-1),(('trace',8,'response'),{}),
                           (('trace',9,'response','issued'),2),(('cancelled','issued'),-1),
                           (('return_path','peak'),1),(('return_path','drop'),9),
                           (('advance_watch','first'),{'cycle':7})]:
            bad = deepcopy(r)
            dest = bad
            for key in keys[:-1]:
                dest = dest[key]
            dest[keys[-1]] = value
            with self.assertRaises(ValueError):
                audit(bad,SMALL,p,link=link)

    def test_reject(self):
        base = '--resume 1 --trace 1 --order snake --check-advance 5 --bandwidth 2'
        banks = ' --banks 2 --copy-width 2 --response elastic'
        path = banks+' --return-path tagged --latency 2'
        for flags in ('',banks,path+' --stage 1',path+' --credits 2',path+' --replace 1',
                      path+' --split-words 1',path+' --recycle 1'):
            proc = subprocess.run([EXE,*(base+flags).split()],input='1 1 1 1 1',text=True,
                                  capture_output=True)
            self.assertNotEqual(proc.returncode,0)
            self.assertFalse(proc.stdout)
