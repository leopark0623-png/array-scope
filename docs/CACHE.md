# When the right answer hides a bad cache hit

[ArrayScope](../README.md) · [Interactive replay](../cache.html) · [Fault injection](../examples/cache_study.py) · [Independent checker](../verify/residency.py)

A bad tag is easy to see in a bus trace. A correct tag with stale data can leave the traffic, clock count and even the final matrix unchanged. This experiment compares the values **leaving each processing element** after every compute or hold edge.

## Reproduce the fault

Run these commands from the extracted project with the [build tools](../README.md#reproduce-the-experiment). The first command builds a second executable in a temporary directory during example verification. Only that executable substitutes stale data. The second command records a clean run.

```sh
make check
./build/arrayscope --resume 1 --trace 1 --inspect 1 --size 1 --cache 2 --bandwidth 1 --stage 2 --path 0,2,3,1 < examples/cache-0.txt > capture.json
```

Open [cache.html](../cache.html) locally. Select **First mismatch**, switch between zero and one, then step to clock 17. The snapshots come from both compiled C++ builds. The viewer requires no server.

The [zero](../examples/cache-0.txt) and [one](../examples/cache-1.txt) jobs multiply the same two synthetic rows, (−7, 4) and (9, −3), by columns (3, 2) and (x, 5). A single processing element visits output IDs 0, 2, 3, 1. Loading the second row evicts the first. At ID 3 the second row hits. The fault substitutes the evicted first byte **−7** for **9**. Both runs have the same accepted inputs and port history through clock 17.

| x | First wrong field at clock 16 | Clock 17 | Correct C[1,1] | Injected C[1,1] |
| ---: | --- | --- | ---: | ---: |
| 0 | East | Registers agree | −15 | −15 |
| 1 | East and sum | Sum still differs | −6 | −22 |

At zero even the accumulator agrees throughout. At one the output changes by (−7 − 9) × 1 = −16. Checking only the final product would pass the first faulty run. All indices and clocks start at zero.

## Where the bytes come from

In [resumable mode](MODEL.md#resumable-port) the [stream](../src/stream.hpp) checks the planned hits against a separate cache of signed byte vectors. A row panel and a column panel have distinct tags. Both hits move into the active pair before least-recently-used eviction, protecting a later B hit from an A miss. Staged prefixes move into the same pair. Only accepted reads extend missing panels. A is packed by row, B by reduction index then column.

The [mesh](../src/model.hpp) receives the two complete panels and the reduction length. It has no backing matrix argument on this path. The pair returns to the cache in A then B order. A reset drops the entire attempt, including resident data. The older non-resumable mode still models hits by reading the original inputs.

## Read a capture

Add `--inspect 1` to `--resume 1 --trace 1`. Each entry in `inspection` corresponds to one `mac` or `stall` in `trace`. Use `cycle` to join them. There are no inspection samples during memory-only clocks or reset.

| Field | Meaning |
| --- | --- |
| generation, tile | Reset count and execution position within the current job |
| origin, hits | Output row and column, then the two A/B hit flags in a separate pair |
| resident | Valid bytes in active and idle cache slots, excluding staging |
| cells | Full mesh in row-major order, each cell holding east-valid, east data, south-valid, south data and signed sum after the edge |

The cap is 200,000 cell samples across all attempts. Run the checker against the original operands, supplying the explicit tile order if used. A replacement job can be passed as a second pair in the jobs list.

```sh
python3 - <<'PY'
import json
from verify.residency import check
with open("capture.json") as fp:
    run = json.load(fp)
jobs = [([[-7,4],[9,-3]], [[3,0],[2,5]])]
print(check(run, jobs, [0,2,3,1]))
PY
```

The checker reconstructs LRU state with timestamps, then uses [geometric wavefront positions and prefix sums](EDGES.md) to predict each register. It counts bytes reused once per panel hit. It checks compute edges and cache metadata. Separate [port tests](../tests/test_stream.py) cover transfer timing and data.

## Two designs with 84 bytes

The [residency tests](../tests/test_residency.py) replay the [two worst-case scripts](STORAGE.md#six-tiles-with-the-same-84-byte-budget). Each matches 1,040 cell samples. Each needs 245 bytes of operand panels across six tiles, counting repeated use.

| Cache slots | Stage | Peak valid cache | Bytes reused | Bytes read | Clocks |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 0 B | 84 B | 133 | 112 | 162 |
| 2 | 28 B | 56 B | 119 | 126 | 131 |

The faster route reuses fewer bytes but overlaps more transfers. Both the order and the allocation change. These are logical payload counts and simulated clocks. The model assumes zero-time slot remapping and omits SRAM layout, banking, tags and wiring costs. The injected fault is a software experiment. No RTL or hardware measurements are implied.
