import json
import random
import subprocess
import unittest
from pathlib import Path

import pulse_port as port
from pulse_port import MAX, IDLE, STALL, CANCEL, RESET, request, replay, stream


class Port(unittest.TestCase):
    def test_all_calendars(self):
        clocks = 0
        for p in range(2, 65):
            groups = []
            for phase in range(p):
                for width in (1, 2, 4, 8):
                    for reuse in (0, 1):
                        cfg = (p, phase, width, reuse)
                        # Approach the local window from both directions, then
                        # request the last representable pulse and jump back.
                        a = phase + 2*p
                        starts = [a, a-p+1, a+p, a, a-p, a+1, MAX-(MAX-phase)%p, 0]
                        groups.append((cfg, stream(cfg, starts) + [IDLE]))
            for rows in replay(groups):
                self.assertEqual(sum(r[11] for r in rows), 8)
                clocks += len(rows)
        print("All 2079 calendars x 8 settings:", clocks, "edges")

    def test_flush_every_edge(self):
        groups = []
        for cfg in [(7, 2, 1, 1), (7, 2, 2, 0), (4, 1, 4, 1)]:
            prefix = stream(cfg, [9])
            for start in (10, 100):
                before = stream(cfg, [9, start])[:-1] + [STALL]*4
                for t in range(len(prefix), len(before)+1):
                    for flush in (CANCEL, RESET, (1, 0, 1, -1, 0, 1)):
                        groups.append((cfg, before[:t] + [flush, request(10)] + [IDLE]*36))
        seen = set()
        for rows in replay(groups):
            for t, r in enumerate(rows):
                if r[0] or r[1]:
                    seen.add(r[6])
                    self.assertEqual(r[10:], [0, 0, 0, 0])
                    self.assertEqual(rows[t+1][7], -1 if r[0] else r[7])
            self.assertEqual(sum(r[11] and r[5] for r in rows), 2)
        self.assertEqual(seen, {0, 1, 2, 3})
        print("Flush traces:", len(groups))

    def test_long_hold_and_boundaries(self):
        cfg = (7, 2, 8, 1)
        blocked = (0, 0, 1, -1, 0, 0)
        rows, = replay([(cfg, stream(cfg, [9]) + [request(30, 2)] + [blocked]*1029
                         + [IDLE, IDLE])])
        self.assertEqual(rows[-1][7], 37)
        self.assertEqual(rows[-1026:-2], [[*blocked, 3, 9, 0, 2, 0, 1, 0, 37]]*1024)
        for p in (2, 7, 63, 64):
            f = MAX % p
            n = (MAX-f)//p+1
            groups = [((p, f, 8, 1), [request(f, k)] + [IDLE]*9)
                      for k in (n, n+1, MAX)]
            self.assertEqual([[r[-2:] for r in rows if r[11]] for rows in replay(groups)],
                             [[[0, MAX]], [[1, 0]], [[1, 0]]])

    def test_random(self):
        rng = random.Random(319)
        groups = []
        for _ in range(128):
            p = rng.randrange(2, 65)
            cfg = (p, rng.randrange(p), rng.choice((1, 2, 4, 8)), rng.randrange(2))
            xs = [(int(rng.randrange(70)==0), int(rng.randrange(27)==0), rng.randrange(2),
                   rng.choice([rng.randrange(30), rng.randrange(MAX), MAX]),
                   rng.choice([1, 2, MAX, rng.randrange(1, 512)]), rng.randrange(2))
                  for _ in range(512)]
            groups.append((cfg, xs + [IDLE]*36))
        rows = replay(groups)
        self.assertTrue(all(trace[-1][6] == 0 for trace in rows))

    def test_invalid(self):
        for payload in ["1 0 1 1 0", "65 0 1 0 0", "7 7 8 1 0", "7 -1 8 1 0",
                        "7 0 3 1 0", "7 0 1 1 1\n0 0 1 -1 1 0",
                        "7 0 1 1 1\n0 0 1 1 0 1", "7 0 1 1 1\n0 0 1"]:
            proc = subprocess.run([port.EXE], input=payload, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1, proc.stderr)
            self.assertRegex(proc.stderr, "pulse calendar|pulse request|short trace")

    def test_demo(self):
        html = Path("pulse-port.html").read_text()
        data = json.loads(html.split('id="dataset" type="application/json">')[1].split('</script>')[0])
        self.assertEqual(data, port.dataset())
        self.assertEqual(data["stats"][3], [1, 8, 384, 196])
        self.assertEqual(data["stats"][7], [100, 8, 384, 448])
        for case, t in zip(data["cases"], (18, 22, 18, 17, 5)):
            self.assertEqual(case["rows"][t][11:], [1, 0, 16])
