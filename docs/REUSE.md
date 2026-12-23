# When a faster return port makes a later job slower

A cancelled read can still occupy a reply ID. In the [port replay](../share.html), Greedy frees room for two extra reads just before reset. The final job publishes at clock 37. With two more legal reply IDs it publishes at 28. Reserve finishes at 27.

![Greedy losses against fixed and equal-resource Reserve schedules](../examples/reuse.svg)

## Reproduce the experiment

Use Make, C++17 and Python 3.10+ from the project directory. The four lines run Reserve, Greedy, an offline control and the ten-ID design.

```sh
make build/watch build/guard-test
build/guard-test
build/watch <<'CASES'
2 8 10111 7 16 pool double 20 1 11 1 early 1 2
2 8 10111 7 16 pool double 20 1 11 1 greedy 1 2
2 8 10111 7 16 pool double 20 1 11 1 greedy 1 2 cap 3 2
2 8 10111 7 16 pool double 20 1 11 1 greedy 1 2 extra 9
CASES
python3 -B -m unittest discover -s tests -p test_reuse.py -v
python3 -B examples/reuse_study.py --check
```

Read the four `end` lines in order. Expect 27, 37, 27 and 28 clocks, each with result −30,728. The corresponding counts of `wait reuse` are 1, 11, 1 and 2. This event means the sender has room for a request and a free slot, but the next sequence numbers are still quarantined. Other work may overlap that wait.

## What caused the 719 losses?

[Reserve and Greedy](SHARE.md) use the same order and bounds for two duplicate replies. Reserve dedicates the port to copies. Greedy also serves originals when enough time remains to meet both deadlines. In **all 719** development cases where Greedy lost to Reserve, it issued one to three more reads across the two interrupted jobs. In 705 cases it also spent more clocks waiting for ID reuse.

We replayed just those losses with two controls. The [counts](../examples/reuse_controls.csv) group jobs by excess reads and whether reuse waits increased.

| Control with eight IDs | Still slower than Reserve |
| --- | ---: |
| Fill only serves originals before the next copy is eligible | 533 |
| Greedy with Reserve's issue ceilings | 0 |
| Fill with the same ceilings | 0 |

The optional `cap A B` suffix limits reads in the first two jobs to A and B (0–4 each). The final job is unrestricted. Capped Greedy matched both reference counts in every loss, tied Reserve 322 times and beat it 397 times. On a separate grid it matched both counts in all 285 losses, tied 126 and won 159. **This control needs a previous Reserve run.** Changing issue counts also changes slot selection and later traffic, so these results cannot assign an independent cost to each delayed copy.

A live alternative, `credit S R`, allows a fresh loan only when the due original matches an active credit and some slot can issue with its next ID before service. It retains the same worst-case deadline check, decides before sampling READY and keeps a held packet stable through reset. It reduces the development loss count to 324, but uses 7,885 more publication clocks in total than Greedy. The second grid shows the same tradeoff with 181 losses and 3,252 extra clocks.

## Spend two additional identifiers

The [receiver](../src/wire.hpp) has two tags and two slots per tag. A reply ID consists of tag, slot and sequence. With one sequence bit each address cycles through 0 and 1. For this pooled capture, append `extra M` to a bounded schedule to add sequence value 2 at each set bit of M (1–15). The address index is `2 * tag + slot`. Omit the suffix for the original layout. Use either the ceiling or the extension in a replay.

Mask 9 gives **3, 2, 2, 3** legal values by address. Each slot wraps locally. The receiver checks the legal range and preserves its per-ID expiration time through reset. On the last allowed edge it classifies the old copy before reissuing the ID. A stalled copy keeps that classification until transfer, even past expiry. [Boundary tests](../tests/guard.cpp) cover 16 masks × 4 addresses × 61 lifetime bounds, including illegal codes and cancellation during a held copy.

The ten-ID layout needs ten logical expiry timestamps and a two-bit sequence field. A uniform sixteen-ID layout uses the same field width and simpler wrap logic. The C++ model uses fixed backing arrays throughout. These are logical budgets. Area, clock frequency and physical memory savings remain unmeasured.

## Keep the baseline explicit

We chose mask 9 by the lowest total publication clocks among all six placements with two extra IDs on the development grid. We then kept it fixed on the second grid. Each row uses Greedy. Loss counts compare publication times on the same input. Drain time is reported separately in the [full totals](../examples/reuse_totals.csv).

| Grid | IDs | Total publication clocks | Slower than Reserve with 8 IDs | Slower than Reserve with matching IDs |
| --- | ---: | ---: | ---: | ---: |
| Development | 8 | 229,909 | 719 | 719 |
| Development | 10 | 218,472 | 90 | 227 |
| Development | 16 | 208,732 | 23 | 98 |
| Second grid | 8 | 96,099 | 285 | 285 |
| Second grid | 10 | 91,971 | 17 | 62 |
| Second grid | 16 | 89,061 | 15 | 42 |

Holding Greedy fixed, moving from eight IDs to ten saves **4.97%** and **4.30%** respectively. Holding ten IDs fixed, changing Reserve to Greedy saves 15,231 and 6,913 clocks. Sixteen IDs win on aggregate clocks, yet introduce four losses on the second grid where eight-ID Greedy had met or beaten eight-ID Reserve.

### A counterexample to monotonic improvement

Run this [witness](../examples/reuse_witness.csv) with and without the last two words.

```sh
printf '2 16 11000 7 16 pool double 20 1 11 1 greedy 6 2 extra 9\n' | build/watch
```

At clock 15 the extra capacity turns a wait into a read. Reset cancels it one clock later. Its reply takes the port at 25. A useful transfer moves from 26 to 30, and publication slips from **38 to 39**. This is the only development regression against eight-ID Greedy. There were none on the second grid. Neither observation guarantees a bound on unseen inputs.

## Scope and checks

The [generator](../examples/reuse_study.py) compares the [C++ capture](../tests/watch.cpp) with an [independent Python calendar](../verify/watch.py). It requires matching source clocks, admission, two discarded copies and the signed dot product on every successful replay. [Regression tests](../tests/test_reuse.py) include malformed controls and a corrupted sequence.

- Development uses all nonzero five-bit READY patterns, delays 2, 3, 8, 16, 32 and 64, first reset at 3–7 and reset gaps 1–9. Both slow windows are active. Of 8,370 inputs, 7,028 pass admission and 1,342 lack a guarantee.
- The second grid uses all nonzero six-bit patterns with one slow window and seven-bit patterns with two. Delays are 5, 13 and 37, first reset at 3 or 6 and gaps 2, 6 or 8. Of 3,420 inputs, 3,046 pass and 374 lack a guarantee. Periodic patterns can coincide across lengths.
- Both grids use one PE, a synthetic four-term INT8 dot product, two credits, a 20-clock lifetime, copy delays 11 and 1 and a shared two-reset budget. The per-packet stall bound is the maximum number of low samples before the third high over every starting phase. All variants agree on admission. Only admitted cases contribute to timing totals.

These simulations cover a narrow traffic model. They leave the default matrix scheduler unchanged. Larger tiled workloads and external RTL comparison remain open.
