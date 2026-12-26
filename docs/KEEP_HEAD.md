# A receiver that cannot roll back

A trace logger may act on each accepted byte immediately. If the reader alone resets after three bytes, replaying the word from its beginning sends those three bytes twice. The [shared reset model](TRACE_LINK.md) is correct when the receiver also discards partial words. This experiment gives the receiver its own reset boundary.

[Inspect four captures offline](../trace-reader.html#keep-head) · [C++ reader](../src/trace_port.hpp) · [Serializer](../src/coupled.hpp) · [Byte monitor](../verify/trace_link.py)

![A reset at 55 leaves 19 accepted bytes under shared replay and 16 with a live receiver](../examples/keep_head.svg)

## Replay the failure

From the project directory use Make, a C++17 compiler, Python 3.10+ and Node.js 18+.

```sh
make keep-head-check
python3 -B examples/keep_head.py --case last
python3 -B examples/keep_head.py --case stall
python3 -B examples/keep_head.py --case return
python3 -B examples/keep_head.py --case burst
```

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `trace-reader.html` locally. Select **Live receiver**. Step between events or scrub by clock. The chart shows all physical transfers. The table counts bytes and complete words through the selected edge. The page uses the checked-in results of the [driver](../examples/keep_head.py).

In **last**, a single ring word feeds an 8-bit link. The first three accepted bytes are hex `82 00 10` at edges 31, 39 and 47. At 55, ready and reset coincide.

| Receiver contract | What happens at edge 55 | First word complete | Physical bytes | Joint clocks |
| --- | --- | ---: | ---: | ---: |
| Shared reset | Both ends discard the prefix and the reader retries | 151 | 19 | 277 |
| Reader-only reset | The live sink accepts byte 01 and the ring address becomes reusable | 55 | 16 | 181 |

Both protocols deliver the same four complete records to their intended receiver. Feeding the shared trace into an irreversible receiver gives `82 00 10 82` as the first four physical bytes. The monitor detects the missing held offer already at edge 55. The 96-clock difference includes the cost of a 64-clock retry and waiting for sink readiness.

## What survives

Use `--sink-bits 8 --keep-head --observe-data` at the end of the coupled command line. Widths 16 and 32 also work. Omitting `--keep-head` retains the shared protocol and its original output. Enabled captures include `"keep_head":true`.

1. At the start of a reader reset, only a **registered response for the oldest undelivered word** remains eligible. This includes an offered first byte that has never seen ready. Hold the response and its part index across any number of resets.
2. The sink continues handshaking on reset edges. A final accepted part commits exactly one word, even on reset. The next record can use the freed address immediately. New reads wait until reset is released.
3. Cancel outstanding reads and discard younger buffered replies. A reply arriving on the reset edge is stale. Its ID becomes reusable on the following edge. The ring retains every uncommitted word for recovery.
4. Resume issuing from the first unprotected sequence. A retained word still consumes one of two response credits until its final handshake.

In **stall**, the first offer remains stable through resets 25–28 and transfers at 31. In **return**, reset at 23 coincides with a reply. Both protocols retry and finish in 245 clocks. Moving that reset to 24 lets the reader protect the registered response.

The model reuses one existing 32-bit response slot with its ownership metadata and the existing 2, 1 or 0 part-index bits at widths 8, 16 or 32. No new payload buffer or ID is allocated. The reader must preserve the valid head, committed sequence and part index, selectively invalidate other slots and route the final handshake through reset. This assumes a synchronous local flush with live storage, a common clock and continued ready signalling. Power loss, asynchronous resets, clock crossings, implementation cost and timing closure are outside the model.

## Timing and counterexample

Each row compares 101 pairs of runs of the same four-job signed matrix chain with two physical read IDs. Joint time includes matrix publication, delivery and stale reply drain. The delta is reader-only time minus shared time. Replay counts inputs where shared reset discards at least one accepted byte.

| Set | Bits | Faster / tied / slower | Delta range (clocks) | Replay inputs | Total discarded bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Single | 8 | 65 / 36 / 0 | −96 to 0 | 49 | 97 |
| Single | 16 | 45 / 56 / 0 | −80 to 0 | 25 | 50 |
| Single | 32 | 20 / 81 / 0 | −72 to 0 | 0 | 0 |
| Burst | 8 | 87 / 0 / 14 | −117 to +36 | 101 | 108 |
| Burst | 16 | 87 / 0 / 14 | −108 to +42 | 101 | 208 |
| Burst | 32 | 3 / 98 / 0 | −81 to 0 | 0 | 0 |

- **Single** sweeps reset edges 12–112 with one ring word, no staging, initial and retry latencies of 12 and 64 clocks, and ready every eighth clock.
- **Burst** fixes resets at 68 and 134 and sweeps a third at 135–235. It uses two ring words, one staging word, latencies of 18 and 79 clocks and ready every third clock. This set was chosen around an observed loss. Its frequencies do not estimate field behaviour.

In the **burst** preset the final reset occurs at 148. With the live 8-bit sink, word 3 issues at 86. Its reply arrives at 104 behind word 2. Reset at 134 discards that younger response. A cancelled read keeps the last ID occupied through 214. Word 3 can retry at 215 and pays 79 clocks. Shared replay first issues word 3 at 239 and pays only 18 clocks. Both publish the matrix after 132 clocks. The live receiver finishes in **306** clocks versus **270** for shared replay. Protecting the output solves a correctness problem even when the remaining work takes longer.

## Verification

The [reference ledger](../verify/trace_reader.py) derives offers and retirement from request epochs, committed sequence and cumulative transfers. A second checker uses only expected bytes, ready pattern, width and wire samples. It sees no reset schedule or internal reader state. It checks stable offers, part indices, byte order, exact acceptance and final length. The coupled checker separately verifies the matrix, producer enables and addresses.

The [regressions](../tests/test_keep_head.py) exercise all 64 reset subsets over edges 50–55, mixed shapes, two buffered replies, consecutive resets, four recovery rules, corrupted offers and invalid configurations. A reset at 55 delays the next issue by one clock and changes the offer at 68 without changing any accepted bytes. The comparison uses synthetic software traces. There is no RTL or hardware result for this mode.
