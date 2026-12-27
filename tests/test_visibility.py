"""Check bounds, malformed traces, truncated captures and irregular service."""
from dataclasses import replace
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.visibility import BASE, inspect, instrument, scenario, workload
from verify.visibility import HEADER, Watch, audit, opening

IDLE = [-1,0,0,0]
LATE = Path(__file__).resolve().parents[1]/'examples'/'late_sink.csv'


class Deadlines(unittest.TestCase):
    def test_service_calendar(self):
        for length in range(1,8):
            for bits in product('01', repeat=length):
                mask = ''.join(bits)
                if '1' not in mask:
                    continue
                for start in range(2*length):
                    slots = [t for t in range(start,start+4*length) if mask[t%length]=='1']
                    for k in range(1,5):
                        self.assertEqual(opening(mask,start,k),slots[k-1])

    def armed(self):
        w = Watch(replace(BASE, ready='1'))
        w.step(0,False,[0,37,0,1])
        self.assertEqual(w.step(1,True,IDLE),'pending')
        self.assertEqual(w.deadline,31)
        for t in range(2,w.deadline):
            self.assertEqual(w.step(t,False,IDLE),'pending')
        return w

    def test_inclusive_deadline(self):
        w = self.armed()
        self.assertEqual(w.step(31,False,[0,37,0,1]),'clear')
        self.assertIsNone(w.origin)
        w = self.armed()
        self.assertEqual(w.step(31,False,IDLE),'timeout')
        self.assertEqual(w.step(32,True,IDLE),'timeout')
        self.assertEqual(w.alarm,31)
        w = self.armed()
        self.assertEqual(w.step(31,True,IDLE),'pending')
        self.assertEqual(w.origin,1)
        self.assertGreater(w.deadline,31)

    def test_capture_prefix(self):
        lines = LATE.read_text().splitlines()
        for length in range(1,len(lines)):
            result = audit(scenario(8),lines[:length+1])
            if length <= 75:
                self.assertEqual(result['status'],'clear')
            elif length <= 105:
                self.assertEqual(result['status'],'pending')
                self.assertEqual(result['deadline'],113 if length<=88 else 153)
            else:
                self.assertEqual((result['status'],result['alarm']),('protocol',105))
        with self.assertRaises(ValueError):
            audit(scenario(8), lines+['bad suffix'])

    def test_control_errors(self):
        for beat in [[0,1,1,1],[1,3,0,1],[0,1,0,0]]:
            self.assertEqual(Watch(BASE).step(0,False,beat),'protocol')
        w = Watch(BASE)
        w.step(0,False,IDLE)
        w.step(1,False,[0,1,0,0])
        self.assertEqual(w.step(2,False,[0,2,0,1]),'protocol')
        self.assertEqual(Watch(BASE).step(0,True,[0,2,0,1]),'protocol')

    def test_invalid_inputs(self):
        for cfg in [replace(BASE,reader_tags=3),replace(BASE,keep_head=True),
                    replace(BASE,service=('000','1')),replace(BASE,retry=0),
                    replace(BASE,sink_bits=16),replace(BASE,recovery='cooldown')]:
            with self.assertRaises(ValueError):
                Watch(cfg)
        for lines in [[],[HEADER],['typo','0,0,-1,0,0,0'],[HEADER,'1,0,-1,0,0,0'],
                      [HEADER,'0,1,-1,1,0,0'],[HEADER,'0,0,0,256,0,1'],
                      [HEADER,'0,0,0,0,0'],[HEADER,'0,2,0,0,0,0']]:
            with self.assertRaises(ValueError):
                audit(BASE,lines)

    def test_shared_service(self):
        source = workload()
        hits = 0
        with TemporaryDirectory() as folder:
            binary = instrument(folder)
            for policy, req, ret, latency, ready in product(
                    ('rr','fixed'), ('1','00101'), ('0101','1000000'), ((3,7),(11,1)),
                    ('1011','00001')):
                cfg = replace(BASE, service=(req,ret), first=latency[0], retry=latency[1],
                              ready=ready, peer=(policy,16,0,3,0,4,'101','oldest',(3,1)))
                # Select an interrupted word independently for each schedule.
                from examples.sink_trigger import reference
                t = next(t for t,beat in enumerate(reference(*source[:2],cfg))
                         if beat[0]==0 and beat[3])
                for offsets in [(1,), (1,2), (1,2,5)]:
                    case = inspect(source,binary,replace(cfg,resets=tuple(t+d for d in offsets)),
                                   check_clean=True)
                    self.assertIsNotNone(case)
                    hits += 1
        self.assertEqual(hits,96)
