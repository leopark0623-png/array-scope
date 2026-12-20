"""Independently reconstruct pending bytes and visible INT32 results."""
from copy import deepcopy
import json
from pathlib import Path
import random
import unittest

from test_model import encode, invoke, operands
from test_replace import calendar
from verify.stores import audit, jobs_from

DIR = Path(__file__).resolve().parents[1]/'examples'
DATA = (DIR/'bank.txt').read_text()
FLAGS = '--resume 1 --replace 1 --trace 1 --size 2 --bandwidth 3 --write-ready 01 --commit-ready 00001'


def run(text,flags):
    proc = invoke(text,*flags.split())
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    return json.loads(proc.stdout)


class StoreTests(unittest.TestCase):
    def test_permutations_and_cold_restart(self):
        rng = random.Random(17351)
        for i in range(72):
            def job():
                return operands(*(rng.randint(1,7) for _ in range(3)),rng)
            pair = job(),job()
            data = ''.join(encode(*j) for j in pair)
            d,order,width = rng.randint(1,4),('row','col','snake')[i%3],(1,2,3,5,8,65536)[i//3%6]
            opts = d,order,3,width,7,1,'001','010','001'
            log = calendar(pair[0],0,0,*opts)[2]
            t = rng.choice([e['cycle'] for e in log if e['panel'] in ('C','K')]+[len(log)])
            flags = (f'--resume 1 --replace 1 --trace 1 --size {d} --order {order} --cache 3 '
                     f'--bandwidth {width} --reset-at {t} --stage 7 --stalls 1 '
                     '--read-ready 001 --write-ready 010 --commit-ready 001')
            r = run(data,flags+' --audit-output 1')
            report = audit(r,jobs_from(data))
            self.assertIsNone(report['first_store'])
            self.assertFalse(report['visible_errors'] or report['snapshot_drift'])
            r.pop('stores')
            self.assertEqual(r,run(data,flags))

    def test_discarded_and_published_are_distinct(self):
        jobs = jobs_from(DATA)
        r = run(DATA,FLAGS+' --reset-at 8 --audit-output 1')
        self.assertEqual(r['stores'][5],[7,5,224])
        self.assertEqual(r['stores'][11],[15,5,0])
        self.assertEqual(audit(r,jobs)['committed_at'],19)
        old = deepcopy(r)
        old['stores'][5][2] = 0
        report = audit(old,jobs)
        self.assertEqual(report['first_store']['generation'],0)
        self.assertEqual(report['visible_errors'],[])
        snap = deepcopy(r)
        snap['c'][1][0] = 57376
        report = audit(snap,jobs)
        self.assertIsNone(report['first_store'])
        self.assertEqual(report['snapshot_drift'],[5])
        snap['stores'][11][2] = 224
        report = audit(snap,jobs)
        self.assertEqual(report['snapshot_drift'],[])
        self.assertEqual(report['visible_errors'],[5])
        self.assertEqual(report['first_store']['previous'],(7,224))

    def test_protocol_rejections(self):
        r = run(DATA,FLAGS+' --reset-at 8 --audit-output 1')
        jobs = jobs_from(DATA)
        for tick,key,value in [(5,'offset',1),(6,'ready',True),(7,'data','ff00ff'),
                               (8,'pending',6),(8,'ready',True),(13,'generation',0),
                               (18,'visible',1),(19,'ready',False)]:
            bad = deepcopy(r)
            bad['trace'][tick][key] = value
            with self.assertRaises(ValueError):
                audit(bad,jobs)
        for event in ([14,5,0],[15,6,0],[15,5,256],None):
            bad = deepcopy(r)
            bad['stores'][11] = event
            with self.assertRaises(ValueError):
                audit(bad,jobs)
        for flags in ['--audit-output 1','--resume 1 --trace 1 --audit-output 1',
                      '--resume 1 --replace 1 --reset-at 0 --audit-output 1']:
            self.assertEqual(invoke(DATA,*flags.split()).returncode,2)
        for bad in ['',DATA+'7',DATA.replace('127','128'),DATA[:-2]]:
            with self.assertRaises(ValueError):
                jobs_from(bad)

    def test_boundaries_and_recorded_injection(self):
        js = (DIR/'bank.js').read_text().split(' = ',1)[1]
        rows = json.loads(js.rstrip().removesuffix(';'))
        self.assertEqual(len(rows),113)
        self.assertEqual([sum(x['first'] is not None for x in rows if x['width']==w)
                          for w in range(1,9)],[12,4,4,0,2,2,2,0])
        cuts = {x['reset']:x for x in rows if x['width']==3}
        for t,discarded,first,end in [(8,6,15,19),(9,6,17,24),(10,8,None,24),
                                      (14,8,None,24),(15,0,None,14)]:
            row = cuts[t]
            self.assertEqual((row['discarded'],row['first'] and row['first']['clock'],
                              row['commit']),(discarded,first,end))
        self.assertEqual(cuts[8]['published'],'0c00000020e00000')
        self.assertTrue(cuts[9]['ready'] and cuts[14]['ready'])
        self.assertEqual(cuts[15]['published'],'80c0ffff00e0ffff')
