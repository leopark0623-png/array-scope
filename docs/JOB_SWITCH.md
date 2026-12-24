# When does restarting sooner cost more?

[ArrayScope](../README.md) · [Split-K](SPLIT_K.md) · [Workloads and graph](../examples/job_switch.py) · [Consumer monitor](../verify/publication.py)

A reset can arrive after the accelerator has issued writes but before memory has acknowledged them. The replacement job has different signed operands and reuses the same addresses. Should it wait for every old write or start reading inputs immediately?

With one reset at clock 15, overlapping the restart saves **16 clocks**. Add resets at 90 and 91 and the same policy costs **8 extra clocks**. Both schedules publish exactly one complete result for the last job in each comparison.

![Clocks saved by overlapping recovery for 103 reset sequences. Bars below zero show slower completion.](../examples/job_switch.svg)

For changes to M, K, N or D, see [variable-width conflicts and recovery bounds](RESHAPE.md).

## Reproduce the comparison

Run from the project root with a C++17 compiler, Make and Python 3.

```sh
make switch-check
printf '1 3 3 1 44 1 1 1 15 1 1 2 3 1 2 3 4 5 6 7 8 9 -2 3 1 8 -1 0 1 0 7 1 2 4\n' |
  build/split-k --refill dual --queue 2 1,2 01 --posted retain 3 32 01 --lane rr --replace overlap 00000001
```

Expect `"commit":[1,119]` and `"c":[-12,4,25]`. Clocks start at zero, so this takes 120 clocks. Substitute `drain` for `overlap` to move the commit to clock 135. To inspect the reversal, run the following after building.

```sh
python3 -B - <<'PY'
from examples.job_switch import checked
for mode in ('drain', 'overlap'):
    job = checked((15, 90, 91), mode)
    print(mode, job['commit'], job['c'], job['discarded_bytes'])
    print('responses', job['returns'])
    print([(t, e) for t, e in enumerate(job['events'])
           if e[0] in ('W', 'C', 'X', 'V') and (e[4] or e[0]=='X')])
PY
```

## Follow the missed slot

The synthetic tile multiplies a 1 × 3 row by a 3 × 3 matrix with depth one. Both policies reserve 44 bytes of scratch (4 for panels, 16 for two input slots, 24 for three posted slots) plus 12 bytes of external output staging. Input delays alternate between one and two clocks. Spills have a fixed 32-clock delay. The shared return lane uses round-robin arbitration. The consumer accepts publication once every eight clocks.

At reset 15, two old writes remain. Overlap can write word zero at 46 after the old write retires at 45, even though word two remains busy through 47. Drain waits and issues its first new write at 60. With two more resets, that head start leaves a different set of pending writes.

| Event for resets at 15, 90, 91 | Drain | Overlap |
| --- | ---: | ---: |
| Last two writes issued before reset 90 | 60, 62 | 80, 83 |
| Staged bytes discarded at 90 | 0 | 8 |
| Those writes retire | 93, 95 | 113, 115 |
| First store for job 3 | 108 | 114 |
| Last response for job 3 | 177 | 183 |
| Result accepted | 183 | 191 |
| Total clocks | 184 | 192 |

Job 2 is cancelled before it can issue work. Both runs return `[-32512,-1,-114]` for job 3. The response at 183 uses the entire clock. Publication can begin only on the following clock, so overlap misses the ready slot at 183 and waits until 191.

## Interface and correctness

Append `--replace drain|overlap READY` after `--posted` and any `--lane` option. READY is a periodic binary string of 1–32 bits containing a one, indexed by absolute clock. After the [usual input](SPLIT_K.md), append one more row-major A, B pair for each scheduled reset, including pulses beyond completion. All jobs share M, K, N and D. Omit the flag to retain the original replay interface.

* A sampled reset (`X`) cancels the current job and selects the next pair, even during recovery or when the consumer is ready. Time and outstanding response obligations continue. Drain waits for outstanding posted traffic before new inputs. Overlap still obeys the selected [posted policy](POSTED.md) and input queue recovery.
* Each accepted `C` stages one or two INT32 words. Only a final `[V, generation, 0, 4*M*N, accepted, 0, 0]` handshake publishes the complete tile. The offer persists under backpressure until accepted or cancelled. This models a visibility flag on an external buffer of 4MN bytes, with no copy on commit.
* `commit` gives the generation and acceptance clock. `bytes.C` counts all staged traffic. `discarded_bytes` counts cancelled traffic. The [monitor](../verify/publication.py) computes each offered word directly from the selected operands, checks coverage, tracks outstanding spill receipts and rejects early, interrupted or duplicate publication. The [calendar model](../verify/split_k.py) separately checks the full trace.

### What a final-value test can miss

At clock 56 a reset discards eight staged bytes. At 87 it discards all twelve. At 88 the first result has already been accepted. The check builds a temporary C++ variant that gives ready priority over reset at publication. Both adjacent cases pass. At 87 the faulty build releases job 0's valid-looking `[30,36,42]` instead of waiting for job 1's `[-12,4,25]` at 175. The monitor flags the reset edge itself.

## Coverage and limits

| Synthetic experiment | Pairs | Overlap faster | Equal | Slower |
| --- | ---: | ---: | ---: | ---: |
| One reset at every baseline clock for spill delays 1, 4, 8, 16, 32, 64 | 416 | 213 | 203 | 0 |
| Resets at 15, t, t+1 for t from 16 through 118 and delay 32 | 103 | 69 | 8 | 26 |

The single-reset sweep checks 126,392 modeled clocks, including 18 cases with a partial tile and 25 interrupted publication offers. Every chart pair commits generation 3. The check regenerates the graph in memory and compares it with the committed SVG.

For a wider sample run `python3 -B examples/switch_stress.py` after building. The [seeded test](../examples/switch_stress.py) exercises 240 shapes and timing configurations across four posted policies and both restart modes. Each run uses fixed dimensions. The policy counts above apply only to the specified schedules. These simulations do not establish a universal progress bound, RTL equivalence, physical memory costs or hardware speed.
