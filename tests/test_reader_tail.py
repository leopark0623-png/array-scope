"""Cross-stream checks with a common origin and a reader that can outlive B."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from reader_tail import EDGE, PAGE, capture, decode, first, save, sweep

ROOT = PAGE.parent


class Handoff(unittest.TestCase):
    def test_grid(self):
        *lines,summary = subprocess.check_output([ROOT/'build/retry-probe'],text=True).splitlines()
        self.assertEqual(len(lines),1134)
        self.assertTrue(summary.startswith('total '))
        count = Counter()
        for line in lines:
            rows,meta = capture(line)
            count.update(x[1] for x in rows)
            count['held'] += sum(x[-1]>0 for x in rows)
            count['words'] += sum(x[-2] for x in rows)
            count['late'] += meta['release']>meta['commit']
            count['tie'] += meta['release']==meta['commit']
            count['max'] = max(count['max'],meta['finish']-meta['commit'])
        self.assertEqual(count,dict(A=8172,pause=13336,B=216108,drain=500,
                                    held=4477,words=3032,late=30,tie=2,max=45))

    def test_phases(self):
        data = sweep()
        self.assertEqual(data,json.loads(PAGE.read_text().split('const phases=')[1].split(';')[0]))
        self.assertEqual([i for i,x in enumerate(data) if x['finish']==554],[9,11])
        self.assertEqual([i for i,x in enumerate(data) if x['finish']==608],[8])
        slow,fast = [capture(phase=i)[0] for i in (8,9)]
        self.assertEqual(first(slow,fast),[69,458,'accepted',1,0])
        self.assertEqual([x[:13] for x in slow if x[1]!='drain'],[x[:13] for x in fast])
        self.assertEqual(data[8]['lost'],[488,548])
        self.assertEqual(data[8]['taken'],[458,518,578,608])
        self.assertEqual(data[9]['taken'],[459,489,519,549])
        self.assertEqual(slow[-2][-6:],[0,2,3,0,0,16])
        self.assertEqual(slow[-1][-6:],[0,2,3,0,1,0])
        for i,x in enumerate(data):
            self.assertEqual(len(x['taken']),4)
            self.assertTrue(all(t%30==i for t in x['taken']+x['lost']))

    def test_gap(self):
        base = capture(EDGE,release=532)[0]
        later = capture(EDGE,release=532,pause=4)[0]
        self.assertEqual(first(base,later),[11,542,'stage','B','pause'])
        self.assertEqual(first(base,base[:11]+base[12:]),[11,542,'coverage',542,543])
        early = capture(EDGE,release=147)[0]
        self.assertEqual(first(early,base),[5,536,'ready',1,0])
        for gap in (0,1,64):
            rows,_ = capture(EDGE,release=532,pause=gap)
            self.assertEqual(sum(x[1]=='pause' for x in rows),gap)

    def test_prefix(self):
        base,_ = capture(phase=8)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            def compare(name,code):
                prefix = path/(name+'.json')
                out = subprocess.run([sys.executable,'-B',ROOT/'tests/reader_tail.py',
                                      '--compare',path/name,'--prefix',prefix],
                                     capture_output=True,text=True)
                self.assertEqual(out.returncode,code,out.stderr)
                if code!=1:
                    self.assertFalse(prefix.exists())
                    return
                doc = json.loads(prefix.read_text())
                a,b = doc['expected'],doc['actual']
                self.assertEqual(first(a,b),doc['difference'])
                i = doc['difference'][0]
                self.assertEqual(first(a[:i],b[:i]),None)
                self.assertEqual(max(len(a),len(b)),i+1)
                return doc['difference'][1:3]
            save(path/'same',base)
            compare('same',0)
            save(path/'missing',base[:-1])
            self.assertEqual(compare('missing',1),[608,'coverage'])
            save(path/'gap',base[:100]+base[101:])
            self.assertEqual(compare('gap',1),[489,'coverage'])
            save(path/'extra',base+[base[-1]])
            self.assertEqual(compare('extra',1),[608,'coverage'])
            for j,name in ((13,'owner'),(16,'word'),(18,'held')):
                changed = [row[:] for row in base]
                changed[-2][j] ^= 1
                save(path/name,changed)
                self.assertEqual(compare(name,1),[607,name])
            (path/'bad').write_text((path/'same').read_text().replace('pause','X',1))
            compare('bad',2)

    def test_invalid(self):
        for phase in (-1,30):
            with self.assertRaises(ValueError):
                capture(phase=phase)
        row = capture()[0][0]
        for i,v in ((1,'?'),(3,'D'),(8,'K'),(6,'2'),(17,'X'),(16,'1.0'),(0,'-1')):
            broken = row.copy()
            broken[i] = v
            with self.assertRaises(ValueError):
                decode(','.join(map(str,broken)))
