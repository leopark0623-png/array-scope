# How much does recording a trace slow down a matrix job?

[Compare the layouts offline](../trace-reader.html#coupled) · [C++ capture path](../src/coupled.hpp) · [Python timing check](../verify/coupled.py) · [Workload and sweep](../examples/coupled.py)

A finite [ring replay](RING.md) can queue writes outside the ring. That hides the cost of stopping the producer. Here a full path stops the live split-K model at the instruction that installs a descriptor. The reader keeps running. At most one extra packed word can wait between the producer and the ring.

![At a 12-clock first read, one ring word plus a register takes 121 clocks. Two ring words take 92.](../examples/coupled.svg)

## Reproduce

From the project root with Make, C++17, Python 3.10+ and Node.js, run

```sh
make coupled-check ring-check trace-reader-check
python3 -B - <<'PY'
from examples.coupled import workload, measure, Capture, metrics
source = workload()
for words, stage in [(1,0), (1,1), (2,0)]:
    job = measure(*source, Capture(words,stage,12), binary='build/coupled')
    print(words, stage, metrics(job), job['c'])
PY
```

Open `trace-reader.html` from the extracted ZIP and follow **Matrix backpressure**. The viewer selects from 300 checked settings. Each triple gives clocks through matrix publication, delivery of the last installation marker and joint completion. Joint completion waits for publication, trace delivery and all late returns. A marker can arrive before the matrix result because it describes installation.

## Where the second word goes

The workload installs eight descriptors. Seven local resets interrupt the first seven jobs immediately after installation. The last job multiplies 3×7 by 7×2 signed matrices in passes of depth 3, 3 and 1. The six outputs in row order are **29, 71, 111, −81, −45, −12**. The baseline consumes 92 enabled clocks including setup, interruptions and final publication.

With an always-ready sink, first latency 12 and no reader reset, one ring word gives **134** clocks to publication. Adding a waiting register gives **121**. Using both words as ring addresses gives **92**. The register can hold the next installation, but the reader cannot issue a read to it. Two addressable words let both tags work.

| Ring words | Waiting words | Publication clocks summed over 300 settings | Runs without producer holds | Runs with a tail after publication |
|---:|---:|---:|---:|---:|
| 1 | 0 | 47,995 | 25 | 0 |
| 1 | 1 | 43,197 | 34 | 102 |
| 2 | 0 | 33,710 | 69 | 6 |
| 2 | 1 | 31,699 | 123 | 27 |
| 3 | 0 | 31,699 | 123 | 27 |
| 8 | 0 | 27,600 | 300 | 118 |

For the same 64 bits of source data storage, two ring addresses published earlier in 243 settings and tied in 57. The reduction in summed publication clocks was 21.96%. With three words, both placements produced identical timing triples on this grid. Every layout also uses two response slots, two tags, valid bits and control logic. Equal data capacity does not establish equal hardware cost.

First latency varies over 4, 8, 12, 17 and 23 clocks. Retry latency is 1 or 24. Sink readiness repeats all grants, four grants then three holds, or sixteen grants then twelve holds. Reader reset occurs at none, 6, 12, 18, 27, 35, 48, both 52 and 53, 60 or 90. All six layouts run under each setting. Of 1,800 runs, 280 still had reader work after matrix publication.

## When a register hurts

Choose **When a register hurts**. Keep one ring word, set first latency to 4 and retry latency to 24, allow 16 grants then 12 holds and reset the reader at clock 35. Job numbers start at one and clock indices start at zero.

| Event for job 4 | Direct | With register |
|---|---:|---:|
| Ring write | 35 | 33 |
| First issue | 36 | 33 |
| Cancelled return | — | 37 |
| Retry issue | — | 36 |
| Usable return | 40 | 60 |
| Final matrix publication in elapsed clocks | 108 | 113 |

Earlier issue exposes the staged read to reset. Direct capture writes on the reset edge, when the reader cannot launch. Both issue at 36, but only the staged path pays retry latency. This is the one setting in the 300 where adding a register to a one-word ring delays publication.

## Clock contract and checks

- The producer advances in local clocks. Its reset schedule, operands, memory timers and readiness masks pause together on a blocked installation. Reader resets, returns and sink grants use elapsed clocks. Reader reset preserves both the waiting register and delivered prefix.
- A vacant register permits bypass to the ring. An occupied register has priority and can be replaced on the same edge it drains. While blocked, the descriptor remains offered without installing twice. The C++ [reader](../src/trace_port.hpp) uses the commit policy and reserves space before issue.
- The independent check starts with the ordinary split-K run validated against Python dot products and the descriptor plan. For waiting capacity s, installation i must wait until append i−s if it exists. Its earliest offer is the local installation time plus all previous holds. The checker reconstructs every offered and held word, then checks that each claimed append is the first legal write using the reader epoch ledger. It compares 220,640 elapsed edges, all enabled events, delivered words and the final matrix.
- The [directed tests](../tests/test_coupled.py) cover simultaneous drain and replacement, consecutive resets, identical descriptors, signed extremes, invalid settings, missing rows and edits to each of 22 columns.

The dedicated `build/coupled` executable uses the [split-K input](../src/split_k.cpp) with tagged descriptors and `--observe-data`. Prefix stdin with ring words (1–256), waiting words (0 or 1), first and retry latencies (1–256), a repeating 1–32 bit ready mask with at least one grant, and comma-separated reader reset clocks or −1. Each planned job must install exactly once. The capture rejects skipped jobs and runs over 100,000 elapsed clocks. In JSON, `cycles` and `commit` retain their local meaning. `publication_clocks` counts elapsed clocks. Each `coupled` row extends the [18 reader fields](RING.md#interface-and-limits) with the pre-edge local clock, advance flag, offered installation word and post-edge waiting word. Zero indicates no word.

This synthetic experiment uses a dedicated trace memory port and a fully pausable producer domain. The optional [independent spill response lane](SPILL_ARRIVALS.md) lets outstanding partial-sum replies arrive during a hold. It does not model contention with operand traffic, asynchronous reset crossings or physical clock gating. The simulation stores diagnostic rows outside the modeled data path. Timing and area on hardware remain unverified.
