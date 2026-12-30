# Which swaps matter to a trace decoder?

[Open the swap inspector](../retry-swaps.html) · [Block replay experiment](RETRY_INTEGRITY.md) · [ArrayScope](../README.md)

The debugger compares two runs of the same signed 3 × 3 product. It reports the first grant whose registered response arrives earlier than the corresponding direct response. A zero label means that never happened. What if the recorder exchanges two complete events in one run?

## Start with a failure

Extract the ZIP and open `retry-swaps.html` locally. Choose **Backpressure failure**. Response READY alternates high and low, starting high at clock zero. At delay 27 and phase 60, response 4 arrives at clock 152 in the direct run and 150 in the registered run. The first three registered responses were later. The correct answer is **4**.

Exchange direct records 3 and 5. Slot 5 now retains the low six bits of clock 124 instead of 192. The resulting word matches a clean example at delay 27, phase 20, whose answer is **none**. The two-bit tags fitted with READY always high assign both slots symbol 0. Fitting against both catalogs separates them with symbols 0 and 1. The receiver rejects the word.

Choose **Unknown word**. The joint tags miss the change, but the word has no match, so the host cannot give an answer. Choose **Hidden swap** to exchange two unrecorded positions. The 60-bit payload remains intact. Unique IDs still detect the exchange. To try another pair, select two numbered tiles. Slider changes select a different synthetic input with the same swap.

## Coverage depends on the question

Each of 2,560 delay and phase settings runs under two READY masks. Each run pair has two possible damaged sides and 105 unordered pairs of distinct slots. The sweep covers 1,075,200 single swaps and 5,120 clean pairs. Every clean pair passed. The source emits a position tag with every record, and the receiver checks all 15 tags against its own index. A mismatch blocks lookup.

| Policy | Bits per event | Wrong answers returned | Payload changes missed | Swaps missed |
| --- | ---: | ---: | ---: | ---: |
| No tags | 0 | 5,517 | 595,783 | 1,075,200 |
| Original square-free | 2 | 1,818 | 191,502 | 317,440 |
| Fit with READY always high | 2 | 22 | 140,469 | 235,520 |
| Fit with both masks | 2 | 0 | 99,906 | 266,240 |
| Protect all five samples | 3 | 0 | 0 | 184,320 |
| Unique IDs | 4 | 0 | 0 | 0 |

A missed swap has equal tags. A missed payload change also alters at least one stored residue. A wrong answer additionally matches a known word with the wrong label. **Unknown** is a refusal to classify. It is distinct from **none**, a valid answer. The joint fit allows more swaps through than the always-ready fit while removing its 22 remaining wrong answers. The two-bit choice is suitable only when that narrower objective is acceptable.

The host stores 60 time bits plus two sticky error bits per guarded pair. Sending a 2-, 3- or 4-bit symbol on each of 30 observations costs 60, 90 or 120 internal tag bits respectively. These counts exclude the schedule, positions, comparators and host tables. The C++ harness buffers full frames to inject swaps. A receiver consumes one record at a time. There is no claim about synthesis, physical signal integrity or measured device performance.

## How the schedules are selected

For each known READY mask, the [Python search](../examples/retry_swaps.py) builds a lookup from clean samples at slots 1, 2, 5, 7 and 14 in each run. It refuses conflicting clean labels. It exchanges each pair of observations and adds an edge between their positions if the exchange can produce a wrong answer. Always high contributes 13 edges and alternating contributes 14. Their union has 24 edges. Adjacent positions in this graph must have different symbols.

The search tries increasing alphabet sizes, adding one symbol at a time. It forbids equal symbols on an edge and prunes any prefix ending in two identical adjacent nonempty blocks. This second constraint preserves the [replay guarantee](RETRY_INTEGRITY.md). Unused symbol names are interchangeable, so only the first unused name needs to be tried. The first solutions for the two graphs use four symbols, `010201202103132` and `010210120230212`.

For protection of sample values, connect each selected position to every other position. These 60 edges force five private symbols. Positions 8 through 13 are unselected and require at least three more symbols to avoid an adjacent repeat. With only two, the first four would have to alternate and would repeat a pair. The schedule `012342523262372` meets the eight-symbol bound. Any single swap touching a selected position now triggers rejection, regardless of workload. A swap of any two positions can only be guaranteed detectable by this tag comparison with 15 distinct symbols.

## Run the experiment

Use Make, C++17, Python 3.9+ and Node.js 18+ from the project root.

```sh
make retry-swaps-check
python3 -B examples/retry_swaps.py --case 10 27 60 D 3 5
python3 -B examples/retry_swaps.py --case 1 25 0 D 11 14
python3 -B examples/retry_swaps.py --case 10 64 63 R 3 6
```

Arguments are READY, delay, phase, damaged side (D or R), and two increasing one-based slot numbers. Use `python3 -B examples/retry_swaps.py --write` to regenerate the embedded observations after a full reference check. The script without arguments checks the saved data, C++ reports and schedule search without the slower independent calendar replay.

The [C++ source](../tests/retry_swaps.cpp) attaches tags in the acceptance callback before reordering. Separate [receivers](../tests/retry_integrity.hpp) consume the exchanged events. The five flags are packed together only for testing. Each policy is checked against all 616 disjoint block replay placements on a constant payload. The [clock reference](../examples/double_reset.py) reconstructs the response calendar, including cancellations at clocks 14 and 28. The full check compares grant identities, clocks and results before fault injection. Python then reconstructs each swapped payload independently. The [viewer test](../tests/retry_swaps.cjs) uses a mock DOM.

## Boundary of the result

These two lookup tables assume a known READY mask, common clock origin, the same [fixed workload](../tests/retry_pair.hpp) and one slow phase in a 64-entry latency table. The delay sweeps 25 through 64, with every other entry fixed at 24. The joint fit is exhaustive on its design set. It offers no statistical estimate for other traffic. A [regression](../tests/test_retry_swaps.py) demonstrates a separate limitation at READY `1110`. Delay 26 with phases 34 and 36 gives identical clean samples but labels 0 and 3. Even unique position IDs cannot recover the missing clock information. Combined edits, damaged tags, lost frame boundaries and physical transport timing remain outside this test.
