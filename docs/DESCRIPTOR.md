# When three setup clocks cost eight

[ArrayScope](../README.md) · [Download ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) · [Offline lab](../descriptor.html) · [Trace generator](../examples/descriptor.py)

A controller needs the dimensions of the next matrix before it can reuse scratch space. What happens when a reset cancels that transfer, or when configuration delays a result just enough to miss the receiver?

![Two schedules for the same replacement job](../examples/descriptor.svg)

## Try the counterexample

Extract the ZIP and open **descriptor.html**. The controls replay 64 pairs of recorded C++ traces. In each pair the inputs, reset clock, read grants and receiver grants are identical. Only the setup protocol changes.

1. Start at reset 0, receiver phase 0, reads every clock. The new job multiplies −128 by 127. With a preloaded descriptor the result is offered at clock 6 and accepted at 8. Two loads and one activation move the offer to 9, so the receiver takes it at 16. Both results are −16,256. Adding three to the old completion time would give an unsafe estimate of 11.
2. Set the receiver phase to 1. Both now publish at 9. Setup consumes time the first schedule spent waiting.
3. Reset at 2 with full reads. The old job has accepted all 16 bytes but loses the activation edge. The replacement starts again at byte zero. Switch to sparse reads and compare the cancelled byte count.

| Read grants | Pairs finishing together | Pairs eight clocks apart |
| --- | ---: | ---: |
| Every clock | 20 | 12 |
| Clocks 2, 5, 8, … | 8 | 24 |

These counts describe four chosen reset clocks and all eight receiver phases per read mask. They are not workload probabilities.

## Protocol

Append `--descriptor` after `--reshape drain|overlap READY` on the [split-K command line](RESHAPE.md). Keep the same input format. Without the flag descriptors remain preloaded. The simulator checks all records and scratch reservations before clock zero, even if a reset will never be reached.

* Each attempt, including the initial job, fetches two 8-byte beats from a synthetic configuration source. The unsigned 32-bit fields are (M, K) then (N, pass depth). A beat uses the panel request port and its periodic read grant. Its payload arrives on acceptance. No queue slot or later panel response is involved. Denied beats stay stable.
* Panel returns from the cancelled job must drain first. In drain mode, outstanding spills must retire too. In overlap mode their receipts can coincide with setup. Panel requests cannot issue until the clock after activation. This simple order avoids partial layouts at the cost of serializing setup and input reads.
* Reset wins even on a grant or activation edge. It drops the shadow fields and advances the job number. The old active layout stays selected but idle. The next attempt always loads both beats. Activation atomically selects the new job and scratch partition. A separate publication handshake still guards output visibility.
* `L` events carry generation, byte offset, 8, accepted, field 1 and field 2. `I` carries generation, previous active generation (initially −1), 0, 1, kept words and scratch bytes. `descriptor_bytes` counts accepted configuration bytes separately from matrix traffic. `aborted_bytes` counts accepted bytes lost **before activation**. Cancelling computation after activation does not increase it. The invariant is `descriptor_bytes = 16 × activations + aborted_bytes`.

The [independent calendar](../verify/split_k.py) computes the two grant dates and clips them at the next pulse. A [second check](../verify/descriptor.py) reconstructs live traffic, accepted fields, cancelled bytes and valid layouts directly from the trace. Tests corrupt offsets, held data, generation, reset, activation and counters. The publication checker recomputes signed dot products.

## Bounding recovery

Pass `descriptor=True` to both [budget functions](../verify/restart_bound.py). Starting just after the last sampled reset, the coarse bound charges two worst read gaps plus one clock. The [phase-aware bound](DEADLINE.md) first budgets all outstanding returns. If that gives cursor t and R(t) is the first clock **after** a read grant at or after t, start panel loading at R(R(t)) + 1. Both grant functions are monotone. Delaying setup until residual responses retire covers overlap as well as drain because setup cannot consume a response slot. Recompute every later grant from the new cursor. The guarantee assumes no further reset.

## Reproduce

Use Make, a C++17 compiler, Python 3 and Node.js from the project directory.

```sh
make descriptor-check
python3 -B examples/deadline.py --sweep --descriptor
python3 -B examples/reshape_stress.py --seed 111 --descriptor
python3 -B examples/reshape_stress.py --seed 112 --descriptor
```

The first command checks the embedded traces, SVG, boundary cases and viewer logic. To regenerate the captures and figure after a reviewed change, run `python3 -B examples/descriptor.py --refresh`. The sweep first prints its original preloaded calibration, then runs 7,776 cases with setup enabled. These include 1,944 mixed drains and 3,888 runs with bypass. All recovery times stayed within both bounds. The phase bound was conservative in every sweep case.

| Seed | Runs | Simulated clocks | Activations | Configuration bytes lost | Exact phase bounds |
| --- | ---: | ---: | ---: | ---: | ---: |
| 111 | 2,048 | 1,291,899 | 6,709 | 2,584 | 172 |
| 112 | 2,048 | 1,464,797 | 6,744 | 2,792 | 228 |

These are finite software checks with synthetic data. Descriptor payload storage is 16 bytes per record outside matrix scratch. These examples use same-edge responses. The [delayed response experiment](FETCH.md) adds a shared return port. Physical register cost, addresses, host transport and clock frequency remain outside the model. It does not establish RTL equivalence, area or hardware performance.
