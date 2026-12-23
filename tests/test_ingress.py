"""Raw/decoded correspondence and independent port invariants."""
import unittest
from examples.ingress_study import HERE, corrupt_log, seed
from verify.ingress import HEADER, compare, crosscheck, decode, rejected, stability


def load(name):
    return (HERE/name).read_text().splitlines()


def edit(rows, t, **changes):
    fields = rows[t+1].split(',')
    for name, value in changes.items():
        fields[HEADER.split(',').index(name)] = str(value)
    return rows[:t+1]+[','.join(fields)]+rows[t+2:]


class Ingress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = seed('hold_pulse')
        cls.raw = load('ingress.csv')
        cls.events = load('ingress.events')
        cls.bad = load('ingress_rejected.csv')
        cls.prefix = load('ingress_rejected.events')

    def test_reference_and_edits(self):
        self.assertEqual(compare(self.c, self.raw, self.events), 46)
        scores = corrupt_log(self.c, self.raw, self.events)
        self.assertEqual(sum(v for k,v in scores.items() if k.startswith('raw ')), 52)

    def test_missing_edge_or_ready_flip_everywhere(self):
        for t, p in enumerate(decode(self.raw)):
            for changed in (self.raw[:t+1]+self.raw[t+2:], edit(self.raw,t,ready=1-p.ready)):
                with self.subTest(t=t), self.assertRaises(ValueError):
                    crosscheck(self.c, changed, self.events)

    def test_noncanonical(self):
        for changes in [dict(mask=16), dict(d2=-129), dict(d0=128), dict(d1=1),
                        dict(tag=-1), dict(seq=8), dict(slot=2), dict(valid=0),
                        dict(reset=1), dict(valid='x'), dict(ready='Z'), dict(d3='00')]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                decode(edit(self.raw,5,**changes))
        for rows in ([], [HEADER], self.raw[1:], self.raw+[''], self.raw+self.raw[1:]):
            with self.assertRaises(ValueError):
                decode(rows)

    def test_lock_uses_mask_id_and_each_byte(self):
        for changes in [dict(seq=1), dict(slot=0), dict(tag=0), dict(mask=7),
                        dict(d0=127), dict(d2=-128),
                        dict(valid=0,tag=0,slot=0,mask=0,d0=0,d2=0)]:
            with self.subTest(changes=changes):
                issue = stability(decode(edit(self.raw,42,**changes)))
                self.assertEqual((issue['start'], issue['edge']), (41,42))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            stability(decode(self.raw[:43]))

    def test_reset_suspends_lock(self):
        rows = [HEADER, '0,0,1,0,3,1,7,8,0,0,0,127', '1,1,0,1,0,0,0,0,0,0,0,0',
                '2,1,0,0,0,0,0,0,0,0,0,0', '3,0,1,1,3,1,7,8,0,0,0,127']
        self.assertIsNone(stability(decode(rows)))
        self.assertEqual(stability(decode(edit(rows,3,d3=-128)))['edge'], 3)

    def test_stable_wrong_data_needs_reference(self):
        raw = edit(self.raw,8,d0=-90)
        self.assertIsNone(stability(decode(raw)))
        with self.assertRaisesRegex(ValueError, 'packet at edge 8'):
            crosscheck(self.c, raw, self.events)

    def test_rejection_is_not_a_complete_run(self):
        issue = rejected(self.c, self.bad, self.prefix)
        self.assertEqual((issue['start'], issue['edge']), (41,42))
        with self.assertRaises(ValueError):
            compare(self.c, self.bad, self.prefix)
        for raw, prefix in [(self.bad[:-1],self.prefix), (self.bad,self.prefix[:-1]),
                            (self.bad,self.prefix+['tick 42']), (self.raw,self.events),
                            (self.bad+[self.raw[44]],self.prefix),
                            (edit(self.bad,42,tag=0),self.prefix)]:
            with self.assertRaises(ValueError):
                rejected(self.c, raw, prefix)
