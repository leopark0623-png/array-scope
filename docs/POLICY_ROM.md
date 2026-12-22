# Do fewer states save bytes?

An issue controller decides when to leave a read credit idle. Each additional READY bit can improve that decision, but also makes each stored observation wider. This experiment takes the **same decisions** from [the preview search](PREVIEW.md) and changes how the controller stores them.

Open [the budget explorer](../rom.html) locally. In family 15 select five future bits. Moving from 28 to 29 bytes makes a zero-gap policy affordable among the tested encodings. At 28 bytes the best available worst-case gap is two clocks. This is a threshold for these particular witnesses. The search never optimized their storage.

## Four encodings, one behavior

| Encoding | States in family 15 at lead 5 | Edges | Bits per edge | Bytes including header |
|---|---:|---:|---:|---:|
| Tree | 22 | 21 | 15 | 44 |
| Merged | 18 | 20 | 20 | 54 |
| Pruned DAG | 14 | 14 | 18 | 36 |
| Pruned tree | 15 | 14 | 14 | 29 |

A tree has one incoming edge per non-root state. Its row number supplies the destination for free. Sharing a suffix makes that shortcut unavailable. In this example one fewer row cannot pay for twenty five-bit destinations.

The [compiler](../verify/policy_rom.py) numbers children after parents in the source certificate. It can therefore process states backwards. In a directed acyclic graph (DAG), two states share an ID when all outgoing observations, actions and successor IDs match. This preserves every future decision by induction from the leaves.

The common default is to issue whenever the port allows it. Once an observation is missing or its eligibility disagrees with the table, stay in that default for the rest of the job. The controller cannot force a grant. A subtree with no future wait always behaves like the default, even on unexpected inputs. Pruning retains exactly the edges leading to or performing a wait. The pruned tree marks ancestors of waits and renumbers surviving rows. The pruned DAG drops default edges while merging. Pruning can move the first lookup miss earlier. Only the issue decisions and resulting stream must agree.

## Binary contract

The [C++ reader](../src/policy_rom.hpp) scans the packed bytes on every decision. Fields are most significant bit first. The four-byte header contains a four-bit marker 0xA, two format bits (0 tree, 1 merged, 2 pruned DAG), six bits for future READY count k, ten for state count S including terminal states and ten for edge count. A pruned tree uses the tree format. A controller with no retained waits after pruning uses the four-byte empty DAG encoding with one state.

Let w = ceil(log2 S). Each row holds a w-bit source, two slot bits (absent, slot 0, slot 1), k+1 READY bits starting with the present, two action bits (blocked, issue, wait) and, for DAGs, a w-bit destination. In each three-way field the codes are 0, 1 and 2 in order. Padding occurs once at the end and must be zero. The root is 0 in a tree, where row i starting at zero targets i+1. DAGs start at S−1 and target strictly lower IDs. The driver rejects duplicate keys, bad links, malformed lengths and more than 512 rows. Its text fixture transports the binary image as hex.

## Results

Across [1,080 separate policy images per encoding](../examples/policy_rom.csv) from 120 synthetic families and nine preview settings, the sum of individually byte-rounded sizes was as follows.

| Future READY bits | Tree | Merged | Pruned DAG | Pruned tree |
|---|---:|---:|---:|---:|
| 0 | 6,525 | 9,265 | 4,719 | 3,438 |
| 1 | 7,355 | 10,277 | 5,234 | 3,865 |
| 2 | 8,115 | 11,165 | 5,716 | 4,276 |
| 3 | 8,823 | 11,977 | 6,124 | 4,662 |
| 4 | 9,624 | 12,889 | 6,648 | 5,118 |
| 5 | 10,499 | 13,858 | 7,024 | 5,499 |
| 6 | 11,272 | 14,712 | 7,515 | 5,915 |
| 7 | 11,962 | 15,368 | 7,852 | 6,286 |
| 63 (whole period) | 47,382 | 50,401 | 26,295 | 24,724 |
| **Total bytes** | **121,557** | **149,912** | **77,127** | **63,783** |

Pruning alone reduced the total by 47.5% and saved bytes in every row. Merging alone reduced the state total from 44,414 to 40,864 but saved bytes in only one case. The pruned DAG still beats the pruned tree in ten settings. Try family 67 at lead 7 for a 148 versus 168 byte example. The sum weights larger tables more heavily, especially the full-period ones.

The [state directory experiment](DIRECTORY.md) adds a fifth layout and measures lookup traffic with the same pruned decisions. Its format 3 stores cumulative ends in place of parent fields.

## A fallback can still finish late

The [experiment](../examples/rom_study.py) changes one bit of receiver 1 with memory A. It flips the bit at first decision + k + 2, or first decision + 2 for whole-period preview. The modified table repeats every 64 clocks. Different preview settings can therefore face different perturbations. Each comparison uses immediate issue on that same perturbed input.

In family 101 at lead 5 a low bit at clock 18 resembles receiver 2. The controller waits at clocks 12 and 13. At clock 14 it sees clock 19 and discovers that neither schedule fits. It resumes immediate issue. The last collection shifts from clock 26 to 34 and completion from **29 to 37 clocks**, with the same signed result of −27,010. Across the 1,080 perturbations, 224 finished sooner than immediate issue, 818 tied and 38 finished later. A legal fallback cannot undo earlier choices.

## Reproduction and limits

From the extracted project directory with Make, a C++17 compiler, Python 3.10+ and Node.js, run

```sh
make build/arrayscope build/preview
python3 -B examples/preview_study.py --capture 101
python3 -B examples/preview_study.py --check
python3 -B examples/rom_view.py --check
PYTHONPATH=.:tests python3 -B -m unittest test_policy_rom test_preview
node tests/rom.cjs
```

Use the capture's rom array for the nine size and fallback records. The full study executes 17,280 packed in-family runs and 4,320 perturbed runs. It compares complete parsed traces to C++ manual replay after separating the lookup diagnostic. A Python traversal checks the original tree against observed pins on perturbed inputs. [Tests](../tests/test_policy_rom.py) also decode the bitstream independently and explore all reachable pairs of original and packed states for 40 seeded binary READY machines, including missing keys, both eligibility values and all slot observations.

These sizes count serialized bytes only. No synthesis, FPGA usage, measured lookup latency or energy is implied. The model charges no extra clock for scanning rows, assumes exact preview, and uses fixed short dot products. A physical implementation would have to budget the lookup, state register, forecast interface and any recovery logic. The normal simulator keeps immediate issue as its default.
