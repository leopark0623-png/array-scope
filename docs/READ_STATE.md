# Can a cancelled read change a register?

A reset cancels the consumer of a memory request. The memory can still
reply. The slot must be freed exactly once, and the stale reply must
leave the live read register alone. A final matrix check can miss a
violation of this second rule.

![Three pending reads with different owners and a silent register overwrite](../examples/read_state.svg)

## Try the fault

Extract the ZIP and open [Reads across reset](../trace-reader.html#readState)
locally. In **Three outstanding reads**, move from edge 60 to 61. Tag 3
belongs to an abandoned job. In a deliberately faulty C++ build it replaces
the live result from tag 5. The final matrix is still `[2]` in both builds.
The normal model keeps the stale-response guard enabled.

Run these commands from the project root with Make, a C++17 compiler,
Python 3.10+ and Node.js 18+.

```sh
make read-state-check
python3 -B examples/read_state.py --case nested
python3 -B examples/read_state.py --case collision
python3 -B examples/read_state.py --case later
```

The [driver](../examples/read_state.py) builds a temporary copy with the
read response guard removed. It requires the event trace, numerical result,
retirement history and word sources to match the clean build. Then it
checks the register samples. The mutation never changes the working source.
To refresh the offline cases and illustration intentionally, run
`python3 -B examples/read_state.py --write` and `node tests/read_state.cjs --write`.

## The boundary is one edge wide

Each synthetic job multiplies a 1 × 2 row by a 2 × 1 column in two
depth-one panels. The jobs use 26 scratch bytes, including three 8-byte
request slots, and four more bytes for output staging. All use spill
address zero. A one-clock write and a reload at edge 14 make the first
job's partial sum observable. Edge numbers start at zero.

| Replay | Reset | Read due | Actual reply | First bad sample in faulty build |
| --- | ---: | ---: | ---: | ---: |
| minimal | 15 | 15 | 16 | 17 |
| collision | 21 | 21 | 22 | 23 |
| later | 22 | 21 | 21 | None |
| reserved | 15 | 18 | 19 | 20 |
| priority | 15 | 18 | 18 | 19 |
| busy | 15 | 32 | 32 | 33 |

On a simultaneous reset and eligible reply, reset wins. The outstanding
read is marked stale. With a reset one clock later the reply has already
written the register legitimately. The reset clears the waiting flag
and leaves the last accepted response stored. The later job cannot
consume that payload until its own tag arrives.

The [probe](../src/posted.hpp) samples the actual waiting bit, last live tag
and both response words **before** each edge. The [clock](../src/split_k.cpp)
takes the sample before applying reset or ticking the port. The normal
executable omits the probe. The driver compares both executables.

Across all read delays from 1 through 64 on an always-open lane, moving
reset onto the due edge exposes **64 out of 64** injected overwrites.
Moving reset one edge later gives **zero alarms in 64 controls**.
None of the 64 overwrites changes the output. This measures sensitivity
to one specific mutation.

## Counting without duplication

In the nested example, resets occur at 15 and 31. A physical read
occupies a slot on edges strictly after issue through and including
retirement. Slot use and elapsed time answer different questions.

| Tag | Issue | Return | Slot-clocks | Disposition |
| ---: | ---: | ---: | ---: | --- |
| 1 | 14 | 78 | 64 | Cancelled at 15 |
| 3 | 30 | 60 | 30 | Cancelled at 31 |
| 5 | 46 | 51 | 5 | Used by the final job |

The sum is 99 slot-clocks. The union spans 64 clocks, from 15 through
78. Adding the three durations counts 35 extra slot-clocks. All three
reads coexist on edges 47 through 51. The whole run takes 80 clocks.

The timeline assigns each occupied edge to exactly one class, in order.

| Class | Meaning | Nested clocks |
| --- | --- | ---: |
| X | Reset with outstanding reads | 2 |
| J | Blocking read wait of the final job | 5 |
| D | Blocking read wait of a job later discarded | 0 |
| Z | Drain with stale reads pending | 25 |
| S | Other activity while only stale reads remain | 32 |

A dot denotes no pending read. S can include stalls. It is not a speedup
estimate. In the **busy** case a stale reply clears the waiting flag in
the faulty build while a new request is still pending. The controller
also checks the returned tag, so the old word never reaches the output.

## Independent checks and limits

The [checker](../verify/reload_wait.py) reconstructs owners from accepted
requests and resets. It orders eligible replies by due edge and tag and
checks the shared lane against descriptor offers. The **reserved** case
lets a descriptor take edge 18 ahead of tag 1. The **priority** case
returns tag 1 at 18. Both finish in 37 clocks. A descriptor reservation
is recorded separately from ordinary spill contention.

The [regressions](../tests/test_read_state.py) cover 15 masks with two
openings per six clocks, three arbitration settings and three delay choices.
They also exercise consecutive resets, both data lanes, malformed samples,
wrong wait tags and displaced replies. The [publication checker](../verify/publication.py)
recomputes staged outputs from the operands.

This experiment uses one unpaused clock domain and one shared return lane
with fixed per-job delays. It excludes split response queues, independent
ingress and simultaneous panel traffic. These are software simulation
results. RTL timing, physical area and device behavior remain unverified.
