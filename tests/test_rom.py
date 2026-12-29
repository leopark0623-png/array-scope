"""Check exact selector encoding, fail paths and independent timing optimality."""
from itertools import product
import json
import subprocess
import unittest

from examples.input_watch import EXE, encode, SMALL, DIFFERENT, matmul
from dataclasses import replace

from examples.rom_check import PROFILES, compare, observe
from rom_plan import Profile, frontier


def execute(image, mask='101', *options, dense=False):
    args = ('--resume 1 --trace 1 --order snake --banks 2 --bandwidth 2 --copy-width 2 '
            '--size 2 --response elastic --reset-at 0 --return-path tagged --latency 1 '
            '--check-inputs 3 --replace 1 --decision-delay 1').split()
    return subprocess.run([EXE, *args, '--response-ready', mask,
                           '--dense-rom' if dense else '--launch-rom', image, *options],
                          input=encode(*SMALL)+encode(*DIFFERENT), text=True,
                          capture_output=True, timeout=10)


class RomTest(unittest.TestCase):
    def test_four_terminals(self):
        opts = frontier(4, 5, PROFILES[2])
        self.assertEqual([(x.tree.leaves, x.worst) for x in opts], [(1,620),(4,608)])
        self.assertEqual(frontier(4, 5, PROFILES[2], limit=3)[-1], opts[0])
        tree = opts[-1].tree
        self.assertEqual(tree.image(), '0011' '0001' '1000' '0001' '1100' '1000' '1000')
        for bits in map(''.join, product('01', repeat=3)):
            r = execute(tree.image(), '1'+bits)
            if bits=='010':
                with self.assertRaises(ValueError):
                    tree.select(bits)
                self.assertEqual(r.returncode, 2)
                self.assertIn('rejected observed history', r.stderr)
                self.assertFalse(r.stdout)
            else:
                out = json.loads(r.stdout)
                self.assertEqual(out['c'], matmul(*DIFFERENT))
                self.assertEqual(sum(e['phase']=='sample' for e in out['trace']),
                                 1 if bits[0]=='1' else 2 if bits[1]=='0' else 3)

    def test_unaligned_rows(self):
        # Three 3-bit words, spanning two bytes. READY at clock 1 selects the job.
        for bit, job in [('0',SMALL), ('1',DIFFERENT)]:
            out = json.loads(execute('001' '010' '100', '1'+bit).stdout)
            self.assertEqual(out['c'], matmul(*job))

    def test_max_image(self):
        # 63 left branches, then 64 terminals. Test both ends of the ROM.
        image = ''.join(format(n,'08b') for n in range(63,0,-1))+'01000000'*63+'10000000'
        for bits, job in [('1'+'0'*63,SMALL), ('1',DIFFERENT)]:
            out = json.loads(execute(image,bits).stdout)
            self.assertEqual(out['c'], matmul(*job))
            self.assertEqual(sum(e['phase']=='sample' for e in out['trace']), len(bits)-1 or 1)

    def test_invalid_even_off_path(self):
        # Mask 10 takes the left branch. Corrupt the other child too.
        for image in ('', '0', '00', '0x', '11', '000010100', '001010101',
                      '001010001', '010010100', '1'*1017, '0011010010001000100001001000'):
            with self.subTest(image=image):
                r = execute(image, '10')
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertFalse(r.stdout)
        for args in [('--launch-tree','C'), ('--valid-only','1'), ('--sample-ready','0')]:
            self.assertEqual(execute('10','101',*args).returncode, 2)

    def test_dense(self):
        tree = frontier(4, 5, PROFILES[2])[-1].tree
        self.assertEqual(tree.image(True), '101011001011010001001')
        for history in map(''.join, product('01', repeat=3)):
            a = execute(tree.image(), '1'+history)
            b = execute(tree.image(True), '1'+history, dense=True)
            self.assertEqual((a.returncode, a.stdout, a.stderr), (b.returncode, b.stdout, b.stderr))
        for image in ['11' '00' '11', '11', '10', '00' '01' '00', '1'*890]:
            self.assertEqual(execute(image, '10', dense=True).returncode, 2)
        self.assertEqual(execute('10', '101', '--dense-rom', '01').returncode, 2)
        image = ''.join(format(n+2, '07b') for n in range(63,0,-1))+'0000000'*63+'0000001'
        for bits, job in [('1'+'0'*63,SMALL), ('1',DIFFERENT)]:
            self.assertEqual(json.loads(execute(image,bits,dense=True).stdout)['c'], matmul(*job))

    def test_64_bits(self):
        options = frontier(2, 2, PROFILES[2])
        self.assertEqual([(x.tree.leaves, len(x.tree.image()), len(x.tree.image(True)), x.worst)
                          for x in options], [(1,2,2,194), (6,55,33,190), (7,65,52,182)])

    def test_decode_delay(self):
        p = PROFILES[2]
        for delay, size, worst in [(1,52,182), (2,27,182), (3,6,194)]:
            choice = frontier(2, 2, p, delay=delay)[-1]
            image = choice.tree.image(True)
            self.assertEqual((len(image), choice.worst), (size, worst))
            times = []
            for i in range(len(p.response)):
                q = replace(p, response=p.response[i:]+p.response[:i])
                prefix, action = choice.tree.select(q.response[1:])
                times.append(observe(2, 2, q, action, samples=len(prefix),
                                     decision_delay=delay, program=image, rom='dense')[0])
            self.assertEqual(max(times), worst)

    def test_bounds(self):
        for bad in [0,65,True,1.5]:
            with self.assertRaises(ValueError):
                frontier(3, 1, limit=bad)
        for key in ('samples','delay'):
            for bad in [-1,65,True]:
                with self.assertRaises(ValueError):
                    frontier(3, 1, **{key:bad})
        a = frontier(2, 2, Profile('01'), samples=0)
        self.assertEqual(a, frontier(2, 2, Profile('0101'), samples=64, limit=1))

    def test_other_schedules(self):
        for p in (Profile('0000011',(1,2,7),'serial',True,'10','001','01'),
                  Profile('011011',(7,1,3),'elastic',False,'101','110','01')):
            compare(3, 7, p)
