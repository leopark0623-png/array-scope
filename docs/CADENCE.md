# When a correct dot product runs on the wrong clock

[Open the offline replay](../cadence.html) · [Arithmetic recorder](FLIGHT.md) · [Guard comparison](SUM_GUARD.md) · [ArrayScope](../README.md)

The mesh and its arithmetic reference both listen to the controller's advance signal. If the controller moves a hold by one clock, both sides still multiply the right operands. Comparing their running sums, even with a second arithmetic guard, can leave that error invisible.

## Reproduce the seven-clock case

From the project directory with C++17, Python 3, Make and Node installed, run the following commands.

```sh
make build/flight
printf '1 3 1 1 2 3 4 5 6\n' | build/flight --resume 1 --trace 1 --size 1 --stalls 1 --sum-guard 13 --check-advance 1
python3 -B examples/cadence.py
node tests/cadence.cjs
make cadence-check
```

The unmodified run gives `c = [[32]]`, `flight.trigger = -1` and `advance_watch = {"matched":7,"first":null}`. The Python experiment compiles temporary C++ controllers and checks all 16 traces embedded in the replay. Download and open the HTML locally. Try the early hold and then enable reset at clock 4.

| Zero-based clock | Expected | Early hold | Why it matters |
|---|---|---|---|
| 0, 1 | Read A, B | Read A, B | Each input fits one beat |
| 2 | Advance | Advance | Both first products give 4 |
| 3 | Advance | Hold | Expected running sum 14, observed 4 |
| 4 | Hold | Advance | Both sums return to 14 |
| 5 | Advance | Advance | Both sums reach 32 |
| 6 | Write C | Write C | The output and duration agree |

The first discrepancy is `{"cycle":3,"field":"action","expected":2,"actual":1}`. Reset at clock 4 discards the partial dot product and keeps the earlier witness. With a late or omitted hold, that reset takes priority over the first possible mismatch. The next one occurs at clock 9.

## What makes the timing check independent?

[AdvanceWatch](../src/advance_watch.hpp) consumes the job dimensions, bandwidth, absolute ready masks and reset clock. It checks the panel, offset, beat length and acceptance, accumulating bytes only on handshakes. Starting one clock after the last B byte, a tile of height H and width W needs K + H + W − 2 advances. With stalls enabled, five advances occupy six slots with slot 2 reserved for a hold. The final group ends on the last advance. The monitor uses elapsed slots, without reading the controller step, phase or mesh values. The next clock must start the C write.

An observation encodes idle (0), hold (1), advance (2) or duplicate (3). The first discrepancy freezes the matched prefix. A missing tail reports `complete` at the next expected clock. This bounded state lets a caller identify the first failure without storing the full reference timeline. The flight command still emits a full trace for diagnosis.

The [Python reference](../verify/cadence.py) constructs a separate schedule from the original matrices and policy, inserting holds by product wave index. It checks ordered sample tags, accepted and blocked payloads including little-endian C bytes, and the first timing difference. After divergence it stops comparing bus payloads. The [experiment](../examples/cadence.py) also requires every final output to equal direct matrix multiplication.

## Results from synthetic jobs

| Controller | Runs | Arithmetic alarms | Timing alarms |
|---|---:|---:|---:|
| Unchanged control | 96 | 0 | 0 |
| Hold one clock early | 96 | 0 | 96 |
| Hold one clock late | 96 | 0 | 96 |
| Hold removed | 96 | 0 | 96 |

Each row spans four (M, K, N) tuples (1,3,1), (1,4,1), (3,5,2), (4,8,4), three bus settings (1 or 3 bytes with read/write masks 001/01, or 8 bytes always ready), four reset settings (none or 1, 2, 3 clocks after the initial wave starts), and guards 13 and 263. Both guards see the same workloads. A late final hold moves to the retirement boundary when necessary. These counts describe selected controller mutations, with no inference about field failure rates.

[Reset tests](../tests/test_cadence.py) also sweep clocks 0 through 59 on three shapes and three bus widths. All 540 clean traces match an existing bus oracle. Flipping or deleting the last enable contradicts the clean verdict in 1,080 altered records. [Direct C++ tests](../tests/advance_watch.cpp) probe malformed clocks, offers, missing and duplicate observations and incomplete output.

## Boundaries

For mode 1 use one cold tile, one shared bus, ordinary ready masks and at most one absolute reset. Overlap, banking, scripted service, replacement and multi-tile reuse are outside mode 1. [Mode 2](CACHE_BOUNDARY.md) adds multi-tile reuse on the same simple bus. The C++ check trusts the supplied configuration and the observation point. It checks transfer metadata and timing, leaving payload contents to separate checks. A fault downstream of the tap can escape. The experiment uses a software model and does not establish RTL equivalence or measured hardware performance.
