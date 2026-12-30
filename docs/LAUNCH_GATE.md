# Can a reset leave a launch decision alive?

[ArrayScope](../README.md) · [Offline trace](../launch-gate.html) · [C++ gate](../src/launch_gate.hpp) · [Independent checker](../examples/launch_gate.py)

The scheduler should ignore every sample taken before a reset. Checking only the final matrix would miss a controller that enables loads early. Here the observed output on **every** edge is the controller action and whether the read pin was sampled.

## Reproduce a failure

From the project directory, use a C++17 compiler, make, Python 3 and Node.js. Open the offline trace in a browser after extracting the ZIP. It needs no server.

```sh
make launch-gate-check
python3 -B examples/launch_gate.py --stale
python3 -B examples/launch_gate.py --stale --replay 0040000000
python3 -B examples/launch_gate.py --replay 0040000000
```

The two commands with `--stale` intentionally exit 1. They change a copy of the exported transition table. On reset during lookup this copy reports reset correctly but retains the lookup state. The live simulator is unchanged. Each digit is one edge, with reset worth 4, read READY worth 2 and response READY worth 1. Start at edge 0 in the initial state. A reset digit consumes a whole edge and overrides both pins.

The default configuration is `--config 3 2 1 0 2`. It uses a registered read observation, two decision clocks and a one-clock gap after the first response sample if another is needed.

| Edge | Pins | Correct | Injected fault |
|---:|:---:|---|---|
| 0 | 000 | Read pin | Read pin |
| 1 | 000 | Sample 0 | Sample 0 |
| 2 | 100 | Reset | Reset |
| 3 | 000 | Read pin | Lookup |
| 4 | 000 | Sample 0 | Sample 0 |
| 5 | 000 | Lookup | Decide |
| 6 | 000 | Sample 0 | Decide |
| 7 | 000 | Decide | Load enabled |
| 8 | 000 | Decide | Load enabled |
| 9 | 000 | Load enabled | Load enabled |

The shortest distinguishing input is `0040`. The [tests](../tests/test_launch_gate.py) also try all 512 three-edge strings and check every prefix. Both runs show load enabled at edge 9. A final-state comparison would miss the two early enables. Try toggling reset at edge 2 in the demo.

## Contract and independent calculation

[Flight](../src/stream.hpp) uses the same gate as the [graph exporter](../tests/launch_gate.cpp) for start masks. Flight hands control to the scheduler on the first enabled edge. A blocked port may still refuse the transfer. The isolated gate holds enable through subsequent edges until reset.

Configuration fields are mask, decision delay, first gap, second gap and mode. Mask bits 0 through 6 name the empty prefix, 0, 1, 00, 01, 10 and 11. A set bit requests another sample and requires its ancestors. A gap applies only when the next sample exists.

- Mode 0 ignores the read pin. Zero delay is legal.
- Mode 1 observes read READY alongside the first action. High selects one decision clock, low continues normally.
- Mode 2 reserves a clock for read READY. High selects one decision clock after that edge. Low starts ordinary observation on the following edge. Both read modes require positive delay.

The C++ gate follows child indices and decrements counters. Python retains the actual response prefix and uses elapsed time from the last reset. If the first ordinary edge is T, possible sample times are T, T + 1 + gap1 and T + 2 + gap1 + gap2. At a leaf, count the delay from the edge immediately after the last sample, or from T if none were taken.

The exporter starts at state zero and writes eight action/successor pairs per state in digit order. X, R, S, W, D and L mean reset, read observation, response observation, lookup, decision and load enable. Lowercase s and d also observe read READY. Breadth-first search starts with the pair of initial states. It compares all eight outputs before closing each reachable pair. A repeated pair has the same future for every input suffix, so no trace length cutoff is needed. The first mismatch gives a shortest replay. State IDs need not match.

## Results and scope

```sh
python3 -B examples/launch_gate.py --full
# A single partition of the same sweep
python3 -B examples/launch_gate.py --full --mask 127
```

The full sweep ran in 26 mask partitions. Each mask has 81 gap pairs and 65 + 64 + 64 delay choices across modes. Counts include configurations whose unused gaps have no effect.

| Sweep | Configurations | Reachable pairs | Transitions | Reset transitions | Mismatches |
|---|---:|---:|---:|---:|---:|
| Quick | 1,352 | 130,536 | 1,044,288 | 522,144 | 0 |
| Full | 406,458 | 75,443,724 | 603,549,792 | 301,774,896 | 0 |

A second count checks coverage. A binary tree with n internal prefixes has n + 1 leaves. Count one state per internal prefix, each gap clock on the path to each non-root internal prefix, and delay + 1 states per leaf including held enable. Add zero, one or three for the three modes respectively. Parallel bypass adds a distinct held state. Registered observation also adds an initial read state and a separate bypass decision. This counts paired histories, not physical registers.

The quick target checks 24 end-to-end flight traces through the first valid request and the final numerical result. The [demo test](../tests/launch_gate.cjs) compares the embedded table and fault behavior with Python in a mock DOM. The full sweep covers the isolated software gate under arbitrary pins and repeated resets. Flight uses periodic pins and can [restart the replacement before its first transfer](LAUNCH_RESTART.md). The sweep makes no claim about arbitrary resets in the mesh, RTL simulation, synthesis, timing closure or device measurements.
