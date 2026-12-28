# Catching a one-clock error before it disappears

[Interactive capture](../flight.html) · [C++ observer](../src/flight.hpp) · [Checker](../verify/flight.py) · [Experiment](../examples/flight.py) · [Tests](../tests/test_flight.py)

The synthetic workload computes three jobs on a 2 × 2 array with a retained output, an interrupted update and a retry. The controller experiences blocked reads and writes. At the first advance of retry tile 2, PE (0,0) should hold 6059. Change its sum to 6060 and subtract one on the next advance. The final matrix and controller trace still match the clean run. A comparison at retirement misses the error.

## Run it

From the extracted project root, use a C++17 compiler, Make, Python 3 and Node.js.

```sh
make -j3 build/arrayscope build/flight build/probe
python3 -B -m unittest discover -s tests -p test_flight.py
python3 -B examples/flight.py --page build/flight-demo.html
node tests/flight.cjs build/flight-demo.html
```

Choose an unused output path. The exporter verifies the committed data, then writes a standalone page. You can also open [flight.html](../flight.html) with its adjacent examples directory intact. Choose +1 and step back from 368 to 331. Switch to +257 and compare the separate full audit with the recorded word. Run `make flight-check` for the upstream replay studies as well.

For a clean one-cell example, the sum is −16256 and the low field is 192.

```sh
printf '1 1 1 -128 127\n' | build/flight --resume 1 --trace 1 --size 1
```

## Which clocks count?

The dedicated build enables the observer in [Stream](../src/stream.hpp). It needs the clock map from `--resume 1 --trace 1`. It can run without `--inspect` or the boundary tap. The regular executable keeps its existing output.

- The flight object contains a samples array. Each row holds the absolute controller clock, generation, tile number, advance flag and unsigned [36-bit word](COMPACT.md), in that order. Clock numbering starts at zero.
- The observer samples after each mesh advance and during each hold. It emits 52 records including 10 holds in 485 controller clocks. The [isolated replay](../verify/pins.py) adds 13 local clears. Those clears have no controller timestamps. Reset at 282 has no mesh record either.
- At advance number `s` starting at zero, the reference adds the original input product at inner index `s − row − column` when in range. It folds the product directly into four weighted sums modulo 257. It ignores padding, holds the reference on stalls and restarts at every generation or tile transition. This reference shares the simulated advance signal and geometry. A separate schedule check is essential.
- On the first difference, the recorder freezes up to two preceding observations, the current one and up to two following observations. History crosses tile and reset gaps. The generation and tile tags identify the correct context. Later differences remain in the compact stream without replacing the first window. A clean run exports an empty window and trigger −1.
- Each saved frame carries its clock and all row-major PE inspection fields. These are east valid, signed east byte, south valid, signed south byte and signed 32-bit accumulator. The frame excludes internal simulator bookkeeping and bus state.

## What was measured?

| Change at clock 368 | Full audit sum | Detected clock | Saved observations | Calculated bits |
|---|---:|---:|---|---:|
| Control | 6059 | None | None | 1,872 |
| +1 | 6060 | 368 | 330, 331, 368, 369, 370 | 2,872 |
| +257 | 6316 | None | None | 1,872 |

Clock 331 is the last advance of the preceding tile. There are 36 intervening controller clocks without a mesh sample. Clock 370 is a hold. The word at 368 changes from 148 to 149 with +1. Adding 257 leaves all four fields unchanged. The demo gets the hidden sum from an additional full audit, which the compact trace cannot recover.

A full frame costs 4 × (2 × 9 + 32) = 200 payload bits. Continuous inspection would export 52 × 200 = 10,400 bits. Keeping 52 words and five full frames costs 52 × 36 + 5 × 200 = 2,872 bits, **72.4% less**. For a very short run the window can cost more than continuous inspection. Five saved frames require at least seven observations to break even at this array size.

These are ideal packed payloads. They exclude clock and tile tags, the bus trace, framing, reference computation and storage overhead. The simulator keeps a growing vector of compact samples and a bounded queue of PE copies. JSON size, host memory use, circuit area and timing differ from the payload estimate. There are no hardware measurements or RTL results here.

## Checks and limits

The experiment compiles temporary source copies. One injection changes a live accumulator for one advance. A separate sweep changes only the observation copy at each of the 52 possible sample times, including held and first or last samples. A second event at 442 checks that the first window survives. The [independent calendar](../verify/retention.py), [Python prefix sums](../verify/edges.py) and [C++ probe](../src/probe.cpp) check the baseline. Full inspection on the injected copy checks every saved field. Tests also vary 61 reset positions, array sides 1 through 16 and five bandwidths with tagged responses and 32 resets per run.

A trigger means the accumulated signatures diverged. It does not identify a particular cause. Link-only faults, errors between observations and cancelling changes can escape. The checker requires a matching baseline schedule. It can check window values against full inspection when supplied. The words alone cannot authenticate the link fields or distinguish two sums separated by 257.
