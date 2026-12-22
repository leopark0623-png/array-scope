# How much does safe slot reuse cost?

[ArrayScope](../README.md) · [Interactive comparison](../guard.html) · [Inputs](../examples/guard.txt) · [Timing CSV](../examples/guard.csv) · [Failure CSV](../examples/guard-faults.csv)

A late copy of a valid reply can match a newer read after [address reuse](WIRE.md). Assume a duplicate may reach the receiver at most **B clocks after the original handshake**, including time spent under backpressure. How much throughput do we give up to keep the old address unavailable? What changes if the memory returns extra sequence bits?

## Reproduce

From the project directory, build with a C++17 compiler and use Python 3. Open **guard.html** from the extracted ZIP. The viewer reads embedded captures and works offline.

```sh
make build/arrayscope build/guard-test
./build/guard-test
python3 -B -m unittest discover -s tests -p 'test_guard.py' -v
python3 -B examples/guard_study.py --check
node tests/guard.cjs
```

The last command tests the interface. To capture the timing reversal, run the following command. Change the first two arguments of `args` to `0,0` for the baseline or `1,1` for a one-bit sequence.

```sh
python3 -B - <<'PY'
from examples.guard_study import args, RAW
import subprocess
subprocess.run(['build/arrayscope', *args(1,0,(8,2),'1')], input=RAW, text=True, check=True)
PY
```

## Address contract

In a [two-credit wire run](MODEL.md), add `--lifetime B` (1–64 clocks) and optionally `--sequence-bits b` (0–3, default 0). Omitting both preserves the exactly-once model. The guard covers whole, unchanged copies of **already accepted** replies. The simulator stops on a detected violation. It has no recovery mechanism for dropped or corrupted packets.

1. By default the lowest eligible slot issues its next sequence modulo 2ᵇ. [Rotation](ROTATION.md) changes priority while keeping the same guard. The full key is (tag, slot, sequence). With zero sequence bits the key stays fixed for that slot.
2. After accepting or discarding a reply on edge t, the receiver sets the earliest reissue edge for that key to t+B. Buffered replies still own their slot until collection or reset. A held offer cannot change sequence or data.
3. Reset preserves both sequence counters and deadlines. Cancelled requests still drain before their tag can issue again. A cancelled reply starts its window when accepted, even if the original request predates several resets.

**Why the boundary works.** Service precedes issue. On edge t+B the old key is still unavailable during service. A request issued later on that edge can first receive a reply at t+B+1 because read latency is at least one. At every age from 1 through B, the key is free, buffered or different from the current key, so its duplicate cannot be consumed as a new reply. A memory interface allowing zero-cycle returns would need a different rule.

The guarded JSON includes `guard` with `lifetime` and `bits`. Wire events become `[clock, action, tag, slot, sequence, lanes]`. The unguarded format is unchanged. The last legitimate transfer defines the reported quiet edge. A system powering down the receiver or clearing its history must also account for the duplicate window.

## Compare the cost

The [study](../examples/guard_study.py) uses one processing element and two read slots. A reset at clock 0 selects a signed 1 × 32 by 32 × 1 product. Load clocks 1–16 precede the first issue at 17. All healthy runs produce **−77568**. Timing includes reset, loads, computation, store and commit. Nine combinations of periodic latency and ready mask each have an unguarded baseline and 40 guarded configurations. Latency is indexed by absolute issue clock, ready by service clock.

For one-clock reads, always ready, B = 4, the unguarded baseline takes 52 clocks.

| Extra sequence bits per reply | Logical deadline entries | Clocks through commit | Extra clocks |
| ---: | ---: | ---: | ---: |
| 0 | 2 | 97 | 45 |
| 1 | 4 | 59 | 7 |
| 2 | 8 | 52 | 0 |
| 3 | 16 | 52 | 0 |

Each tag needs 2 × 2ᵇ deadline entries in this design, plus a b-bit counter per slot. The two-bit configuration uses four times as many entries as waiting alone. Both have the same four bytes of operand payload. The C++ implementation reserves a fixed maximum array and uses wide simulation clocks. Logical entry counts describe the algorithm. They do not measure memory allocation, synthesized area or clock frequency.

### When waiting wins

Select **When waiting wins**. Even issue clocks take eight clocks to return, odd ones take two. The port is always ready. The unguarded design and the one-bit design at B = 1 both take **149 clocks**. Waiting with zero sequence bits takes **116**. Each schedule has 16 slow reads and 16 fast reads.

| Event | Immediate reuse | One-clock delay |
| --- | --- | --- |
| First two issues | 17, 18 | 17, 18 |
| Third issue | 19 | 20 |
| Third reply accepted | 21 | 28 |
| Third reply collected | 27 | 28 |
| Total time buffered across 32 reads | 90 | 0 |

The third read initially overtakes the second, which returns at 26. Both slots remain occupied until that older reply arrives. Waiting one clock shifts the issue pattern and keeps the later replies in order. The aggregate buffered time sums collection minus acceptance per read. It can overlap other work, so a reduction of 90 buffered clocks saves only 33 elapsed clocks. In four of the 90 matched groups zero bits beat one bit. This depends on the periodic service pattern.

## Try a duplicate one clock too late

The [receiver test](../tests/guard.cpp) offers a previous reply to an isolated copy of the receiver before service, including idle edges. Across both priority policies, all 64 bounds and four sequence widths it rejects 661,836 in-window probes over 200 edges per configuration. A separate held-offer test resets the receiver before acceptance. These probes leave the original schedule intact.

The [substitution experiment](../examples/wire_study.py) instead replaces one scheduled reply in a temporary C++ build. In the four-clock, two-bit example, the reply at 18 is rejected at 19–21 for a sequence mismatch and at 22 because the slot is free. At 23 its address is live again. The substituted result is **−95648**. The independent trace checker detects the first wrong operand at 23. The same age-five alias appears with zero or one sequence bit. The CSV lists only target clocks with a transfer.

The independent Python schedule starts from the input dimensions, service masks and latency pattern. It looks back 2ᵇ transfers per slot and compares every wire event and commit edge. Additional [regression tests](../tests/test_guard.py) cover multi-tile resets, sequence wrap, trace mutations and malformed options. These results concern synthetic software experiments. Extra traffic competing for an actual bus, unbounded duplicates, RTL timing and physical implementation remain outside this comparison.
