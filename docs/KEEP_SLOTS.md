# Can saving a reply slow down the reader?

The trace reader can have two reads in flight. If the second finishes first and a reader reset cancels the first, should the second result stay? Keeping it saves a read in both examples below. It also changes when the reader can launch the next request, which can hurt when resets come in bursts.

[Explore four captures](../trace-reader.html#keep-slots) · [Reader](../src/trace_port.hpp) · [Reference ledger](../verify/trace_reader.py) · [Event checks](../verify/keep_slots.py)

![Word 3 stays buffered through two cancellations of word 2. The receiver finishes 54 clocks earlier.](../examples/keep_slots.svg)

## Reproduce

From the project directory with Make, C++17, Python 3.10+ and Node.js 18+ run

```sh
make keep-slots-check
python3 -B examples/keep_slots.py --case gap
python3 -B examples/keep_slots.py --case loss
```

Extract the [ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), open `trace-reader.html` locally and select **Reply retention**. Choose a capture and step through the events. The table shows state after the selected clock edge. The two other command-line presets are `both` and `collision`. The [driver](../examples/keep_slots.py) runs the C++ model twice per input and checks the saved data. The page works offline.

## What changes

Both modes use the [live receiver](KEEP_HEAD.md). It accepts a word in order, most significant byte last. A reset never retracts an offered beat. It cancels outstanding reads, including a reply on that edge. Each cancelled request occupies its physical ID until its response returns. The ID is available on the following edge. Only the last accepted beat frees the ring address.

- **Head only** keeps the registered word due next. It discards any completed younger word.
- **Both slots** adds `--keep-slots` after `--sink-bits 8 --keep-head` before `--observe-data` in the coupled command. It keeps every previously registered reply. The default command and earlier options retain their behaviour.

The reader reserves one of two credits per active or stored word. A credit count alone used to locate the next read. With one credit occupied the stored word could now be **3** while **2** is missing. The C++ reader checks both sequence tags in that case and retries 2. Recovery rules may defer speculative reads but must allow this repair. There is no extra response word. The design needs reset control for the second slot and tag comparison on the issue path. The study does not estimate their gate count or timing.

## Two ways to save one read

The synthetic four-job signed matrix workload uses two ring words, one staging word, two response slots and a receiver that accepts all 16 bytes exactly once. Each column compares identical input and reset schedules. Edges and sequence numbers start at zero. Finish counts all clocks through matrix publication, receiver delivery and the return of cancelled reads.

| Measurement | Gap, head only | Gap, both | Loss, head only | Loss, both |
| --- | ---: | ---: | ---: | ---: |
| Matrix publication | 132 | 132 | 132 | 132 |
| Read requests | 8 | 7 | 11 | 10 |
| Finish | 306 | 252 | 392 | 406 |

**Gap.** Two IDs, eager recovery, 8-bit transfers every third clock, first latency 18 and retry latency 79. Reset at 68 forces a retry of word 2. Word 3 arrives at 104. It survives resets at 134 and 148 only in the second mode. Word 2 retries at 135 and 149 and finishes at 239. The first reader has to request word 3 again at 215. The second already has it and finishes at 251 instead of 305. This removes 54 of 306 clocks (17.6%) from the complete run. Matrix computation takes the same time.

**Loss.** Three IDs, [cooldown recovery](COOLDOWN.md), 32-bit transfers every fourteenth clock, first latency 12 and retry latency 103. Reset edges are 57, 104, 163, 179, 196 and 215. Saving word 2 lets the second reader retry word 1 at 180. Reset at 196 cancels that read but its ID remains busy through 283. At 215 all three IDs are tied up. The first reader frees an ID on 215 and retries at 216. The second waits until 268. It finishes 14 clocks later despite the saved read.

In **collision**, reset and the reply for word 3 coincide at 104. Both readers reject it. Move that reset to 105 and retention cuts the finish from 240 to 210. In **both**, the reader holds two words during backpressure. The final byte of word 1 is accepted on reset at 79 and word 2 can be offered at 80.

## Paired sweeps

Each row compares finish with both slots against head only. Negative differences mean fewer clocks with retention.

| Synthetic schedule | Faster | Tied | Slower | Difference in clocks |
| --- | ---: | ---: | ---: | ---: |
| Gap, third reset 135–235 at 8, 16 and 32 bits | 302 | 1 | 0 | −93 to 0 |
| Loss, last reset 197–268 | 52 | 13 | 7 | −28 to +14 |
| Seed 154, mixed timings and policies | 112 | 399 | 1 | −288 to +14 |

These 887 pairs deliberately include neighbourhoods of known failures. The counts describe this experiment only. The [tests](../tests/test_keep_slots.py) also use mixed descriptor shapes, all four recovery rules, 2–4 IDs, ring wrap, 1 and 256 clock delays, invalid modes and eight corrupted traces. The independent Python ledger finds the first unclaimed sequence by set membership. An event monitor checks the two-credit window, ownership, ring reuse and progress. The [byte checker](../verify/trace_link.py) sees no internal resets.

The [C++ prefix test](../tests/slot_prefix.cpp) drives the reader directly with six different words to expose swaps hidden by equal data. It enumerates all 65,536 eight-edge reset and ready patterns for each of 12 ID and recovery configurations. Of 786,432 runs, 65,344 reach a reset with only the younger word stored and no live read. All drain in order with a 128-clock allowance after the prefix. This bounded check uses whole-word transfers, first latency 1, retry latency 5 and a continuously ready suffix without reset. Wider timing coverage comes from simulation. Neither the bounded check nor the sweeps prove correctness for arbitrary schedules. All results are from software. RTL simulation, synthesis and measurements remain open for this mode.
