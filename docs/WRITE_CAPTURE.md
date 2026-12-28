# Late writes or a bad recording?

[ArrayScope](../README.md) · [Interactive replay](../write-capture.html) · [Driver](../tests/local_write.cpp) · [Decoder](../verify/write_capture.py) · [Experiment](../examples/write_capture.py)

A bad recorder bit can send a debugger looking for two faulty cells in a healthy array. This experiment separates the cost of **classifying** the incident from the cost of **locating** both writes. All 16 final sums agree in every run.

![Pairs uniquely located with five, six and eight bits when the recorder can fail](../examples/write_capture.svg)

## A collision you can reproduce

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `write-capture.html`. Compare **Late pair** with **Flip bit 1**. The first delays cells (0,0) and (1,1) at clock 3. The second changes only bit 1 of the sample taken on that clock. Bit 0 is the least significant bit.

| Monitor | Clean at clock 3 | Late pair | Recorder flip |
| --- | --- | --- | --- |
| Original | 01111 | 01101 | 01101 |
| Original plus parity | 001111 | 101101 | 001101 |
| Rewired byte | 10101111 | 10100101 | 10101101 |

At five bits the **entire** recording is identical for the two causes. At six, the extra parity bit distinguishes them. Try **Four possible pairs** next. Even with parity, the clock-6 sample fits four pairs. The byte selects (0,1) and (0,2) alone.

## Contract and results

Use the [local write experiment](LOCAL_WRITE.md) with a 4 × 4 × 4 tile, odd products, trusted schedule and trailing hold. Assume one incident per trace, either one or two writes delayed at the same advance, or one bit inverted in one sample after encoding. A delayed product commits on the next physical edge, including a hold. Recorder errors can also occur at reset or on holds. A clean run is allowed.

| Bits per clock | Pair injections also fitting a flip | Flips also fitting a pair | Uniquely located pairs | Direct low-bit connections | Largest XOR input count |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 | 63/258 | 19/75 | 13/258 | 42 | 16 |
| 6 | 0/258 | 0/90 | 15/258 | 48 | 16 |
| 8 | 0/258 | 0/120 | 258/258 | 34 | 5 |

These are exhaustive counts on the 15-sample example. Several pairs can produce the same flipped word. The original 15 unique pairs assumed trusted recording. Two now admit a flip, leaving 13. All three monitors locate every one of the 64 single delays. The byte resolves all 442 non-clean incidents on this schedule.

Connections count set bits across the 16 labels with each output expanded separately. The six-bit parity can instead use existing signals. Eight bits cost three additional trace lanes over five, even though the rewired network uses fewer direct inputs. These counts exclude routing, logic sharing and storage. There are no synthesis, timing or hardware measurements here.

## How the byte works

XOR a cell's fixed label into the word whenever its running sum is odd. Compare the observed word with a clean prediction computed from the schedule. With odd products, the difference is one label for a single delay and the XOR of two labels for a pair. A recorder flip gives a power of two. At any step these cases must have different, nonzero differences.

Order cells by increasing row plus column, then by row. Assign the following decimal labels and repeat the first four after the twelfth.

```text
9 18 68 160 3 5 34 80 136 192 14 49
```

The active cells form a contiguous window of at most 12 in that order, so a reused label never collides with its earlier owner. All 12 labels and 66 pair differences are distinct and each changes at least two bits. The C++ driver computes eight parities from row-major masks. Python builds labels in diagonal order. The browser searches recorded samples by value without consulting the injected cause.

## Why the widths are minimal

These arguments apply to memoryless XORs of accumulator low bits and this self-test. A peak step with 12 active cells is enough for each lower bound because the next clock erases the delay.

**Separating causes while keeping singles identifiable takes six bits.** A label must be distinct, nonzero and different from a one-bit flip. Each pair XOR must also avoid every single and flip. The [search](../examples/write_capture.py) tries increasing sets of 12 labels from the 26 nonzero five-bit words with weight at least two. It drops a partial set only on a forbidden equality or a shortage of remaining words. No set survives. A narrower solution would also work with zero padding. Appending even parity to the original five bits makes every valid difference even in weight, so one flip cannot imitate a write. This preserves all previous pair-to-pair ambiguities.

**Locating every pair takes eight bits.** Even ignoring flips, clean, singles and pairs need 79 different words. Seven bits would require rank seven, since six independent bits span at most 64 words. Choose seven independent labels as a basis and change coordinates so they are unit vectors. This preserves XOR equalities. It need not preserve flips, which is why this lower bound ignores them. Each of the five remaining labels needs weight at least four. Weight one repeats a basis label, weight two equals a pair, and weight three gives two equal pair differences after XOR with one of its three basis vectors. The same search exhausts increasing choices from the remaining 64 words and rejects repeated single or pair differences. None reaches 12. The byte above attains the bound including flips.

**The byte also minimizes direct connections.** Every cell needs at least two connections to avoid a flip. Represent a two-connection label by an edge between its two bit positions. At the peak, a triangle would make a pair look like a single, and a four-cycle would make two pairs equal. Thus all edges and all length-two paths must have distinct unordered endpoints. Eleven edges would already require at least 20 such paths, since distributing 22 edge ends as evenly as possible gives six degrees of three and two of two. That needs 31 endpoint pairs but eight bits provide only 28. At least two peak labels must therefore use three or more connections. The 16 cells together need at least 34. The largest output must take at least five inputs by averaging. The masks achieve both bounds.

## Reproduction

Use Make, C++17, Python 3.10+ and Node.js 18+ in the project root. Use a new directory for the samples.

```sh
make write-capture-check local-write-check
python3 -B examples/write_capture.py --example build/recorder
python3 -B -m verify.write_capture 11110111111000 build/recorder/clean-8.bin
python3 -B -m verify.write_capture 11110111111000 build/recorder/pair-5.bin --width 5
python3 -B -m verify.write_capture 11110111111000 build/recorder/recorder-8.bin
```

Use one binary byte per sample including reset, with unused high bits clear. Width is supplied separately. The example files use byte alignment for all three widths. The decoder exits 0 for a match, 1 for any discrepancy and 2 for malformed input. Both final commands intentionally exit 1. JSON includes every supported cause. The original five-bit text reader remains available for trusted traces.

The [tests](../tests/test_write_capture.py) compare full C++ traces grouped by equality against decoder candidates on four schedules with 11, 14, 40 and 256 clocks after reset. The sixth bit is computed from the original C++ word before injecting recorder flips. Tests also substitute all 256 byte values at each of the 15 demo sample positions. The [browser logic test](../tests/write_capture.cjs) uses a simulated DOM.

**Failure outside the contract.** In a clean byte trace, changing clock 3 from AF to A5 flips two bits. This produces the exact recording of the delayed pair in the table. The decoder returns that pair as unique under its assumptions. Mixed faults, even products, corrupt schedules and arbitrary trace damage require separate evidence.
