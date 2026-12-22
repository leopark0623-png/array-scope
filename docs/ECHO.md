# What does one extra reply cost?

[ArrayScope](../README.md) · [Offline comparison](../echo.html) · [All 192 cases](../examples/echo.csv)

A copy can delay the next read even when the receiver correctly discards it. This experiment puts one extra packet on the same simulated return port as the originals. Every original stays in the queue until its own handshake.

## Reproduce

Run from the extracted project with a C++17 compiler, Make, Python 3 and Node.js.

```sh
make build/arrayscope build/echo-test
./build/echo-test
python3 -B -m unittest discover -s tests -p test_echo.py -v
python3 -B examples/echo_study.py --check
python3 -B examples/echo_study.py --capture 4 1 > build/echo.json
node tests/echo.cjs
```

Open **echo.html** locally. The slider selects a recorded service period from 1 to 64. In the capture command the second argument selects no copy (0), the first reply (1) or the last (32). The [driver](../examples/echo_study.py) uses the same [synthetic signed operands](../examples/guard_study.py) for each run. One PE computes 32 products with one tag, two slots, zero sequence bits, a one-clock bound and one-clock read latency.

## The cost depends on which reply repeats

A reset at edge 0 precedes 16 input clocks. The first request issues at 17. Service starts at edge 18 and repeats every P clocks. With no copy the last of 32 replies arrives at 18 + 31P. Store and commit consume two more clocks. Counting edge 0 gives **21 + 31P clocks**. A copy of the first reply takes the next opportunity, delaying commit by P. A copy of the last reply leaves commit unchanged and extends drain by max(0, P − 2) clocks.

| P | Baseline clocks | First copied | Last copied | Drain after commit for last copy |
|---:|---:|---:|---:|---:|
| 1 | 52 | 53 | 52 | 0 |
| 4 | 145 | 149 | 145 | 2 |
| 64 | 2005 | 2069 | 2005 | 62 |

All 192 runs produce **−77568**. The driver checks each transferred lane pair, collection order, held edges and completion against this closed form. An independent [Python calendar](../verify/wire.py) reconstructs port use from grants, read delays, resets and readiness. Separate checks follow the PE inputs, stores and visible output.

## Why classify before ready?

Use P = 4 and copy the first reply. The wire shows the following events.

| Edge | What happens |
|---:|---|
| 18 | The original transfers signed bytes −128 and 127. The receiver remembers its address through edge 19. |
| 19 | The copy first appears while ready is low. The receiver records a discard decision. A new request reuses slot 0 later on this edge. |
| 20–21 | The sender holds the same packet. The receiver retains the decision past the deadline. |
| 22 | The copy consumes a service opportunity. Discarding it leaves the new reservation intact. |
| 26, 30 | The second and third original replies transfer in order. |

The [C++ control](../tests/echo.cpp) samples only when ready. At 22 the old address looks live again. The control accepts the copy and detects a duplicate when the real third reply arrives at 30. A [reset at 20](../tests/test_echo.py) interrupts service for one edge. Memory retains the copy and the filter still discards it at 22.

## Contract and limits

Add `--echo N --echo-delay D` to a [guarded wire run](GUARD.md). The injector saves the Nth original handshake (one-based, including discarded cancelled requests) and queues an intact copy for edge saved + D. Earlier due packets win. A tie goes to the copy. Reset pauses service. Both the packet and a held decision survive reset. The receiver sees only the address and lane data. The simulator checks its decision against the injector separately.

D must be between 1 and the lifetime B. The **first actual offer** must also occur within B clocks of the original handshake. A busy port can violate this even for D = 1. For example, copying reply 2 instead of 1 at P = 4 places it behind an earlier due read. The testbench rejects an out-of-bound offer or a missing original with exit code 2. [Late copies can alias a new request](GUARD.md). This experiment assumes stable held data and covers a single intact copy. [Burst arbitration](BURST.md) extends it to multiple copies. Recovery from corruption or arbitrary delays remains outside the model.

The JSON `echo` object records index, delay, saved, offered and discarded edges. With tracing, `wire` adds `hold-copy` and `discard` events with the same address and lanes. A copy uses no new read credit and never extends the deadline. Count its port occupancy from these events. The accelerator stops counting `stats.cycles` at commit. The zero-based `return_path.quiet_cycle` includes final memory drain. These are simulation clocks. RTL timing, area and physical performance remain unmeasured.
