"""Online copy service against independent response, byte and deadline checks."""
from collections import Counter
from dataclasses import replace
from itertools import product
import subprocess
import unittest

from examples.parity_panel import batch_run, inspect
from examples.read_delay import capture
from examples.replay_size import example, FLAGS, WATCH
from examples.rolling_panel import audit_deadlines, records, times
from verify.watch import predict
from verify.witness import parse


def job(delay=61, mask='1', second=1, **kw):
    return replace(example(), sharing='rolling', delay=delay, mask=mask, second=second, **kw)


class Rolling(unittest.TestCase):
    def test_gap_and_tail(self):
        c = job()
        self.assertEqual(parse(c.line()), c)
        for p in (False, True):
            ev, _ = capture(c, p, 1)
            self.assertEqual(times(ev), ([5,66],[16,67],[16,67]) if not p else
                                        ([6,68],[17,69],[17,69]))
            self.assertEqual(ev[-1], f'end {69+2*p} -25184')
        ev, _ = capture(job(2), True, 1)
        self.assertEqual(ev[-2:], ['tail 18','end 12 -25184'])
        self.assertEqual(times(ev)[1], [17,18])

    def test_collision(self):
        c = job(10,'1011')
        old, _ = capture(replace(c,sharing='greedy'), True, 1)
        new, _ = capture(c, True, 1)
        self.assertEqual(times(old)[0], [6,18])
        self.assertEqual(times(new), ([6,19],[17,20],[18,20]))
        self.assertEqual((old[-1],new[-1]), ('end 21 -25184','end 22 -25184'))

    def test_reset_while_locked(self):
        for c, start, finish in [(job(10,'0111',17),'hold-copy','discard'),
                                 (job(9,'1110',16),'hold','drop')]:
            ev, _ = capture(c, True, 1)
            i = ev.index(f'reset {c.second}')
            self.assertEqual(ev[i-2].split()[0], start)
            self.assertEqual(ev[i+1], finish+' '+ev[i-2].split(' ',1)[1])
            audit_deadlines(c,ev)

    def test_limits(self):
        c = job(lifetime=14)
        capture(c, True, 1)
        with self.assertRaisesRegex(ValueError,'insufficient rolling'):
            replace(c,lifetime=13)
        for line, reason in [(c.line().replace('double 14','double 13'),'insufficient rolling'),
                             (job(10,'1011',stalls=0).line(),'copy stall'),
                             (job(9,'1110',16,stalls=0).line(),'original stall'),
                             (job(9,'1',16,resets=0).line(),'copy reset')]:
            r = subprocess.run([WATCH,'--packed','--slow-read','1'],input=line,
                               text=True,capture_output=True,timeout=5)
            self.assertEqual(r.returncode,2)
            self.assertIn(reason,r.stderr)
            with self.assertRaisesRegex(ValueError,reason):
                list(predict(parse(line),packed=True,slow_read=1))

    def test_reset_phases(self):
        jobs = [job(d,m,t,lifetime=14) for d,m,t in product(
            (9,10,11,61),('1','1011','1101','0111','1110'),range(1,16))]
        for p,flag in enumerate(FLAGS):
            result = batch_run(WATCH,jobs,flag,'--slow-read','1')
            ends = inspect(jobs,result,bool(p),Counter(),slow_read=1)
            self.assertNotIn(None,ends)
            for c,events in zip(jobs,records(result[0]),strict=True):
                audit_deadlines(c,events)

    def test_late_reset(self):
        c = job(9,'1',16,lifetime=14)
        r = subprocess.run([WATCH,'--sideband','--slow-read','1'],input=c.line(),
                           text=True,capture_output=True,timeout=5)
        self.assertEqual(r.returncode,2)
        self.assertIn('reset scheduled after publication',r.stderr)
        with self.assertRaisesRegex(ValueError,'reset after publication'):
            list(predict(c,slow_read=1))

    def test_study(self):
        import json
        from examples.rolling import HERE, totals, witnesses
        data = json.loads((HERE/'rolling_panel.json').read_text())
        stats = totals(data)
        self.assertEqual(stats['pairs'],22320)
        self.assertEqual(stats['max_delay'],1)
        self.assertEqual(stats['delayed'],442)
        self.assertEqual(stats['new_clocks']-stats['old_clocks'],6933)
        self.assertEqual(witnesses()['gap']['greedy']['end'],None)
        data['0/1']['over_cap'] -= 1
        with self.assertRaisesRegex(ValueError,'changed cohort'):
            totals(data)

    def test_contract_grid(self):
        # Python uses a finite adversarial game. Exercise the C++ admission
        # test on both sides of each transition with an all-ready suffix.
        for a,b,s,r in product((1,2,5,11),(1,3,12),(0,1,3),(0,2)):
            base = job(3,echo_delay=a,second_delay=b,stalls=s,resets=r)
            for h in range(max(a,b),21):
                try:
                    c = replace(base,lifetime=h)
                except ValueError as error:
                    self.assertIn('insufficient rolling',str(error))
                    line = base.line().replace('double 20',f'double {h}')
                    result = subprocess.run([WATCH,'--packed','--slow-read','1'],input=line,
                                            capture_output=True,text=True,timeout=5)
                    self.assertEqual(result.returncode,2,line)
                    self.assertIn('insufficient rolling',result.stderr)
                else:
                    ev, _ = capture(c,True,1)
                    audit_deadlines(c,ev)
                    break
            else:
                self.fail('no accepted contract')
