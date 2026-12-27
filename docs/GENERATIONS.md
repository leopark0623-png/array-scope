# Can a cancelled matrix pass a numerical check?

A replacement can reuse every coordinate of the previous job. If a stale
word has the correct value, comparing the final matrices cannot tell which
job supplied it. This experiment adds a source check to the signed INT8
[output replay](CELL_TRACE.md). It uses synthetic inputs and software clocks.

![The correct 29 comes from a cancelled job](../examples/generations.svg)

## Try the boundary

Extract the project ZIP and open [the replacement view](../trace-reader.html#generations).
The default case injects a staging fault. At full rate, Job 0 stages C[0,0]
at clock 37 and finishes all six words by 41. At 47 the publication port
is finally ready. Cancellation takes priority. Job 1 installs at 53,
stages its own 29 at 85 and publishes at 95. The faulty build returns the
29 saved at 37 instead. The outer circle marks the selected source.

- Move the slider from 37 to 38. Cancelling on the write edge prevents
  the write. One edge later, the temporary fault has a word to reuse.
- Select **Opposite**. The old value becomes −29 and the numerical check
  also fails. **Normal** always selects Job 1.
- Choose **Mid-panel**. At edge 25 the cancelled job has completed 32
  products at full rate or 14 when paced. Neither run has staged a word.
- Choose **Lose last byte** to remove a transfer from the saved observation.
  The independent descriptor verdict changes. The matrix and its source stay fixed.

## Reproduce

Use Python 3.10+, a C++17 compiler, Make and Node.js 18+ from the project root.

```sh
make generation-check
python3 -B examples/generations.py --cut 47
python3 -B examples/generations.py --cut 84 --paced --different
```

The single-cut command runs both builds. The JSON shows the injected
word and owner alongside the clean expected value, stage times and last
accepted descriptor byte. The two build variants agree on every upstream
event. To refresh the offline data and default plot after a design change,
run `python3 -B examples/generations.py --write` and
`node tests/generations.cjs --write`, then rerun the check.

## Inputs and results

Job 1 computes AB with the deterministic 3 × 7 and 7 × 2 matrices in
[the payload generator](../examples/payload.py). Job 0 uses either
(−A)(−B) or (−A)B. Panel widths are 3, 3 and 1. Both jobs use the
same coordinates and descriptor shape. A one-word capture ring waits
until clock 24 to start reading under competing traffic. Publication is
ready every eighth local edge, starting at 7. Pacing admits one mesh step
in four and one stage write in three. Each sweep starts just after install
and ends on the first successful publication edge of the uninterrupted job.

| Rate | Replacement edges | Cuts per operand pair | First accepted write | Cuts exposing reuse |
| --- | --- | ---: | ---: | --- |
| Full | 6–47 | 42 | 37 | 38–47 (10) |
| Paced | 6–95 | 90 | 83 | 84–95 (12) |

The clean probe agrees with the ordinary model in all **264** runs.
Of the 264 corresponding fault injections, 220 cancel before the first
word can be saved. The remaining 44 return an old word.

| Old C[0,0] | Stale returns | Detected by final values | Detected by source |
| --- | ---: | ---: | ---: |
| +29 | 22 | 0 | 22 |
| −29 | 22 | 22 | 22 |

These counts describe this particular injected fault and schedule. They
do not estimate an error rate. The first job runs without clock gating
before cancellation, so its local and physical edges coincide. A blocked
second install can separate those clocks. The chart uses physical time.

## What is checked

The [C++ probe](../src/split_k.cpp) carries generation, local write edge
and cell with each value from the accepted stage write through publication.
Only the probe build stores these fields. A temporary [mutation](../examples/generations.py)
keeps the earliest staged word for cell zero across a restart. All other
cells take the fresh word. Each invocation starts a new process.

The [checker](../verify/generations.py) takes a Python event calendar
and the original operands. For each accepted mesh step it subtracts row
and column delay to find the inner index, reconstructs signed prefix dots,
and checks the observed operands, panel sums, merge lanes and stage writes.
It checks incomplete wavefronts as well as the surviving job. Cancellation
clears the set of eligible sources but retains prior writes as evidence.
A reference to a write that never fired is an invalid trace. A real write
from another generation or coordinate is a routing mismatch, even if the
number agrees. The byte reference separately predicts the capture stream.

The probe checks ownership from staging onward. It cannot prove the origin
of equal-valued operands upstream or catch forged metadata that agrees with
the expected source. The sweep covers two installed jobs, serial loads and
resident partial sums. Directed tests also cover three installations,
different shapes, odd tails and signed extremes. Spilled sums, interrupted
descriptor fetches and general hardware timing remain outside this check.
No RTL simulation, synthesis or physical measurement is implied.
