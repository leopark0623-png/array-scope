"""Check exact scheduling against exhaustive permutations and C++ policies."""

from itertools import permutations, product
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

from planner import plan

ROOT = Path(__file__).resolve().parents[1]


def reference_cost(order, m, k, n, size, cache, bandwidth):
    """Independent timestamp-based eviction and per-transfer billing."""
    last_touch = {}
    cycles = read_bytes = 0
    for t, (i, j) in enumerate(order):
        h, w = min(size, m - i), min(size, n - j)
        cycles += k + h + w - 2 + math.ceil(4 * h * w / bandwidth)
        for index, panel, elements in ((0, i, h), (1, j, w)):
            key = (index, panel)
            if key not in last_touch:
                read_bytes += elements * k
                cycles += math.ceil(elements * k / bandwidth)
            last_touch[key] = 2 * t + index
        # Evict only after scoring both accesses against the original cache.
        while len(last_touch) > cache:
            del last_touch[min(last_touch, key=last_touch.get)]
    return cycles, read_bytes, order


class PlannerTests(unittest.TestCase):
    def test_all_720_schedules_per_configuration(self):
        origins = tuple(product((0, 4), (0, 4, 8)))
        for shape, capacity, width in [
            ((8, 8, 12), 2, 8), ((8, 8, 12), 3, 8), ((8, 8, 12), 4, 8),
            ((5, 7, 10), 2, 8), ((5, 7, 10), 4, 8), ((5, 7, 10), 2, 64),
        ]:
            with self.subTest(shape=shape, cache=capacity, bandwidth=width):
                answer = plan(*shape, cache=capacity, bandwidth=width)["optimal"]
                expected = min(reference_cost(path, *shape, 4, capacity, width)
                               for path in permutations(origins))
                actual = answer["cycles"], answer["read_bytes"], tuple(map(tuple, answer["order"]))
                self.assertEqual(expected, actual)

    def test_policy_metrics_match_compiled_simulator(self):
        for m, k, n in [(8, 8, 12), (5, 7, 10)]:
            data = f"{m} {k} {n}\n" + "1 " * ((m + n) * k)
            for capacity in (2, 3, 4):
                schedules = plan(m, k, n, cache=capacity)
                for name in ("row", "col", "snake"):
                    with self.subTest(m=m, cache=capacity, order=name):
                        out = subprocess.run(
                            [str(ROOT / "build" / "arrayscope"), "--order", name,
                             "--cache", str(capacity)], input=data, text=True,
                            capture_output=True, check=True, timeout=10)
                        run = json.loads(out.stdout)
                        for field, value in schedules[name].items():
                            if field == "order":
                                points = [[t["i"], t["j"]] for t in run["tiles"]]
                                self.assertEqual(value, points)
                            else:
                                self.assertEqual(value, run["stats"][field], field)

    def test_compulsory_transfers_and_eight_tile_limit(self):
        for shape in ((1, 1, 1), (6, 11, 12)):
            m, k, n = shape
            result = plan(*shape, size=3, cache=128, bandwidth=1)
            self.assertEqual(result["optimal"], result["row"])
            self.assertEqual(result["optimal"]["read_bytes"], k * (m + n))
        with self.assertRaises(ValueError):
            plan(9, 1, 9, size=3)
        with self.assertRaises(ValueError):
            plan(4, 1, 4, cache=1)

    def test_cli(self):
        command = [sys.executable, str(ROOT / "planner.py")]
        proc = subprocess.run(command + ["5", "7", "10", "--cache", "2"],
                              capture_output=True, text=True, check=True, timeout=10)
        self.assertEqual(json.loads(proc.stdout), plan(5, 7, 10))
        bad = subprocess.run(command + ["128", "8", "12"], capture_output=True,
                             text=True, timeout=10, check=False)
        self.assertEqual(bad.returncode, 2)
        self.assertIn("8 output tiles", bad.stderr)


if __name__ == "__main__":
    unittest.main()
