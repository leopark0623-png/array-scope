import subprocess
import unittest

from examples.spill_study import DOT, SERVICE, POLICIES, audit
from verify.split_k import BINARY, expected, compare


class SpillPortTests(unittest.TestCase):
    def test_same_address(self):
        drain, fence = [audit(DOT, reset=13, spill=(p, *SERVICE)) for p in POLICIES]
        self.assertEqual((drain['cycles'], fence['cycles']), (42, 38))
        self.assertEqual(drain['bytes'], fence['bytes'])
        self.assertEqual(fence['c'], [75])
        self.assertEqual(fence['stale_completion'], 20)
        self.assertEqual([i for i,e in enumerate(fence['events']) if e[0]=='F'], [18,19,20])
        self.assertEqual(fence['events'][21], ['W',0,0,4,1,10,0])
        fence['events'][27][5] = 31
        with self.assertRaisesRegex(ValueError, 'clock 27 '):
            compare(fence, expected(*DOT, reset=13, spill=('fence', *SERVICE)))

    def test_reset_beats_ack(self):
        # First accepted write at 4, response due at 5. Ready on clocks 2, 5, 8...
        opts = dict(spill=('fence', (1,), '001'))
        job = audit(DOT, reset=5, **opts)
        self.assertEqual(job['stale_completion'], 8)
        self.assertEqual(job['events'][8][0], 'T')
        self.assertEqual(job['bytes']['W'], 12)
        self.assertNotIn('F', [e[0] for e in job['events']])
        before = audit(DOT, reset=4, **opts)
        self.assertEqual((before['stale_completion'], before['bytes']['W']), (-1,8))

    def test_read_response_cancelled(self):
        job = audit(DOT, reset=10, spill=('drain', (1,4), '1'))
        self.assertEqual(job['events'][9], ['R',1,0,4,1,0,0])
        self.assertEqual(job['stale_completion'], 13)
        self.assertEqual(job['events'][13], ['F',1,0,4,1,0,0])
        self.assertEqual(job['bytes']['R'], 12)

    def test_no_spills(self):
        for args in [(*DOT[:2],1,6), (*DOT[:2],3,6)]:
            plain = audit(args, reset=2)
            for p in POLICIES:
                self.assertEqual(audit(args, reset=2, spill=(p,(64,),'01')),
                                 dict(plain, stale_completion=-1))

    def test_modes_and_summary(self):
        args = ([[-128]*7], [[127,-128,1]]*7, 2, 16, ('001','100','101'))
        for mode in (None, 'dual', 'shared', 'a-first', 'ping'):
            for p in POLICIES:
                opts = dict(refill=mode, spill=(p,(64,1,3),'010'))
                clean = audit(args, **opts)
                t = next(i for i,e in enumerate(clean['events']) if e[0]=='S')
                job = audit(args, reset=t, **opts)
                self.assertEqual(job['c'], [-113792,114688,-896])
                self.assertEqual(audit(args, reset=t, trace=False, **opts), dict(job, events=[]))

    def test_hidden_completion_during_panel_fill(self):
        args = (*DOT[:3], 18)
        opts = dict(refill='shared', queue=(2,(3,1),'101'), spill=('fence',(3,),'1'))
        clean = audit(args, **opts)
        t = next(i for i,e in enumerate(clean['events']) if e[0]=='S')
        job = audit(args, reset=t, **opts)
        self.assertEqual(job['stale_completion'], t+2)
        self.assertEqual(job['events'][t+2][0], 'Q')

    def test_bad_configuration(self):
        for params in ['skip 2 1', 'drain 0 1', 'drain 65 1', 'drain 1, 1',
                       'fence 1 0', 'fence 1 1x', 'fence 1 '+ '1'*33, 'fence 2']:
            job = subprocess.run([BINARY,'--spill',*params.split()],
                                 input='1 1 1 1 2 1 1 1 -1 0 1 2',text=True,capture_output=True)
            self.assertEqual((job.returncode,job.stdout),(2,''))
