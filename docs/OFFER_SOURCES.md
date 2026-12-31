# A cancelled beat can return before the sink sees a write

A matrix accelerator can present output bytes for several clocks before the receiver is ready. What happens if reset interrupts that wait and the next job needs the same tile? A stale selection can acquire a perfectly current tag at the receiver. The producer needs a separate observation point.

Open [Byte replay](../byte-replay.html#producer) locally and scroll to **Before the bank**. Leave the retry inputs identical, then switch to changed inputs. Compare reuse during the stall with reuse only at acceptance. The first experiment above this panel injects a different fault [inside the sink](BYTE_REPLAY.md#source-tracking).

## Reproduce

From the project directory with a C++17 compiler, Make, Python 3 and Node.js, run

```sh
make offer-check
make byte-replay-check
```

The first target checks normal operation and malformed records, builds a temporary copy of the producer with a selector fault, compares every trial with the independent Python schedule and checks the embedded data and controls. The second reruns the sink experiment. To inspect the three fault modes and six example traces as JSON, run `python3 -B tests/offer_fault.py --json` after building. No fault switch is present in the normal executable.

## Follow the same two bytes

The [synthetic job](../examples/replace_pins.py) uses parallel channels, two bytes per beat, a 16-byte staging area and a repeating write-ready pattern of 010. Reset takes priority over a handshake. Clock numbers start at zero.

| Clock | Event | Expected producer | Fault active only at acceptance | Sink |
|---:|---|---|---|---|
| 48 | First C beat blocked | G0 at 48 | G0 at 48 | Empty |
| 49 | Reset on a ready edge | Cancel | Cancel | Zero bytes discarded |
| 96 | Retry blocked | G1 at 96 | G1 at 96 | Empty |
| 97 | Retry accepted | G1 at 96 | **G0 at 48** | G1 at 97 in both runs |

With identical inputs, both jobs send `04 00`. Even the entire existing trace and final matrix agree. With the changed operand, the correct signed word is −124 (`84 ff ff ff` in wire order). Substituting just the first two bytes produces `04 00 ff ff`, or −65,532. If substitution stops before acceptance, the final word is correct even though the held data changed.

## Observation contract

In the replacement pin build, [the producer](../src/stream.hpp) pairs bytes with their origin when packing a beat. Each valid C clock appends `[clock, source_generation, first_offer_clock, source_tile, tile_byte_offset]` to `offers`. This includes the acceptance edge. A blocked beat keeps its first clock. A new beat starts a new clock even after a back-to-back acceptance. Reset unwinds the pending offer before sampling. Other channels and reset edges have no entries. The separate `store_sources` array dates each byte at sink acceptance. Its clock can legitimately differ from the producer clock.

[The checker](../tests/pin_reference.py) builds the expected beats from matrices, job geometry, absolute ready masks and reset. It keeps the predicted origin until acceptance or cancellation. It checks the producer tag before checking data on the same edge. The [mutation test](../tests/offer_fault.py) independently identifies a target from the last blocked transfer before reset, predicts each affected clock and checks that the first diagnostic identifies that clock. It also reruns the checker without producer tags. When data match it requires every other JSON field to agree.

## Results

For each injection, 516 trials cover reset clocks 0 through 128, two arbitration policies and two input choices. Another 54 target multi-clock stalls and tile tails with widths 1, 3, 7 and 64. Each of the 570 clean traces serves as the reference for three variants.

| Reuse the cancelled beat | Trials | Wrong origin | Wrong bus bytes | Wrong final matrix |
|---|---:|---:|---:|---:|
| Throughout the matching beat | 570 | 182 | 8 | 8 |
| Only while blocked | 570 | 180 | 8 | 0 |
| Only on acceptance after a stall | 570 | 180 | 8 | 8 |
| Total | 1,710 | 542 | 24 | 16 |

All 542 activated injections were detected on their first affected clock. The remaining 1,168 trials had no matching cancelled beat or no applicable stall. No clean trace raised an alarm. These counts describe a directed synthetic workload. Many retries intentionally repeat inputs or change only one element. The ratios do not estimate field coverage.

The tags cost trace storage proportional to valid C clocks and an extra beat copy in this probe. They are simulation metadata. A bad accumulator selected before tagging, or a data-only error that leaves the tag intact, requires another check. The model makes no RTL, physical timing or device measurement claim.
