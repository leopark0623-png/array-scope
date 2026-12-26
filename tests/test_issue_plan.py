"""Audit the issue stream even when every port sample is consistent."""
from collections import Counter
from dataclasses import replace
from itertools import product
from random import Random
import unittest

from examples.peer_audit import BURST, TINY, workload, measure
from verify.peer_audit import audit, export, parse, pack
from test_peer_audit import js_check, samples


class PlanTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = workload()

    def agree(self,texts):
        for text,actual in zip(texts,js_check(texts),strict=True):
            r = audit(text)
            self.assertEqual(actual,[r.status,r.edge,r.changes,r.prefix])

    def test_reset_sweep(self):
        plain = measure(*self.src,TINY)
        counts = Counter()
        texts = []
        for t in range(96):
            cfg = replace(TINY,resets=(t,))
            reset = measure(*self.src,cfg)
            self.assertEqual(plain['c'],reset['c'])
            self.assertEqual(audit(export(reset,cfg)).status,'match')
            good = export(reset,cfg,workload=self.src[:2])
            self.assertEqual(audit(good).status,'match')
            texts.append(good)
            direct = export(reset,cfg,workload=self.src[:2],record_reset=True)
            self.assertEqual(audit(direct).status,'match')
            texts.append(direct)
            # Independent classification directly from two C++ histories.
            before,after = plain['coupled'],reset['coupled']
            edge = next((i for i,(x,y) in enumerate(zip(before,after))
                         if x[1:3]!=y[1:3]),None)
            if edge is None:
                self.assertEqual(export(plain,TINY),export(reset,cfg))
            self.assertEqual(edge is None,t<5 or t in (27,42,57) or t>=67)
            counts[None if edge is None else edge-t] += 1
            for job,plan,reference in [(plain,cfg,after),(reset,TINY,before)]:
                direct = export(job,plan,workload=self.src[:2],record_reset=True)
                probe = audit(direct)
                self.assertEqual(probe.edge,t)
                self.assertEqual(probe.changes['reset'],[reference[t][0],job['coupled'][t][0]])
                self.assertEqual(audit(probe.prefix),probe)
                texts.extend([direct,probe.prefix])
                text = export(job,plan,workload=self.src[:2])
                texts.append(text)
                result = audit(text)
                if edge is None:
                    self.assertEqual(result.status,'match')
                else:
                    self.assertEqual(result.edge,edge)
                    self.assertEqual(result.changes['issue'],
                                     [reference[edge][1],job['coupled'][edge][1]])
                    self.assertEqual(audit(result.prefix),result)
                    texts.append(result.prefix)
        self.assertEqual(counts,{0:8,1:51,None:37})
        self.agree(texts)

    def test_staging_and_retention(self):
        rng = Random(160)
        texts = []
        for stage,words,tags,bits,keep in product((0,1),(1,2,8),(2,3,4),(8,16,32),
                                                  ('drop','head','all')):
            cfg = replace(BURST,stage=stage,words=words,reader_tags=tags,
                          sink_bits=bits,keep_head=keep!='drop',keep_slots=keep=='all',
                          ready='00101',resets=tuple(sorted(rng.sample(range(5,220),9))))
            job = measure(*self.src,cfg)
            text = export(job,cfg,workload=self.src[:2])
            self.assertEqual(audit(text).status,'match')
            texts.append(text)
            meta,_,rows = parse(text)
            t = rng.choice([i for i,(seq,_,_) in enumerate(rows) if seq>=0])
            seq,tag,signals = rows[t]
            rows[t] = (seq,(tag+1)%tags,signals)
            altered = pack(meta,rows)
            self.assertEqual(audit(altered).changes,{'tag':[tag,(tag+1)%tags]})
            texts.append(altered)
            if len(texts)>=36:
                self.agree(texts)
                texts.clear()
        self.agree(texts)

    def test_extent_and_contract(self):
        meta,_,rows = parse(samples()['plannedRetry'])
        probe = samples()['probed']
        bad = [pack(meta,rows[:-1]),pack(meta,rows[:4]),
               probe.replace('buffered,reset','buffered'),
               probe.replace(',0\n1,',',2\n1,',1),probe.replace(',reset\nedge',',invalid\nedge')]
        for col,value in [(15,'54'),(16,'5/5'),(16,'5/3'),(16,''),(17,'257'),
                          (18,'2'),(19,'1'),(20,'00'),(21,'24'),(22,'?'),
                          (23,'6/6'),(23,'8192'),(23,'-1'),(23,'1/0')]:
            alt = meta.copy()
            alt[col] = value
            bad.append(pack(alt,rows))
        for text in bad:
            with self.assertRaises(ValueError):
                audit(text)
        self.assertEqual(js_check(bad),['invalid']*len(bad))
        for cfg in (replace(TINY,recovery='head'),replace(TINY,keep_head=True)):
            with self.assertRaises(ValueError):
                export({},cfg,workload=self.src[:2])
        meta[1]='prefix'
        self.assertEqual(audit(pack(meta,rows[:4])).status,'prefix')
        rows[3][2][7]=0
        self.assertEqual(audit(pack(meta,rows)).changes,{'return_id':[1,0]})
        self.agree([pack(meta,rows)])
