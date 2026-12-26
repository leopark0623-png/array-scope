"""Differential tests using the C++ producer, Python ledger and offline checker."""
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.peer_audit import DATA, ROOT, TINY, workload, measure
from verify.peer_audit import FIELDS, LIMIT, audit, export, parse, pack


def samples():
    return json.loads(DATA.read_text().removeprefix('const peerAuditData = ').removesuffix(';\n'))


def js_check(texts):
    program = """
    const check=require('./examples/peer_audit-check.js').check;
    const texts=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
    process.stdout.write(JSON.stringify(texts.map(text=>{
      try {
        const {status,edge,changes,prefix}=check(text);
        return [status,edge,changes,prefix];
      } catch(e) {return 'invalid';}
    })));
    """
    return json.loads(subprocess.check_output(['node','-e',program],cwd=ROOT,
                                              input=json.dumps(texts),text=True,timeout=60))


class AuditTest(unittest.TestCase):
    def test_mutant_prefix(self):
        data = samples()
        for name,edge,wrong in [('tiny',3,1),('burst',53,2)]:
            self.assertEqual(audit(data[name]).status,'match')
            fault = data[name+'Fault']
            result = audit(fault)
            self.assertEqual(result.edge,edge)
            self.assertEqual(result.changes,{'return_id':[wrong,0]})
            self.assertEqual(audit(result.prefix),result)
            meta,cfg,rows = parse(result.prefix)
            self.assertEqual(len(rows),edge+1)
            self.assertEqual(audit(pack(meta,rows[:-1])).status,'prefix')
            self.assertEqual(audit(fault.replace('\n','\r\n')),result)

    def test_every_column_and_edge(self):
        # One controlled change in every cell of the short, clean capture.
        meta,cfg,rows = parse(samples()['tiny'])
        self.assertEqual(len(rows),96)
        for t,(_,_,signals) in enumerate(rows):
            for col,field in enumerate(FIELDS):
                old = signals[col]
                signals[col] += 1
                report = audit(pack(meta,rows))
                self.assertEqual((report.edge,report.changes),(t,{field:[old,old+1]}))
                signals[col] = old

    def test_first_edge_and_simultaneous_faults(self):
        meta,_,rows = parse(samples()['tinyFault'])
        rows[3][2][8] = 1
        rows[9][2][3] = 4
        report = audit(pack(meta,rows))
        self.assertEqual(report.changes,{'return_id':[1,0],'return_fire':[0,1]})
        self.assertEqual(report.edge,3)
        # Structural failure anywhere takes precedence over signal differences.
        with self.assertRaises(ValueError):
            audit(pack(meta,rows).replace('\n9,','\n10,'))

    def test_schema_and_drain(self):
        text = samples()['tiny']
        meta,_,rows = parse(text)
        bad = [text[:-40],text+'0\n',text.replace('full','cut'),text.replace('AS1','AS2'),
               text.replace('edge,issue','cycle,issue'),text.replace(',oldest,',',other,'),
               text.replace('3/1','3/0'),text.replace('3/1','3/257'),
               text.replace('3/1','3/1'*33),text.replace('10000,3,7','00000,3,7'),
               text.replace(',rr,',',noop,'),text.replace('\n2,','\n02,'),
               text.replace('\n0,-1,-1','\n0,0,-1'),text.replace('\n0,-1,-1','\n0,0,4'),
               text.replace('\n0,-1,-1','\n0,true,0'),text.replace('\n0,-1,-1','\n0,0.0,0'),
               text.replace(',0\n',',4294967296\n',1),text.replace('\n1,','\n2,'),
               text.replace('\n1,','\n1,0,'),pack(meta,rows[:4]),'','é',text+'\n']
        rows[0]=(0,0,rows[0][2])
        # Inconsistent pair is always a framing error.
        bad.append(pack(meta,rows).replace('\n0,0,0,','\n0,-1,0,'))
        for s in bad+['0'*(LIMIT+1)]:
            with self.assertRaises(ValueError):
                audit(s)
        self.assertEqual(js_check(bad),['invalid']*len(bad))

    def test_capture_limits(self):
        meta,_,rows = parse(samples()['tiny'])
        idle = (-1,-1,[-1,-1,0,0,0,-1,0,-1,0,-1,-1,-1,0,0,0,0])
        rows.extend([idle]*(8192-len(rows)))
        full = pack(meta,rows)
        extra = pack(meta,rows+[idle])
        self.assertEqual(audit(full).status,'match')
        with self.assertRaises(ValueError):
            audit(extra)
        meta[1] = 'prefix'
        first = pack(meta,rows[:1])
        self.assertEqual(audit(first).status,'prefix')
        rows[0][2][-1] = 4294967295
        wrong = pack(meta,rows[:1])
        self.assertEqual(audit(wrong).changes,{'buffered':[0,4294967295]})
        self.assertEqual(js_check([full,extra,first,wrong]),[
            ['match',8191,{},''],'invalid',['prefix',0,{},''],
            ['mismatch',0,{'buffered':[0,4294967295]},wrong]])

    def test_busy_issue_tag(self):
        meta,_,rows = parse(samples()['tiny'])
        self.assertEqual(rows[5][:2],(0,0))
        rows[6] = (1,0,rows[6][2])
        text = pack(meta,rows)
        with self.assertRaisesRegex(ValueError,'busy trace tag'):
            audit(text)
        self.assertEqual(js_check([text]),['invalid'])

    def test_cross_language(self):
        source = workload()
        rng = Random(159)
        texts = list(samples().values())
        for mode,arb,depth in product(('ordered','tagged','oldest'),('rr','fixed'),range(1,9)):
            def mask():
                return ''.join(rng.choices('001',k=rng.randrange(8)))+'1'

            pattern = tuple(rng.randint(1,30) for _ in range(5))
            cfg = replace(TINY,service=(mask(),mask()),resets=(10,27,48,52,70),
                          reader_tags=rng.randint(2,4),retry=rng.randint(1,90),
                          peer=(arb,17,5,pattern[0],3,depth,mask(),mode,pattern))
            clean = export(measure(*source,cfg),cfg)
            self.assertEqual(audit(clean).status,'match')
            meta,_,rows = parse(clean)
            t = rng.randrange(len(rows))
            rows[t][2][rng.randrange(len(FIELDS))] += 1
            fault = pack(meta,rows)
            self.assertEqual(audit(fault).edge,t)
            texts.extend((clean,fault))
        for s,other in zip(texts,js_check(texts),strict=True):
            r = audit(s)
            self.assertEqual(other,[r.status,r.edge,r.changes,r.prefix])

    def test_cli_preserves_input(self):
        with TemporaryDirectory() as td:
            src,dst = Path(td)/'capture.csv',Path(td)/'prefix.csv'
            def run(*args):
                return subprocess.run([sys.executable,'-B','examples/peer_audit.py',*args],
                                      cwd=ROOT,capture_output=True,text=True,timeout=15)
            original = run('--export','tinyFault').stdout
            src.write_text(original)
            self.assertEqual(run('--check',src,'--prefix',src).returncode,2)
            self.assertEqual(run('--check',src,'--prefix',dst).returncode,1)
            self.assertEqual(src.read_text(),original)
            self.assertEqual(run('--check',dst).stdout,run('--check',src).stdout)
            self.assertEqual(run('--check',src,'--prefix',dst).returncode,2)
            src.write_text(samples()['tiny'])
            self.assertEqual(run('--check',src).returncode,0)
            src.write_text(src.read_text().replace(',full,',',prefix,'))
            self.assertEqual(run('--check',src).returncode,3)
            src.write_text('bad')
            self.assertEqual(run('--check',src).returncode,2)
