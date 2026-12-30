"""Pin, graph, timing and fault-detection checks for the gate inside flight."""
from itertools import product
from pathlib import Path
import subprocess
import unittest

from examples import launch_gate as gate


class TestGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['make', 'build/launch-gate', 'build/flight'], check=True, stdout=subprocess.PIPE)
        cls.graph = next(gate.graphs([gate.DEMO]))

    def trace(self, path, expected, config=gate.DEMO):
        graph = next(gate.graphs([config]))
        rows = list(gate.replay(config, graph, path))
        self.assertEqual(''.join(r[2] for r in rows), expected)
        self.assertEqual(''.join(r[3] for r in rows), expected)

    def test_interrupted(self):
        self.trace('0040000000', 'RSXRSWSDDL')
        self.trace('770027713070', 'XXRSWXXRSDXR')
        # Every edge of an uninterrupted path can instead be reset.
        for n in range(8):
            self.trace('0'*n + '76' + '2'*4, 'RSWSDDLL'[:n] + 'XXRDLL')

    def test_minimum_and_maximum(self):
        self.trace('0'*4, 'LLLL', (0,0,0,0,0))
        self.trace('0'*5, 'SSSLL', (127,0,0,0,0))
        expected = 'RS' + 'W'*8 + 'S' + 'W'*8 + 'S' + 'D'*64 + 'LL'
        self.trace('0'*len(expected), expected, (127,64,8,8,2))

    def test_read_cost(self):
        self.trace('23', 'dL', (3,2,1,0,1))
        self.trace('232', 'RDL')
        self.trace('1333', 'sDDL', (3,2,1,0,1))
        self.trace('000', 'dDL', (0,2,1,0,1))
        self.trace('3222', 'SSDL', (5,1,0,0,0))

    def test_grid(self):
        self.assertEqual(len(list(gate.masks())), 26)
        self.assertEqual(len(set(gate.configurations())), 1352)
        self.assertEqual(sum(1 for _ in gate.full_grid()), 406458)

    def test_pair_count(self):
        # Count the internal prefixes, outstanding waits and each leaf's
        # delay plus held load. Bypass paths have separate histories.
        configs = list(gate.configurations())
        for config, graph in gate.batches(configs, gate.EXE):
            mask, d, a, b, mode = config
            n = bin(mask).count('1')
            waits = a*bin(mask & 6).count('1') + b*bin(mask & 120).count('1')
            count = n + waits + (n+1)*(d+1) + (0,1,3)[mode]
            self.assertEqual(gate.check(config, graph), count, config)

    def test_flight_handoff(self):
        from examples.input_watch import execute
        names = dict(X='reset', R='read_sample', S='sample', W='lookup', D='decide', L='load')
        for config, reads, replies in product(
                [(0,0,0,0,0), (127,64,8,8,0), (3,2,1,0,1), (0,2,0,0,1),
                 gate.DEMO, (127,2,0,8,2)], ('10','01'), ('0011','10001')):
            mask, d, a, b, mode = config
            extra = ('--start-mask', str(mask), '--decision-delay', str(d),
                     '--lookup-gaps', f'{a},{b}', '--read-ready', reads,
                     '--read-bypass', str(int(mode != 0)), '--register-read', str(int(mode == 2)))
            run = execute(reset=0, mask=replies, extra=extra, watch=3, tap=False)
            self.assertEqual(run['c'], [[4*6+5*7]])
            edge, state = gate.reference(config), gate.INITIAL
            for t, row in enumerate(run['trace']):
                read, reply = int(reads[t%2]), int(replies[t%len(replies)])
                phase, state = edge(state, 4*(t==0) + 2*read + reply)
                self.assertEqual((row['cycle'],row['phase']), (t,names[phase.upper()]))
                self.assertEqual(row.get('sample_read'), read if phase in 'Rsd' else None)
                self.assertEqual(row.get('sample_ready'), reply if phase in 'Ss' else None)
                self.assertEqual(row['valid'], phase == 'L')
                if phase == 'L':
                    break
            else:
                self.fail('missing first load')

    def test_bad_input(self):
        bad = ['', '0 1 0 0', 'x', '3 1 0 0 1 0', '0 0 0 0 3', '0 0 0 0 -1',
               '0 0 0 0 1', '1 0 0 0 2', '-1 1 0 0 0', '128 1 0 0 0',
               '0 65 0 0 0', '0 -1 0 0 0', '0 1 9 0 0', '0 1 0 -1 0']
        bad += [f'{m} 1 0 0 0' for m in set(range(128)) - set(gate.masks())]
        for line in bad:
            p = subprocess.run([gate.EXE], input=line+'\n', text=True, capture_output=True)
            self.assertEqual((p.returncode, p.stdout), (2, ''), line)

    def test_malformed_graph(self):
        for line in ['', 'S0 '*7, 'D1 '*8, 'R-1 '*8, 'A0 '*8]:
            with self.assertRaises(ValueError):
                gate.parse(line)
        with self.assertRaisesRegex(ValueError, 'unreachable'):
            gate.check(gate.DEMO, self.graph + self.graph[:8])

    def test_shortest_failure(self):
        graph = gate.missed_restart(self.graph)
        with self.assertRaises(gate.Mismatch) as fail:
            gate.check(gate.DEMO, graph)
        self.assertEqual(fail.exception.path, '0040')
        for digits in product('01234567', repeat=3):
            for _, _, expected, actual in gate.replay(gate.DEMO, graph, ''.join(digits)):
                self.assertEqual(expected, actual)
        rows = list(gate.replay(gate.DEMO, graph, '0040000000'))
        self.assertEqual([next(r[0] for r in rows if r[i]=='L') for i in (2,3)], [9,7])
        self.assertEqual(rows[-1][2:], ('L','L'))

    def test_changed_outputs(self):
        for pos, symbol, witness in [(2,'d','2'), (0,'L','0'), (7,'R','7')]:
            graph = self.graph.copy()
            graph[pos] = (symbol, graph[pos][1])
            with self.assertRaises(gate.Mismatch) as fail:
                gate.check(gate.DEMO, graph)
            self.assertEqual(fail.exception.path, witness)

    def test_demo_graph(self):
        html = Path('launch-gate.html').read_text()
        data = html.split('id="edges">', 1)[1].split('</script>', 1)[0]
        self.assertEqual(gate.parse(data), self.graph)
        gate.check(gate.DEMO, self.graph)
