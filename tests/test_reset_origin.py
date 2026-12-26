"""Protocol ordering, low storage depths and reset attribution."""
import subprocess
from tempfile import TemporaryDirectory
import unittest

from examples.reset_origin import MODES, capture, instrument, replay, workload
from examples.sink_trigger import BINARY
from verify.sink_probes import sample


def frame(beats, resets):
    rows = [[i, int(i in resets), sample(b), sample(b)] for i,b in enumerate(beats)]
    rows[-1][-1] ^= 1
    return rows


class PolicyTest(unittest.TestCase):
    def test_held_first_byte_is_not_a_partial_transfer(self):
        idle = [-1,0,0,0]
        rows = frame([[0,42,0,0], idle, idle, idle, idle, idle], (1,2))
        self.assertIsNone(capture(rows,'partial')['anchor'])
        self.assertEqual(capture(rows,'latest')['anchor'], rows[2])

    def test_complete_word_clears_partial(self):
        rows = frame([[i,17,int(i==3),1] for i in range(4)] + [[-1,0,0,0]], (4,))
        self.assertIsNone(capture(rows,'partial')['anchor'])

    def test_three_resets_and_post_trigger_freeze(self):
        idle = [-1,0,0,0]
        rows = frame([[0,42,0,1],[1,43,0,0]] + [idle]*7, (2,3,4))
        rows.append([9,1,0,0])
        self.assertEqual(capture(rows,'partial')['anchor'], rows[2])
        report = capture(rows,'two')
        self.assertEqual([report['previous'],report['anchor']], rows[3:5])
        self.assertEqual(report['window'], rows[6:9])

    def test_new_partial_replaces_old_even_on_trigger(self):
        rows = frame([[0,42,0,1],[-1,0,0,0],[0,42,0,1],[-1,0,0,0]], (1,3))
        self.assertEqual(capture(rows,'partial')['anchor'], rows[3])
        rows[-1][-1] = 0
        for mode in MODES:
            self.assertIsNone(capture(rows,mode)['anchor'])

    def test_bad_flags(self):
        for flags in (['--other'], ['--two','--partial']):
            proc = subprocess.run([BINARY,*flags],input='1 1\n0 0 0 0\n',text=True,capture_output=True)
            self.assertEqual((proc.returncode,proc.stdout), (2,''))

    def test_cpp_counterfactuals(self):
        with TemporaryDirectory() as folder:
            binary = instrument(folder)
            source = workload()
            for edges, first in [((),-1), ((12,),26), ((16,),-1), ((12,16),31),
                                 ((6,),-1), ((39,),-1), ((6,39),51), ((6,12),-1),
                                 ((16,17),-1), ((12,16,17),31)]:
                result = replay(source,binary,edges,True)
                self.assertEqual(result['first'],first)
                self.assertEqual(result['origin'], -1 if first < 0 else edges[-1] if 39 in edges else 12)
            self.assertEqual(result['reports']['partial']['anchor'][0],12)
            self.assertEqual(result['reports']['two']['previous'][0],16)
