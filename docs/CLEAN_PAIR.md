# Which partial sum deserves the free slot?

[ArrayScope](../README.md) · [Interactive comparison](../return-lane.html#reuse) · [Contest-only CSV](../examples/clean_pair-rr.csv) · [Every-transfer CSV](../examples/clean_pair-rr-all.csv)

A split-K matrix multiply writes partial sums between passes. One free response slot can keep a clean copy after a write completes. A write that already supplied its value to a merge can occupy that slot and displace the next useful pair. Tracking which writes have served a merge reduces reload traffic in this experiment.

![With delay nine the unused policy serves the third and fourth merges locally and finishes in 69 clocks](../examples/clean_pair.svg)

## Reproduce

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `return-lane.html` locally. Scroll to **Which partial sum deserves the free slot?** Select **Forward on completion**, then move the slider from use 3 to 4. Each W number identifies a transaction within its own run. Compare corresponding output addresses across runs because extra reads change later IDs.

With Make, C++17, Python 3 and Node.js, run from the project root.

```sh
make clean-pair-check
make clean-pair-sweep
python3 -B - <<'PY'
from examples.clean_pair import replay
from verify.clean_pair import POLICIES
for name in POLICIES:
    job, uses, changes = replay(name, 9)
    print(name, job['cycles'], job['bytes']['R'])
    print(*uses, sep='\n')
    print(*changes, sep='\n')
PY
```

The quick target checks [directed cases](../tests/test_clean_pair.py), the saved traces and the [offline controls](../tests/clean_pair.cjs). The sweep regenerates both tables in memory, compares them with the checked-in files and runs seeded reset and replacement tests.

## One slot, three rules

Pass the policy name as the first argument to [`--posted`](POSTED.md). Each rule can forward from a pending write (Y), serve a retained copy (K) or request an external reload (R).

| Rule | Admission on write completion | Release |
|---|---|---|
| retain | Keep the most recently completed live write | Replacement, invalidation or reset |
| first | Keep the first live completion while the slot is free | Also release on a K hit |
| unused | Apply first and skip writes already forwarded to a merge | Same as first |

The [C++ model](../src/posted.hpp) samples a merge before retirement. A K hit under first or unused frees the slot for a simultaneous completion. A Y hit under unused marks the pending entry before that edge retires it. The write still updates external memory. Reset discards the clean copy and prevents late responses from refilling it. After retirement, allocating a new write to the same address invalidates the old copy. An allocation needing the last slot also evicts the copy. Neither rule delays a request to preserve a clean copy.

The synthetic 3 × 12 by 12 × 2 signed multiply uses three depth-four passes. The 140-byte data budget includes 20 bytes of input panels, five eight-byte panel slots and ten eight-byte posted slots. A clean pair borrows one idle posted slot. **Unused requires one forwarding flag per posted slot**, ten bits here, and control for same-edge forwarding. The budget excludes metadata, tags and combinational logic. Neither physical area nor maximum clock frequency has been measured.

## What changes at clock 38?

With ready mask 00011, [contest-only arbitration](TURNS.md) and spill delay 9, write 1 forwards at 38 and retires on the same clock.

- **First** saves write 1. Write 2 arrives at 39 and cannot enter. The next write to the same address as write 1 invalidates it at 40. At 41 the merge reloads the pair from write 2.
- **Unused** skips write 1, admits write 2 at 39 and serves it at 41. It also preserves write 3 at 48 through the competing completion at 49, so the merge at 51 hits.
- **Retain** serves write 2 at 41 but replaces write 3 at 49 and must reload at 51.

First and retain both take 84 clocks with 16 reload bytes. Unused takes 69 clocks with eight reload bytes. The [writer audit](../verify/clean_pair.py) reconstructs each decision from commands and receipts without consulting the configured latency. It uses transaction IDs to distinguish equal data. It records replacement, declined admission, forwarding, consumption, same-address invalidation and capacity eviction separately. Invalidating an obsolete value need not cause a later miss.

## Results and counterexample

The [driver](../examples/clean_pair.py) tries all 31 nonempty five-clock response masks, common read and write delays 1–16 and two round-robin rules. Panel delay is one. Each of the 992 settings runs all three policies against the Python calendar, independent prefix products and the trace audits. Each setting contributes once to the totals.

| Policy | Total clocks | Total reload bytes | Faster / tied / slower vs retain |
|---|---:|---:|---:|
| retain | 78,627 | 22,488 | baseline |
| first | 81,241 | 20,696 | 538 / 179 / 275 |
| unused | 73,228 | 16,256 | 548 / 403 / 41 |

Unused cuts aggregate reload bytes by 27.7% and clocks by 6.9%. It reloads fewer bytes in 581 settings and ties in 411. In **36** of those 581 settings it runs slower. Choose **Fewer bytes, slower** to see one case. With mask 00001 and delay 3, retain has its final pair available locally at 117 and finishes at 120. Unused reloads the last pair at 112, waits for its return at 119 and finishes at 122 despite reducing traffic from 40 to 32 bytes. **Largest saving** shows 102 to 76 clocks for mask 11100, delay 11 and rr-all.

To check the totals from the project root, run the following command.

```sh
python3 -B - <<'PY'
import csv
from pathlib import Path
rows = []
for path in sorted(Path('examples').glob('clean_pair-*.csv')):
    with path.open() as f:
        rows.extend(csv.DictReader(f))
for name in ('retain','first','unused'):
    group = [r for r in rows if r['policy'] == name]
    assert len(group) == 992
    print(name, *(sum(int(r[k]) for r in group) for k in ('clocks','reload_bytes')))
PY
```

An additional 1,536 mixed-shape simulations check ownership, reset, output publication and timing bounds. One-slot pressure and equal-valued odd tails have separate tests. The 992 comparisons characterize one workload and a bounded timing grid. They do not establish a general speedup or RTL equivalence.
