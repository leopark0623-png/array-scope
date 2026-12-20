"""Black-box checks for ArrayScope. Build with make before running unittest."""

from itertools import accumulate, product
import json
from pathlib import Path
import random
import subprocess
import unittest


EXE = Path(__file__).resolve().parents[1] / "build" / "arrayscope"


def operands(m, k, n, rng):
    def matrix(rows, cols):
        return [[rng.randrange(-128, 128) for _ in range(cols)] for _ in range(rows)]
    return matrix(m, k), matrix(k, n)


def encode(a, b):
    lines = [[len(a), len(b), len(b[0])], *a, *b]
    return "".join(" ".join(map(str, line)) + "\n" for line in lines)


def matmul(a, b):
    """Unbounded Python integers, no scheduling or tiling."""
    columns = list(zip(*b))
    return [[sum(x * y for x, y in zip(row, col)) for col in columns] for row in a]


def layout(m, n, size, order):
    def rank(ij):
        i, j = ij
        if order == "col":
            return j, i
        if order == "snake" and (i // size) % 2:
            return i, -j
        return i, j

    origins = product(range(0, m, size), range(0, n, size))
    for i, j in sorted(origins, key=rank):
        yield i, j, min(m - i, size), min(n - j, size)


def resident(history, capacity):
    """Reconstruct the L most recent distinct panels, without simulating eviction."""
    recent = set()
    for tag in reversed(history):
        recent.add(tag)
        if len(recent) == capacity:
            break
    return recent


def expected_cells(a, b, size, i, j, h, w):
    # Schedule each *product* at its geometric arrival time. No shifting
    # registers, validity bits, or accumulator state are shared with the DUT.
    wave = [[None] * (size * size) for _ in range(len(b) + h + w - 2)]
    for r, c in product(range(h), range(w)):
        left = a[i + r]
        right = [row[j + c] for row in b]
        prefixes = accumulate(x * y for x, y in zip(left, right))
        for q, subtotal in enumerate(prefixes):
            wave[q + r + c][r * size + c] = [q, left[q], right[q], subtotal]
    return wave


def invoke(stdin, *args):
    return subprocess.run([str(EXE), *args], input=stdin, text=True,
                          capture_output=True, timeout=15, check=False)


class ModelTests(unittest.TestCase):
    def run_model(self, a, b, **flags):
        args = [v for name, val in flags.items() for v in ("--" + name, str(val))]
        proc = invoke(encode(a, b), *args)
        self.assertEqual(proc.returncode, 0, proc.stderr[:500])
        return json.loads(proc.stdout)

    def check_run(self, a, b, *, size=4, order="row", cache=2, stalls=0,
                  bandwidth=8, trace=1):
        run = self.run_model(a, b, size=size, order=order, cache=cache,
                             stalls=stalls, bandwidth=bandwidth, trace=trace)
        m, k, n = len(a), len(b), len(b[0])
        self.assertEqual((run["m"], run["k"], run["n"]), (m, k, n))
        self.assertEqual((run["a"], run["b"]), (a, b))
        self.assertEqual(run["c"], matmul(a, b))
        self.assertEqual((run["size"], run["order"], run["cache"], run["bandwidth"]),
                         (size, order, cache, bandwidth))
        self.assertIs(run["stalls"], bool(stalls))

        def clocks(count):
            return -(-count // bandwidth)

        stats = dict(macs=m * n * k, write_bytes=4 * m * n, read_bytes=0,
                     hits=0, misses=0, compute=0, load=0, store=0, stall=0)
        history = []
        tiles = list(layout(m, n, size, order))
        self.assertEqual(len(run["tiles"]), len(tiles))
        cursor = 0
        idle = [None] * (size * size)
        for tile, (i, j, h, w) in enumerate(tiles):
            tags = (("A", i), ("B", j))
            previous = resident(history, cache)
            hit_a, hit_b = (tag in previous for tag in tags)
            history.extend(tags)
            loads = (0 if hit_a else h * k, 0 if hit_b else k * w)
            load_a, load_b = map(clocks, loads)
            compute = k + h + w - 2
            frozen = (compute + 2) // 5 if stalls else 0
            store = clocks(4 * h * w)
            end = cursor + load_a + load_b + compute + frozen + store
            self.assertEqual(run["tiles"][tile], dict(
                i=i, j=j, h=h, w=w, a_hit=hit_a, b_hit=hit_b, begin=cursor, end=end
            ))
            stats["hits"] += hit_a + hit_b
            stats["misses"] += 2 - hit_a - hit_b
            stats["load"] += load_a + load_b
            stats["read_bytes"] += sum(loads)
            stats["compute"] += compute
            stats["stall"] += frozen
            stats["store"] += store
            if trace:
                events = [("loadA", -1, idle)] * load_a + [("loadB", -1, idle)] * load_b
                for s, cells in enumerate(expected_cells(a, b, size, i, j, h, w)):
                    if stalls and s % 5 == 2:
                        events.append(("stall", s, idle))
                    events.append(("mac", s, cells))
                events.extend([("store", -1, idle)] * store)
                self.assertEqual(len(events), end - cursor)
                for t, (phase, step, cells) in enumerate(events, cursor):
                    self.assertEqual(run["trace"][t], dict(
                        cycle=t, phase=phase, tile=tile, step=step, cells=cells
                    ), f"tile {tile}, cycle {t}, {phase}, step {step}")
            cursor = end
        stats["cycles"] = cursor
        self.assertEqual(run["stats"], stats)
        self.assertEqual(len(run["trace"]), cursor if trace else 0)
        return run

    def test_defaults_and_negative_products(self):
        a, b = [[-128, 127, 1]], [[127, -128], [-128, 127], [1, 0]]
        default = self.run_model(a, b)
        self.assertEqual(default["c"], [[-32511, 32513]])
        self.assertEqual(default, self.check_run(a, b, trace=0))

    def test_one_pe_and_single_scalar(self):
        self.check_run([[-128]], [[-128]], size=1, bandwidth=1, stalls=1)
        self.check_run([[1, -2], [4, 0]], [[3], [7]], size=1, order="col")

    def test_every_signed_byte_product(self):
        # K=1 isolates the multiplier. Four outer products cover 256² pairs.
        halves = (range(-128, 0), range(128))
        for rows, cols in product(halves, repeat=2):
            with self.subTest(rows=rows, cols=cols):
                self.check_run([[x] for x in rows], [list(cols)], size=16, trace=0)

    def test_largest_accumulations(self):
        a = [[-128] * 128] * 64 + [[127] * 128] * 64
        b = [[-128] * 128 for _ in range(128)]
        run = self.check_run(a, b, size=16, cache=128, bandwidth=65536, trace=0)
        self.assertEqual(run["c"][0][0], 2097152)
        self.assertEqual(run["c"][-1][-1], -2080768)
        self.assertEqual(run["stats"]["misses"], 16)

    def test_hand_counted_schedule_comparison(self):
        a, b = operands(8, 8, 12, random.Random(19))
        # Six 4x4 tiles. Compute costs 84 cycles, stores cost 48.
        for order, reads, total in [("row", 256, 164), ("snake", 224, 160), ("col", 288, 168)]:
            with self.subTest(order=order):
                run = self.check_run(a, b, order=order)
                self.assertEqual(run["stats"]["read_bytes"], reads)
                self.assertEqual(run["stats"]["cycles"], total)

    def test_stalled_and_unstalled_wavefronts_match(self):
        a, b = operands(5, 7, 10, random.Random(42))
        normal = self.check_run(a, b, order="snake", bandwidth=5)
        paused = self.check_run(a, b, order="snake", bandwidth=5, stalls=1)

        def payload(run):
            return [(e["tile"], e["step"], e["phase"], e["cells"]) for e in run["trace"]
                    if e["phase"] != "stall"]

        self.assertGreater(paused["stats"]["stall"], 0)
        self.assertEqual(payload(normal), payload(paused))

    def test_eviction_and_clipped_tiles(self):
        a, b = operands(7, 3, 9, random.Random(913))
        for order, capacity in product(("row", "col", "snake"), (2, 3, 4, 7)):
            with self.subTest(order=order, capacity=capacity):
                self.check_run(a, b, size=3, order=order, cache=capacity, bandwidth=7)

    def test_seeded_differential(self):
        rng = random.Random(0xA22A)
        for case in range(72):
            m, k, n = (rng.randint(1, 10) for _ in range(3))
            config = dict(size=rng.choice((1, 2, 3, 4, 5, 8, 16)),
                          order=rng.choice(("row", "col", "snake")),
                          cache=rng.randint(2, 9), bandwidth=rng.choice((1, 4, 7, 16, 65536)),
                          stalls=case % 2)
            with self.subTest(case=case, shape=(m, k, n), **config):
                self.check_run(*operands(m, k, n, rng), **config)

    def reject(self, stdin, *args):
        result = invoke(stdin, *args)
        self.assertEqual(result.returncode, 2, result.stderr[:500])
        self.assertTrue(result.stderr.strip())

    def test_reject_bad_input(self):
        for bad in ("", "0 1 1", "1 -1 1", "1 1 129", "1 1 1 0",
                    "1 1 1 -129 0", "1 1 1 0 128", "1 1 1 0 1.25", "1 1 1 0 1x",
                    "1 1 1 0 0 1", "1 1 1 0 0 junk", "1 1 1 0 999999999999999999999"):
            with self.subTest(stdin=bad):
                self.reject(bad)

    def test_reject_bad_cli(self):
        for args in (("--size", "0"), ("--size", "17"), ("--cache", "1"),
                     ("--cache", "129"), ("--order", "sweep"), ("--bandwidth", "0"),
                     ("--bandwidth", "65537"), ("--stalls", "2"), ("--trace", "-1"),
                     ("--size", "2x"), ("--size",), ("--unknown", "4"), ("stray",)):
            with self.subTest(args=args):
                self.reject("1 1 1 0 0", *args)

    def test_trace_limit_applies_only_to_recording(self):
        a, b = operands(32, 128, 16, random.Random(31))
        plain = self.check_run(a, b, size=16, bandwidth=1, trace=0)
        self.assertGreater(plain["stats"]["cycles"] * 16 * 16, 2_000_000)
        self.reject(encode(a, b), "--size", "16", "--bandwidth", "1", "--trace", "1")


if __name__ == "__main__":
    unittest.main()
