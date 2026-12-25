# When a wider partial sum should wait

[ArrayScope](../README.md) · [Open the comparison](../return-lane.html#wide) · [Project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip)

A five-word output spills as two eight-byte pairs and a four-byte tail. One spare slot holds a clean copy. If a full pair arrives while the tail occupies the slot, which one should stay?

**The same replacement at clock 63 saves eight clocks in one trace and costs twelve in another.** A one-bit read guard separates those cases. It also misses useful swaps on larger products.

![A blocked read makes the tail worth keeping](../examples/wide.svg)

## Replay the decision

Extract the ZIP, open `return-lane.html` and go to **Should a full pair evict the last word?** Compare **Swap at 63** with **Hold at 63**. Select merge 3, then step to merges 4 and 5. Each column aligns a logical use. The numbers under the source letters give the actual request clocks. Write IDs belong to their own run and may diverge after the first local hit.

Both presets multiply a signed INT8 row of length six by a 6 × 5 matrix in three passes of depth two. Each returns `[12, -152, -37, 16, -148]`. With [logical delays](TAIL_ORDER.md), each potential request keeps its own delay when a read hits locally.

| Preset | unused | wide | guarded |
|---|---:|---:|---:|
| Swap at 63 | 16 B / 94 clocks | 4 B / 86 | 4 B / 86 |
| Hold at 63 | 20 B / 102 clocks | 24 B / 114 | 20 B / 102 |

- **Swap.** Use the [unequal delays](TAIL_ORDER.md#reproduce) and ready mask `00011`. Write 3 arrives during a store hazard. It replaces tail write 2. Reloading the tail at 66 costs four bytes. The saved pair hits at 77 and the next pair can still forward at 80. Two eight-byte reloads disappear.
- **Hold.** Use delay 6 and ready mask `0001`. A read issued at 56 is waiting for its return at 67. Saving write 3 at 63 evicts the tail just before use at 70. Write 3 then occupies the slot until 88, blocking write 5 at 75. Holding the tail lets the merge consume it at 70 and capture write 5 for reuse at 90.

## Hardware assumptions

The [C++ posted controller](../src/posted.hpp) adds two options to [the posted interface](POSTED.md). Both inherit `unused` forwarding, invalidation and capacity rules. Equal widths keep the older copy. A full queue always takes priority over retention.

- `--posted wide` replaces a saved one-word group with an eligible two-word group. It reuses the valid lane count already attached to each pending store. A compact implementation needs the saved width, at most one extra bit if that information is discarded on retirement.
- `--posted guarded` suppresses this replacement only while an active reload is pending. It still fills an empty slot. The model tracks one additional busy bit because loads block the merge stage. Reset clears it. A stale reply cannot clear a newer wait. A read issued on the replacement edge begins blocking on the following edge.

The 140-byte data budget covers 12 operand bytes, six panel slots and ten posted slots of eight bytes each. A saved result uses a free posted slot. Both new rules retain the [forwarded flags](CLEAN_PAIR.md) and require no new payload storage. Bit counts describe state, excluding mode selection, combinational logic, external memory and routing. There are no hardware area, frequency or power measurements.

## Reproduce and check

Use a C++17 compiler, Make, Python 3 and Node.js from the project root. No external data is needed.

```sh
make wide-check
make wide-sweep
```

The quick target checks six paired presets, tests the controls and recomputes the totals from the four CSVs. The sweep regenerates all rows in memory and checks the files for drift. It also runs two mixed-shape stress tests with resets, delayed descriptors and overlapping or drained replacement. The [Python reference](../verify/posted.py) searches live read requests in a response calendar. The [trace auditor](../verify/clean_pair.py) checks the blocking read ID against observed grants and returns, then reconstructs saved writers from their issue widths. [Boundary tests](../tests/test_wide.py) include zero-valued pairs, a one-slot queue, same-edge issue and cancellation.

## A false speedup after reset

The quick check also compiles a [temporary variant](../examples/wide_mutation.py) that omits the read-wait reset. A reset at clock 65 interrupts a blocking read on a 1 × 5 by 5 × 5 product. The stale busy bit prevents write 7 from replacing write 8 at clock 129. At 141 the faulty version reloads words 2 and 3 instead of taking a local hit.

Both versions produce `[4, -140, -36, 6, -138]`. The faulty version finishes in 197 clocks and the correct one takes 207. The reference trace and the independent writer audit both reject the faster run at 141. Output-only tests would miss the policy violation. The variant is discarded after the test.

## How often does the guard help?

Each cell below sums **reload bytes / modeled clocks** across the indicated cases. The last column counts guarded runs faster than, tied with and slower than `unused`. The linked CSVs also contain the original `retain` and `first` policies.

| Schedule | unused | wide | guarded | Faster / tied / slower |
|---|---:|---:|---:|---:|
| [Grid, logical](../examples/wide-grid-logical.csv) | 11,688 / 94,011 | 11,680 / 94,007 | 11,664 / 93,938 | 6 / 1,191 / 3 |
| [Grid, serial](../examples/wide-grid-serial.csv) | 12,232 / 94,807 | 12,220 / 94,892 | 12,192 / 94,787 | 4 / 1,195 / 1 |
| [Mixed, logical](../examples/wide-mixed-logical.csv) | 15,928 / 74,722 | 15,388 / 74,811 | 15,432 / 74,479 | 39 / 417 / 40 |
| [Mixed, serial](../examples/wide-mixed-serial.csv) | 15,864 / 74,579 | 15,424 / 74,748 | 15,504 / 74,631 | 47 / 406 / 43 |

The [generator](../examples/wide.py) repeats the original 1,200-setting alternating-delay grid in each timing mode. The guard was designed after examining that grid. A separate 496-case set per mode combines all 31 nonempty five-clock masks, output widths 3, 5, 7 and 9, and inner dimensions 5, 6, 8 and 10. Seven delays per case come from a seeded generator (130) over 1–24 clocks. Its operand storage scales with output width, so total data capacity is 128 + 2 × (1 + width) bytes. All policies within a row share the same capacity and inputs. Preserve leading zeroes in the ready masks.

**Keep the guard optional.** On mixed logical timings it saves 243 aggregate clocks against `unused` even though losses outnumber wins. On mixed serial timings it costs 52 aggregate clocks despite fewer reload bytes. In the **Serial loss** preset it takes 295 clocks versus 230 for `wide`. In **Serial win** it takes 267 versus 334. These examples were selected from the sweep to expose both extremes. Neither the masks nor the synthetic delay distribution establish expected device performance.
