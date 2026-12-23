"""Matched work, cancellation, clock sensitivity and corrupt timing evidence."""
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.read_delay import MODES, PHASE, ROOT, SPILL, WATCH, WINDOW, capture, pair
from verify.source_bytes import audit
from verify.watch import Case, check, predict


class ReadDelay(unittest.TestCase):
    def test_calendar_control(self):
        for n, times in [(6,(86,90)), (5,(86,91)), (65535,(28,31))]:
            r = pair(WINDOW, n)
            self.assertEqual(tuple(r[k]['clocks'] for k in MODES), times)
            for k in MODES:
                reads = r[k]['reads']
                self.assertEqual(len(reads), 9)
                self.assertEqual([x['index'] for x in reads if x['delay']==59],
                                 [n] if n<9 else [])
                self.assertEqual(reads[6]['tile'], [0,4])
        for p in (False, True):
            # Neither calendar window may leak into the control.
            self.assertEqual(capture(WINDOW,p,6), capture(replace(WINDOW,shift=3),p,6))

    def test_spill_survives_reset(self):
        r = pair(SPILL, 2)
        for k in MODES:
            row = r[k]
            delayed = [x for x in row['reads'] if x['delay']==8]
            self.assertEqual([(x['job'],x['issued']) for x in delayed], [(0,8),(1,18),(2,28)])
            for x in delayed:
                self.assertEqual(x['round'],1)
                self.assertEqual(x['lanes'], [dict(lane=1,matrix='A',row=1,col=0,bank=1)])
            drops = [(t,row['reads'][i]['issued']) for t,i,op in row['responses'] if op=='drop']
            self.assertIn((16,8), drops)
            self.assertIn((26,18), drops)

    def test_ready_phase(self):
        for mask, times in [('1',(77,78)), ('1011',(82,79)), ('0111',(78,78)),
                            ('1101',(83,83)), ('1110',(77,84))]:
            c = replace(PHASE,mask=mask)
            r = pair(c,0)
            self.assertEqual(tuple(r[k]['clocks'] for k in MODES), times)
            self.assertEqual(tuple(len(r[k]['beats']) for k in MODES), (16,17))
            if mask=='1011':
                self.assertIn([70,0,'discard'], r['sideband']['responses'])
                self.assertIn([70,5,'take'], r['packed']['responses'])
                self.assertIn([71,5,'take'], r['sideband']['responses'])

    def test_registered_and_unproven(self):
        for mode in ('serial','overlap'):
            for packed in (False,True):
                registered = replace(WINDOW, depth=4, width=1, oldest=True, timing=mode)
                capture(replace(registered, delay=12), packed, 0)
                lines = subprocess.check_output([WATCH,'--'+MODES[packed],'--slow-read','0'],
                                                input=registered.line(),text=True,timeout=10).splitlines()
                self.assertEqual(lines[-1],'unproven')
                check(registered,lines,packed=packed,slow_read=0)
        c = replace(PHASE,shape=(1,2,1),first=3,second=10,width=4,delay=56,
                    oldest=True,timing='overlap',skew=0)
        lines = subprocess.check_output([WATCH,'--slow-read','0'],input=c.line(),
                                        text=True,timeout=10).splitlines()
        self.assertEqual(lines[-1],'unproven')
        check(c,lines,slow_read=0)

    def test_bad_index(self):
        simple = Case(2,4,'1',3,8)
        for flags in ([],['0','--slow-read','1'],['-1'],['65536'],['-0'],['4a'],
                      ['+1'],[''],['9'*30]):
            p = subprocess.run([WATCH,'--slow-read',*flags], input=WINDOW.line(),
                               capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,2,flags)
            self.assertNotIn('end ',p.stdout)
        with self.assertRaises(subprocess.CalledProcessError):
            subprocess.run([WATCH,'--slow-read','0'], input=simple.line(), capture_output=True,
                           text=True,timeout=10,check=True)
        for c,n in [(simple,0),(WINDOW,-1),(WINDOW,False),(WINDOW,65536)]:
            with self.assertRaises(ValueError):
                list(predict(c,slow_read=n))

    def test_corrupt_record_and_cli(self):
        events,raw = capture(WINDOW,True,6)
        i = events.index('latency 6 59')
        for edit in [[], ['latency 6 1'], ['latency 5 59'], [events[i]]*2]:
            bad = events[:i]+edit+events[i+1:]
            with self.assertRaises(ValueError):
                audit(WINDOW, raw, bad, packed=True, slow_read=6)
        with TemporaryDirectory() as tmp:
            f = Path(tmp)/'capture.json'
            f.write_text(json.dumps({'probe':dict(stimulus=WINDOW.line(),raw=raw,events=events)}))
            args = [sys.executable,'-B','-m','verify.source_bytes',str(f),'--case','probe',
                    '--packed','--slow-read']
            for n,code in [('6',0),('5',2)]:
                p = subprocess.run([*args,n],text=True,capture_output=True,cwd=ROOT,timeout=15)
                self.assertEqual(p.returncode,code,p.stderr)
