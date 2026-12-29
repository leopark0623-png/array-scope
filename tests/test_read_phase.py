"""Alternating read pin timing, paired slowdown and observation contract."""
from dataclasses import replace
import json
import subprocess
import sys
import unittest

from examples.input_watch import EXE
from examples.risk_reference import reference
from test_fixed_launch import run
from read_phase import study, compare, observe, profile


class PhaseTest(unittest.TestCase):
    def test_clock_one(self):
        for read in ('01','10'):
            for m in (0,3,127):
                args = ('--read-ready',read,'--lookup-gaps','1,1')
                result = run(m,'10001',*args,'--read-bypass','1')
                self.assertEqual(result.returncode,0,result.stderr)
                trace = json.loads(result.stdout)['trace']
                self.assertEqual([e['cycle'] for e in trace if 'sample_read' in e],[1])
                self.assertIs(trace[1]['sample_read'],read=='01')
                del trace[1]['sample_read']
                control = run(0 if read=='01' else m,'10001',*args)
                self.assertEqual(trace,json.loads(control.stdout)['trace'])

    def test_shifted_alias(self):
        rows = study(2,1,'row')[0]['01']
        for i,row in enumerate(rows):
            ref,_ = reference(2,1,'row',i,'01')
            self.assertEqual(ref,[[a.value,b.value] for a,b in row])
            for n in range(0,8,2):
                self.assertEqual(row[n],row[n+1])
            self.assertEqual(row[1][1].value,0)

    def test_failure_and_recovery(self):
        report = compare(4,3,'row',60,check=True)
        self.assertFalse(report['reuse_safe'])
        self.assertEqual(report['reuse_cases']['loss']['ends'],[430,512])
        p = replace(profile(3,3),read='01')
        observed = observe(4,3,p,'row',start_mask=3,decision_delay=2,read_bypass=True,
                           gap=(0,0),latency_step=(41,2),latency_step2=(330,3))
        self.assertEqual(observed[0],430)
        self.assertEqual(report['shared']['selected']['finish'],520)
        self.assertEqual(report['bypass']['selected'],dict(finish=518,loss=60,mask=3,delay=2))
        self.assertEqual(report['bypass']['cases']['01']['loss']['value'],0)

    def test_thresholds(self):
        for cap,shared,gate in ((51,176,176),(52,176,172),(54,172,172)):
            result = compare(2,1,'row',cap)
            self.assertEqual(result['shared']['selected']['finish'],shared)
            self.assertEqual(result['bypass']['selected']['finish'],gate)
        for changes in (0,1):
            result = compare(2,1,'row',0,changes,True)
            for mode in ('shared','bypass'):
                self.assertEqual(result[mode]['selected']['loss'],0)
                for cases in result[mode]['cases'].values():
                    self.assertTrue(all(len(c['cuts'])<=changes for c in cases.values()))

    def test_bad_options(self):
        for read in ('11','101','1'):
            result = run(3,'10001','--read-ready',read,'--read-bypass','1')
            self.assertEqual(result.returncode,2)
            self.assertIn('--read-bypass',result.stderr)
        for args in ([],['--start-mask','3']):
            result = subprocess.run([EXE,'--resume','1','--trace','1','--read-ready','10','--read-bypass','1',*args],
                                    text=True,capture_output=True)
            self.assertEqual(result.returncode,2)
            self.assertIn('--read-bypass',result.stderr)
        self.assertEqual(subprocess.run([sys.executable,'-B','read_phase.py','2','1','row','-1'],
                                        capture_output=True).returncode,2)
