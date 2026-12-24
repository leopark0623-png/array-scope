# Can the response port serve useful work first?

An INT8 array shares a response port with a test source that injects two duplicate memory replies. The receiver must discard each duplicate, even after a reset. Giving a released copy priority protects its deadline but can delay the next original. **Lend** grants a waiting original the port whenever a worst-case timing check leaves enough room for the copies.

In 44,640 synthetic runs, Lend reduced delays to the second original from **442 to 89**. The sum of result times fell by just **0.074%**. Most runs were unchanged, and a reset can reverse the benefit.

![Reset timing and response arbitration](../examples/lend.svg)

## Try the reversal

Extract the [ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), keep the examples folder beside [lend.html](../lend.html), and open that page locally. Choose **Earlier result** and then **Reset penalty**. These runs have the same three-read dot product, two-byte packed link, alternating READY and ten-clock delay on read 1. Only the second reset moves. Each timing is the number of clocks to publication, including time before reset.

| Second reset | Rolling | Lend | Lend minus Rolling |
| --- | ---: | ---: | ---: |
| 1 | 27 | 25 | −2 |
| 19 | 41 | 43 | +2 |

Choose **Reset penalty** and step from clock 17. Clock indices start at zero. Both runs return −29,708.

| Clock | Rolling | Lend |
| ---: | --- | --- |
| 17 | Holds the first copy while READY is low | Holds the second original |
| 18 | Discards the copy | Accepts the second original and issues read 2 |
| 19 | Reset cancels the second original | Reset cancels read 2 |
| 20 | Drops the second original | Drops read 2 |
| 22 | Discards the second copy and restarts reads | Discards the first copy and restarts reads |
| 24 | Accepts the restarted reply | Discards the second copy |
| 26 | Waiting for the slow read | Accepts the restarted reply and issues the slow read |

The extra issue at 18 is wasted. The two-clock penalty comes from contention at 24 and low READY at 25. Total queue waits rise from 26 to 27. Counting queue waits alone would miss part of the effect.

**Broken assumption** selects reset 20. Lend's copy is held at 19, reset interrupts it at 20, and READY is low again at 21. One allowed low sample is insufficient. Rolling still finishes in 43 clocks. The viewer marks this comparison × and preserves the rejected prefix. Select the next row at the same column to see both finish with two allowed low samples. The three rows and three READY patterns cover 180 comparisons. Four lack a valid time for at least one policy.

## Grant rule

[Rolling](ROLLING.md) and Lend arm each copy when its original transfers. Both preserve A-before-B copy order and existing locks. Only the unlocked arbitration rule changes. H is the maximum age at first offer, S is the per-packet low READY allowance during copy service, and R is the shared pending-reset allowance. A held offer may complete after H.

For a loan on awake edge t, the [C++ model](../src/wire.hpp) starts the next free edge at t + S + 1. For each remaining armed copy in order, advance that edge to at least the release clock. Reject the loan if the resulting edge plus the remaining reset allowance exceeds that copy's deadline. Reserve another S + 1 clocks before testing its successor. The reset allowance is shared across the sequence. Selection precedes sampling READY.

If only A is armed, this test protects A even if the loan arms B. At B's transfer, at least one edge has elapsed since A. With no further loans, A can first appear within max(1, a − 1) awake edges of B, where a is A's release delay. B can then appear by age max(b, max(1, a − 1) + S + 1) + R. The [admission bound](ROLLING.md) covers this worst spacing. Every later loan rechecks the remaining windows. This reasoning assumes a bounded environment and two copies.

For the [two-read collision](../examples/rolling.svg), A transferred at 6. A new loan at 17 requires 17 + 1 + 1 + 2 = 21 as the latest first-offer clock. With H = 14 the deadline is 20 and Lend refuses. At H = 15 the deadline is 21 and it grants. The result moves from 22 to 21 clocks.

## Larger comparison

The [matched panel](../examples/lend_panel.json) holds H = 20, S = 1, R = 2, copy delays 11 and 1, and resets 0 and 1 fixed. Each row runs 5,580 seeded cases with sideband and packed parity. The slow read index starts at zero. Faster and slower refer to the time to publish a result.

| Slow read | READY | Faster | Same | Slower | Clocks saved in total |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | 1 | 2,557 | 8,602 | 1 | 2,943 |
| 0 | 1011 | 1,295 | 9,864 | 1 | 3,148 |
| 1 | 1 | 1,564 | 9,596 | 0 | 1,905 |
| 1 | 1011 | 1,032 | 10,127 | 1 | 2,169 |
| Total | | 6,448 | 38,189 | 3 | 10,165 |

The sums are 13,697,372 and 13,687,207 clocks. Savings range from −2 to +10 per run. One packed FIFO case adds 40 queue waits while finishing two clocks earlier. Each panel stores the exact inputs for its largest gain, slowdown and queue increase when positive.

To isolate the second original, the reference waits for both originals before arming any copy. Its second transfer remains observable even if it later refuses the replay. Of 442 delayed runs under Rolling, 353 regain the reference transfer time. All 89 remaining delays occur with periodic backpressure. [Raw samples](../examples/lend_locks.py) show the first copy already held at the preceding clock and accepted at the reference transfer clock. The original transfers one clock later. Preempting that held copy would change a valid packet before acceptance.

## Reproduce and check

Use C++17, Python 3.10+ and Node.js from the extracted project directory.

```sh
make build/watch build/lend-test
printf '2 10 10 0 19 pool double 20 1 11 1 lend 1 2 extra 9 mesh shift 0 fifo 1 2 shape 1 3 1 0\n' | build/watch --packed --slow-read 1
./build/lend-test
python3 -B -m unittest discover -s tests -p test_lend.py
python3 -B examples/lend.py --check
node tests/lend.cjs
make lend
```

Replace `lend` with `rolling` for the control. The short check rebuilds the reset study and checks saved panel totals. The last command also reruns the [large panel](../examples/lend_panel.py) and the lock audit. It can take several minutes.

- [Arbiter search](../tests/lend.cpp) visits 158,280 pending states across 144 small contracts. It branches on demand, reset and READY, checks held ownership and deadlines, and rejects a control that always grants an unlocked original. It collapses idle time between isolated copies and permits arbitrary demand on unlocked edges.
- [Python](../verify/share.py) independently explores worst-case service when granting an original. The panel checks both event schedules and audits raw bytes, signed operands and output products for Lend over 13,687,904 observed clocks including tails. The latest first offer was at age 17. In 186 runs copy service continued after publication.
- [Reset tests](../tests/test_lend.py) compare successful traces and rejected prefixes. [Viewer tests](../tests/lend.cjs) inspect every clock in the recorded comparisons.

The finite search covers the arbiter, not the entire array state space. These are model results for synthetic inputs. There is no guarantee for unrestricted backpressure, continuous duplicate streams, or physical hardware timing.
