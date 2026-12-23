"""Reset-aware diagnostics on real watch captures and broken record streams."""
from copy import deepcopy
from dataclasses import replace
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

from examples.reused_reply import ROOT, stimulus
from examples.shape_study import BASE, capture
from verify.watch import check
from verify.witness import diagnose, origins, parse, restore

WATCH = ROOT/'build/watch'


class Witness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c,_,_,cls.clean = next(capture(WATCH,[stimulus(0)]))
        cls.doc = json.loads((ROOT/'examples/cancelled.json').read_text())

    def test_masked_reuse(self):
        self.assertIsNone(diagnose(self.c,self.clean))
        fault = restore(self.doc,WATCH)
        self.assertEqual(fault[-1],self.clean[-1])
        with self.assertRaisesRegex(ValueError,'clock 55'):
            check(self.c,fault)
        self.assertEqual(diagnose(self.c,fault),self.doc)
        first = self.doc['first']
        self.assertEqual((first['record'],first['edge'],first['field']),(168,55,'value'))
        self.assertEqual(first['reference_lane'],0)
        o = first['reference_request']
        self.assertEqual((o['issued'],o['previous_slot'],o['previous_id']),(52,38,20))
        self.assertEqual((o['job'],o['tile'],o['extent'],o['wave']),(2,[0,2],[2,1],2))
        self.assertEqual(o['lanes'][0],dict(lane=0,matrix='A',row=0,col=2,bank=2))
        self.assertEqual(first['previous_transfer']['edge'],30)

    def test_old_and_duplicate_are_not_current_job(self):
        for prefix,edge,issued,job in [('drop 1 1 0',30,20,1),('hold-copy ',13,7,0),
                                       ('discard 0 0 0',23,6,0)]:
            bad = self.clean.copy()
            i = next(i for i,line in enumerate(bad) if line.startswith(prefix))
            head,v = bad[i].rsplit(' ',1)
            bad[i] = f'{head} {int(v)^1}'
            doc = diagnose(self.c,bad)
            f = doc['first']
            self.assertEqual((f['edge'],f['reference_request']['issued']),(edge,issued))
            self.assertEqual(f['reference_request']['job'],job)
            self.assertNotEqual(f['job'],job)
            self.assertEqual(restore(doc,WATCH),bad)

    def test_corrupt_wire_id_does_not_redirect_lookup(self):
        for index,field in enumerate(('tag','slot','sequence','lane','value'),1):
            bad = self.clean.copy()
            fields = bad[168].split()
            fields[index] = '99'
            bad[168] = ' '.join(fields)
            first = diagnose(self.c,bad)['first']
            self.assertEqual(first['field'],field)
            self.assertEqual(first['reference_request']['issued'],52)

    def test_every_deletion(self):
        edge = 0
        for i,line in enumerate(self.clean):
            bad = self.clean[:i]+self.clean[i+1:]
            doc = diagnose(self.c,bad)
            self.assertEqual((doc['first']['edge'],doc['first']['record']),(edge,i))
            self.assertEqual((doc['remove'],doc['insert']),(1,[]))
            if line.startswith(('tick ','tail ','reset ')):
                edge += 1

    def test_round_trip_arbitrary_edits(self):
        x = self.clean
        for lines in [[],x[:42],x+['unexpected'],['']+x,x[:40]+['','?']+x[41:],
                      x[:168]+['skip']+x[169:-1]+['end 127 1'],x[:-1]+['end 1']]:
            doc = diagnose(self.c,lines)
            self.assertEqual(restore(json.loads(json.dumps(doc)),WATCH),lines)
        self.assertEqual(diagnose(self.c,x+['extra'])['first']['reference_request'],None)

    def test_inconsistent_witness(self):
        for path,value in [(('schema',),'other'),(('baseline',),'x'),(('insert',),[]),
                           (('remove',),False),(('first','record'),-1),(('first','edge'),54),
                           (('first','reference_request','job'),1)]:
            d = deepcopy(self.doc)
            obj = d
            for k in path[:-1]:
                obj = obj[k]
            obj[path[-1]] = value
            with self.assertRaises(ValueError):
                restore(d,WATCH)

    def test_modes_and_spill(self):
        jobs = [replace(BASE,shape=(3,5,5),oldest=o,timing=m,width=1,sharing=s)
                for o,m in [(True,'direct'),(False,'direct'),(True,'serial'),(True,'overlap')]
                for s in ('','fill','greedy','credit')]
        for c,t,_,raw in capture(WATCH,jobs):
            self.assertIsNotNone(t)
            self.assertEqual(c,parse(c.line()))
            packets = [o for l,(_,_,o) in zip(raw,origins(c,raw),strict=True) if l.startswith('issue ')]
            self.assertEqual(packets[2]['round'],1)
            self.assertEqual(packets[2]['lanes'],[dict(matrix='A',row=1,col=0,lane=1,bank=1)])
            self.assertEqual(packets[-1]['tile'],[2,0])

    def test_cli(self):
        cmd = [sys.executable,'-B','-m','verify.witness']
        with tempfile.TemporaryDirectory() as d:
            job,trace = Path(d)/'job',Path(d)/'trace'
            job.write_text(self.c.line())
            trace.write_text('\n'.join(self.clean)+'\n')
            def run():
                return subprocess.run(cmd+['compare',job,trace],text=True,capture_output=True,cwd=ROOT)
            self.assertEqual(run().returncode,0)
            fault = subprocess.check_output(cmd+['replay','examples/cancelled.json'],cwd=ROOT)
            trace.write_bytes(fault)
            p = run()
            self.assertEqual(p.returncode,1)
            self.assertEqual(json.loads(p.stdout),self.doc)
            for broken in ['',BASE.line(),self.c.line()*2,self.c.line().strip()+' 2',
                           self.c.line().replace('shape','wrong')]:
                job.write_text(broken)
                p = run()
                self.assertEqual((p.returncode,p.stdout),(2,''))
