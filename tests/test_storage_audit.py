"""Cross-check storage ownership against real C++ observations."""
from dataclasses import replace
from itertools import product
import unittest

from examples.peer_audit import REFILL, workload, measure
from verify.peer_audit import STORAGE, audit, export, pack, parse
from verify.two_clients import replay
from test_peer_audit import js_check, samples


class StorageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = workload()
        cls.job = measure(*cls.source,REFILL)
        cls.clean = samples()['refill']

    def compare(self,texts):
        for text,other in zip(texts,js_check(texts),strict=True):
            try:
                r = audit(text)
            except ValueError:
                self.assertEqual(other,'invalid')
                continue
            self.assertEqual(other,[r.status,r.edge,r.changes,r.prefix])

    def test_refill(self):
        text = export(self.job,REFILL,workload=self.source[:2],record_reset=True)
        self.assertEqual(text,self.clean)
        self.assertEqual(audit(text).status,'match')
        state = self.job['peer_storage']
        self.assertEqual(state[2],[1,0,0xa50000ff])
        self.assertEqual(self.job['peer'][3][:2],[2,1])
        self.assertEqual(self.job['peer_sink'][15],[0,0xa50000ff,1,2,2])
        self.assertEqual(state[15],[2,1,0xa50001fe])
        self.assertEqual(state[111:127],[[8,7,0xa50007f8]]*16)
        self.assertEqual(state[127],[8,-1,0])
        report = audit(samples()['refillFault'])
        self.assertEqual(report.edge,15)
        self.assertEqual(report.changes,{'output_word':[0xa50001fe,0xa50000ff]})
        self.assertEqual(audit(report.prefix),report)
        self.compare([report.prefix,report.prefix.replace('\n','\r\n')])

    def test_reuse_hold_and_drain(self):
        meta,_,rows = parse(self.clean)
        texts = []
        for edge,column,value,name in [(2,5,2,'peer_id'),(2,6,1,'peer_grant'),
                                       (9,12,0,'word'),(15,17,0,'output_id'),
                                       (111,16,7,'released'),(127,13,0,'accepted'),
                                       (127,19,1,'reset')]:
            signals = rows[edge][2]
            original,signals[column] = signals[column],value
            texts.append(pack(meta,rows))
            signals[column] = original
            r = audit(texts[-1])
            self.assertEqual((r.edge,r.changes),(edge,{name:[original,value]}))
        # No more read slots are live. Only the output prevents completion.
        for end in range(112,128):
            cut = pack(meta,rows[:end])
            with self.assertRaisesRegex(ValueError,'outstanding'):
                audit(cut)
            prefix = cut.replace(',full,',',prefix,')
            self.assertEqual(audit(prefix).status,'prefix')
            texts.extend([cut,prefix])
        for invalid in [self.clean.replace(',buffered,2/1',',tagged,2/1'),
                        self.clean.replace('released,output_id','output_id,released'),
                        self.clean.replace(',output_word,',','),
                        self.clean.replace(',buffered,2/1',',ordered,2/1')]:
            with self.assertRaises(ValueError):
                audit(invalid)
            texts.append(invalid)
        self.compare(texts)

    def test_every_probe(self):
        meta,_,rows = parse(self.clean)
        for k,name in enumerate(STORAGE,16):
            texts = []
            for t,(_,_,signals) in enumerate(rows):
                old = signals[k]
                signals[k] += 1
                texts.append(pack(meta,rows))
                signals[k] = old
                r = audit(texts[-1])
                self.assertEqual((r.edge,r.changes),(t,{name:[old,old+1]}))
            self.compare(texts)
        for state in [None,[],self.job['peer_storage'][:-1],[[True,0,0]]*128]:
            with self.assertRaises(ValueError):
                replay(dict(self.job,peer_storage=state),REFILL)

    def test_calendar_sweep(self):
        # AS1, AS2 with and without reset observations. No captured
        # ownership or acceptance drives the predicted service schedule.
        for mode in ('rr','fixed'):
            texts = []
            for depth,gap,ready in product(range(1,9),(0,2),('1','000001')):
                peer = (mode,17,0,3,gap,depth,ready,'ordered',(3,1,7,2),'buffer')
                cfg = replace(REFILL,peer=peer,resets=(6,14,32),service=('101','1001'))
                job = measure(*self.source,cfg)
                for plan,probe in [(None,False),(self.source[:2],False),(self.source[:2],True)]:
                    text = export(job,cfg,workload=plan,record_reset=probe)
                    self.assertEqual(audit(text).status,'match')
                    texts.append(text)
            self.compare(texts)
