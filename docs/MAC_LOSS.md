# When a moving mesh loses one product

[Interactive fault lab](../mac-loss.html) · [C++ sampler](../src/mac_events.hpp) · [Python decoder](../verify/mac_events.py) · [ArrayScope](../README.md)

A mesh can move on schedule while a processing element (PE) misses a multiply-accumulate operation (MAC). A progress bit answers whether **any** monitored activity occurred. To find a single missing MAC, record which counters changed in compressed form and compare against the expected wavefront.

## See the difference

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `mac-loss.html`. The initial **Clipped** trial targets PE (2, 3) on a 5 × 4 tile in an 8 × 8 mesh. At replay clock 12, the cell should add 2 × −4. No new operand arrives, but three other monitored cells keep the fixed progress signal high. The nine-bit difference identifies physical index 19, or row 2 and column 3 with stride 8.

Switch to **Skip addition only**. The same sum is wrong by 8, but every count advances. The counter recording matches. Now choose **Zero product** and **Skip product and count**. Even a perfect comparison of the accumulator values misses the event because adding zero leaves the sum unchanged.

## Reproduce the zero-product example

Use C++17, Make, Python 3.10+ and Node.js 18+. From the project root run the following commands.

```sh
make mac-loss-check
build/replay 3 --commits < examples/mac-loss-pins.txt > build/clean-events.txt
python3 -m verify.mac_events 3 examples/mac-loss-pins.txt build/clean-events.txt
python3 -m verify.mac_events 3 examples/mac-loss-pins.txt examples/mac-loss-trace.txt
```

The first diagnostic exits 0. The final diagnostic intentionally exits 1. It finds one mismatch at local clock 5, advance 4, PE (1, 2), term 0. The expected word is `002` and the captured word is `107`. XOR gives `105` in hexadecimal. The leading bit indicates odd parity and the low byte gives index 5. The tile is rejected at retirement. Its observation is retained for debugging.

The [requested pins](../examples/mac-loss-pins.txt) are the same for both calls. The [fault trace](../examples/mac-loss-trace.txt) comes from the instrumented model. Regenerating both files from the unmodified driver would compare two clean runs.

The recording contains exactly three lowercase hexadecimal digits per local clock and a final line ending. LF and CRLF are accepted. Local reset has a zero sample and starts a new epoch. Holds also produce zero. Memory-only clocks are absent. Rows, columns, terms, epochs and local clocks start at zero. Advances start at one. Invalid files exit 2. For well-formed recordings the JSON reports the total mismatching clocks and the first discrepancy. An odd difference identifying an expected PE is a **candidate** under a single-omission assumption.

## What nine bits encode

Let P be the physical side. Give cell (r,c) the nine-bit label 256 + rP + c. On every clock XOR the labels of cells with an odd product count. XOR that result with the preceding sample, starting from zero at reset. A cell can take at most one product on an edge, so exactly those labels whose cell counters changed survive. The sampler uses the mesh state alone.

The independent reference derives expected labels from the requested pins. On advance s, the expected term at (r,c) is s − 1 − r − c. It contributes when it is in the interval [0,K). XORing the reference with the recording cancels every matched event. One missing event leaves its own label. The parity bit distinguishes a missing event at index 0 from an empty difference.

Nine bits also meet a worst-case lower bound for a single clock under this fault model. On a 16 × 16 tile at depth 31, advance 31 uses all 256 cells. The decoder must distinguish the intact case from 256 possible missing cells. Eight bits have only 256 values. The new mode reads all 256 count bits, uses an XOR reduction and retains one previous nine-bit word. It spends nine logical bits per clock versus one for global progress or 256 for a full event bitmap on that mesh. Text framing, routing and selection logic are outside this count.

## Immediate detection versus eventual rejection

The [experiment](../examples/mac_loss.py) changes one expression in a temporary copy of the mesh and compiles the [injection harness](../tests/mac_loss.cpp). It preserves operand forwarding, the product sequence check and retirement checks. Every trial branches from the previous clean edge. One injection skips both the product addition and counter increment. The control skips only the addition. The harness checks that other cells and forwarded operands match the reference at the affected edge. Python checks the complete event bitmap, accumulator prefix, observer outputs and guard timing.

| Active H × W, depth K | MAC omissions | Tile OR fell | Fixed OR fell | Sum changed | Located by nine bits |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3 × 3, K 1 signed | 9 | 2 | 2 | 9 | 9 |
| 3 × 3, K 1 zero | 9 | 2 | 2 | 0 | 9 |
| 2 × 2, K 3 zero | 12 | 1 | 1 | 0 | 12 |
| 5 × 4, K 3 clipped | 60 | 3 | 1 | 29 | 60 |
| 3 × 3, K 9 | 81 | 2 | 1 | 44 | 81 |
| 16 × 16, K 1 | 256 | 15 | 3 | 132 | 256 |
| 16 × 16, K 16 | 4,096 | 15 | 1 | 2,092 | 4,096 |
| **Total** | **4,523** | **40** | **11** | **2,306** | **4,523** |

The two OR columns use the [tile-specific and fixed layouts](TAP_PLAN.md). For the fixed layout, 2,678 omissions occurred outside the monitored set. In 1,834 more cases a monitored PE missed a MAC while the OR stayed high. In 384 of those cases no input arrived, isolating masking by other monitored cells. Adding more sources to an OR can make a single loss harder to detect.

All 4,523 missing MACs eventually failed the existing C++ checks. The next product exposed 3,960 and retirement exposed the remaining 563. The new recording locates the missing event on its original clock. The 4,523 addition-only controls left the counter recording intact, including 2,306 numerically wrong cases. A separate accumulator check remains essential.

## Where localization fails

On the 2 × 2 zero tile, all four cells should take a product on advance 3. The expected word is `000`. The instrumented runs remove a consecutive set of cells on that one clock.

| Missing indices | Observed word | Result |
| --- | --- | --- |
| 0, 1 | 001 | Even nonzero difference rules out one omission |
| 0, 1, 2 | 103 | Falsely points to index 3, the only cell that worked |
| 0, 1, 2, 3 | 000 | Complete cancellation |

[Tests](../tests/test_mac_events.py) additionally enumerate 256 singles and all 32,640 distinct pairs in the decoder with every cell active. A pair always gives nonzero even difference, which detects a discrepancy without locating both cells. A corrupted recording or a mismatched schedule can also produce a plausible single index.

These are deterministic synthetic C++ trials and software tests. They do not estimate field failure rates. The largest job contributes 4,096 of the 4,523 single omissions. No RTL simulation, synthesis, timing, power or physical measurement is claimed.
